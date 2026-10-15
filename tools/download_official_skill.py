#!/usr/bin/env python3
"""Download only the frozen private v2.0.4 asset; never extract or execute it.

The production CLI accepts --output only and reads its fixed sibling source lock.
GH_TOKEN is read only by main(), after local argument/lock validation. Invoke the
CLI inside an enclosing 180-second process timeout: socket deadlines cannot
reliably bound system DNS. No live request is authorized by this module's presence;
the first otherwise-authorized CI run validates each actual origin before following it.
Tests inject a transport and clock and never require credentials or networking.
"""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import socket
import ssl
import sys
import time
from typing import Callable, Mapping, Protocol, Sequence
from urllib.parse import urlsplit

REPOSITORY = "1235357/xuexiguan-agent-skill"
REPOSITORY_ID = 1412664558
ASSET_ID = 638105125
ASSET_NAME = "read-xuexiguan-v2.0.4-web.zip"
ASSET_BYTES = 10155619
ASSET_SHA256 = "66dce7b1b0e9cf85527fc27943ec4de2eeaeb27d3a414169a32500941cc6d85e"
REPOSITORY_URL = f"https://api.github.com/repos/{REPOSITORY}"
ASSET_URL = f"{REPOSITORY_URL}/releases/assets/{ASSET_ID}"
API_HOST = "api.github.com"
RELEASE_HOST = "release-assets.githubusercontent.com"
USER_AGENT = "xuexiguan-official-source-verifier/1"
API_VERSION = "2022-11-28"
CHUNK_BYTES = 65536
REPOSITORY_LIMIT = 131072
ASSET_METADATA_LIMIT = 1048576
CONNECT_SECONDS = 5.0
READ_SECONDS = 10.0
METADATA_SECONDS = 30.0
BINARY_SECONDS = 120.0
PROCESS_SECONDS = 180.0
MAX_REDIRECTS = 2
ROOT = Path(__file__).resolve().parents[1]
LOCK_PATH = ROOT / "packaging" / "source-lock.json"

# Deliberately literal: changing data and its lock is a reviewed source change,
# not something runtime hashing alone can prevent. No CLI override exists.
EXPECTED_LOCK = {
    "schema": "xuexiguan-official-source/1",
    "repository": REPOSITORY,
    "repository_id": REPOSITORY_ID,
    "release_tag": "v2.0.4",
    "asset_id": ASSET_ID,
    "asset_name": ASSET_NAME,
    "compressed_bytes": ASSET_BYTES,
    "sha256": ASSET_SHA256,
    "source_commit": "ca289e1389f6b5e70e8e43bb0d29e91e78887730",
    "corpus_version": "2.0.4",
    "source_root": "read-xuexiguan",
    "source_files": 2151,
    "source_uncompressed_bytes": 43562239,
    "manifest_files": 2150,
    "skill_files": 2152,
    "skill_inventory_algorithm": "json-utf8-pathbytes-sort-rows-path-size-sha256-lf/1",
    "skill_inventory_sha256": "b9d6b8a51acc4615cbf27ee960ef3e499c7c96c0cb03033be36fb30e3428a672",
    "overlays": [
        {"path": "plugin.json", "size": 1455,
         "sha256": "ec62ec52467998e9ff5ebf23f1269c747da150f2d2e65e8e8ef4c2f6960bad09"},
        {"path": ".codex-plugin/plugin.json", "size": 1439,
         "sha256": "84a199ee0c3695207fe2e6043031e953b4186740995af19f7d4b03046cf3e498"},
        {"path": "skills/read-xuexiguan/references/SCOPE.md", "size": 1598,
         "sha256": "ab9cb80229363c497a3705fb74b900782b47a78258a5e4fe671fbd3b55ca3cfb"},
    ],
}


class DownloadError(Exception):
    """Only code-owned categories/labels/statuses may be reported to the caller."""

    def __init__(self, category: str, endpoint: str, status: int | None = None):
        self.category = category
        self.endpoint = endpoint
        self.status = status
        safe = f"download_failed category={category} endpoint={endpoint}"
        if status is not None:
            safe += f" status={status}"
        super().__init__(safe)


@dataclass(frozen=True)
class AssetContract:
    """Pure helper input for synthetic tests; the CLI always uses FROZEN_ASSET."""

    size: int
    sha256: str


FROZEN_ASSET = AssetContract(ASSET_BYTES, ASSET_SHA256)


@dataclass
class Budget:
    clock: Callable[[], float]
    deadline: float
    process_deadline: float
    endpoint: str

    def remaining(self) -> float:
        now = self.clock()
        if now >= self.process_deadline:
            raise DownloadError("process_deadline", self.endpoint)
        if now >= self.deadline:
            raise DownloadError("response_deadline", self.endpoint)
        return min(self.deadline, self.process_deadline) - now

    def timeout(self, cap: float) -> float:
        return min(cap, self.remaining())


class Response(Protocol):
    status: int
    headers: Sequence[tuple[str, str]]

    def read(self, size: int, budget: Budget) -> bytes: ...
    def close(self) -> None: ...


class Transport(Protocol):
    def open(self, url: str, headers: Mapping[str, str], budget: Budget) -> Response: ...


def _validated_url(url: str, *, initial: bool) -> tuple[str, str]:
    """Reject ambiguous representations before urllib can normalize them."""
    try:
        if (not isinstance(url, str) or len(url) > 16384 or not url.isascii()
                or any(ord(c) <= 32 or ord(c) == 127 for c in url)
                or "\\" in url or "#" in url):
            raise ValueError
        parsed = urlsplit(url)
        host = parsed.hostname
        if (parsed.scheme != "https" or not url.startswith("https://")
                or parsed.username is not None or parsed.password is not None
                or parsed.fragment or not host or parsed.port not in (None, 443)
                or parsed.netloc not in (host, host + ":443")
                or not parsed.path.startswith("/") or parsed.path.startswith("//")):
            raise ValueError
        if initial:
            if url not in (REPOSITORY_URL, ASSET_URL) or host != API_HOST:
                raise ValueError
        elif host != RELEASE_HOST:
            raise ValueError
        target = parsed.path + ("?" + parsed.query if parsed.query else "")
        return host, target
    except (TypeError, ValueError, UnicodeError):
        raise DownloadError("invalid_url", "binary" if not initial else "api") from None


class _DeadlineReader(io.RawIOBase):
    """Enforce remaining time on every socket receive, including HTTP headers."""

    def __init__(self, sock: socket.socket, budget: Budget):
        super().__init__()
        self._socket = sock
        self._budget = budget
        self._raw = sock.makefile("rb", buffering=0)

    def readable(self) -> bool:
        return True

    def readinto(self, buffer: bytearray) -> int:
        self._socket.settimeout(self._budget.timeout(READ_SECONDS))
        count = self._raw.readinto(buffer)
        self._budget.remaining()
        return count

    def close(self) -> None:
        try:
            self._raw.close()
        finally:
            super().close()


class _DeadlineSocket:
    def __init__(self, sock: socket.socket, budget: Budget):
        self._socket = sock
        self._budget = budget

    def __getattr__(self, name: str):
        return getattr(self._socket, name)

    def makefile(self, mode: str):
        if mode != "rb":
            raise DownloadError("transport_error", self._budget.endpoint)
        return io.BufferedReader(_DeadlineReader(self._socket, self._budget))

    def sendall(self, data: bytes) -> None:
        self._socket.settimeout(self._budget.timeout(READ_SECONDS))
        self._socket.sendall(data)
        self._budget.remaining()


class _HTTPSResponse:
    def __init__(self, response: http.client.HTTPResponse, connection: http.client.HTTPSConnection):
        self._response = response
        self._connection = connection
        self.status = response.status
        self.headers = response.getheaders()

    def read(self, size: int, budget: Budget) -> bytes:
        budget.remaining()
        data = self._response.read1(size)
        budget.remaining()
        return data

    def close(self) -> None:
        try:
            self._response.close()
        finally:
            self._connection.close()


class HTTPSTransport:
    """Direct HTTPS only. No proxy environment, cookies, retries or redirects."""

    def open(self, url: str, headers: Mapping[str, str], budget: Budget) -> Response:
        initial = url in (REPOSITORY_URL, ASSET_URL)
        host, target = _validated_url(url, initial=initial)
        if not initial and dict(headers) != {
                "Accept": "application/octet-stream", "User-Agent": USER_AGENT}:
            raise DownloadError("invalid_headers", budget.endpoint)
        connection = http.client.HTTPSConnection(
            host, 443, timeout=budget.timeout(CONNECT_SECONDS),
            context=ssl.create_default_context(),
        )
        try:
            connection.connect()
            budget.remaining()
            connection.sock = _DeadlineSocket(connection.sock, budget)
            # Host/identity are generated by http.client. Connection: close is
            # a fixed transport header, never copied from an earlier request.
            # EOF framing lets us detect bytes beyond a false Content-Length.
            # The caller's redirect headers remain exactly Accept/User-Agent.
            request_headers = dict(headers)
            request_headers["Connection"] = "close"
            connection.request("GET", target, headers=request_headers)
            response = connection.getresponse()
            budget.remaining()
            if not response.chunked:
                response.length = None  # Validate declared length independently.
            return _HTTPSResponse(response, connection)
        except BaseException:
            connection.close()
            raise


def _safe_close(response: Response | None) -> None:
    if response is not None:
        try:
            response.close()
        except Exception:
            pass  # Never replace the useful bounded failure with close details.


def _open(transport: Transport, url: str, headers: Mapping[str, str], budget: Budget) -> Response:
    response = None
    try:
        budget.remaining()
        response = transport.open(url, headers, budget)
        budget.remaining()
        if type(response.status) is not int or not 100 <= response.status <= 599:
            raise DownloadError("invalid_status", budget.endpoint)
        return response
    except DownloadError:
        _safe_close(response)
        raise
    except (TimeoutError, socket.timeout):
        _safe_close(response)
        raise DownloadError("timeout", budget.endpoint) from None
    except Exception:
        _safe_close(response)
        raise DownloadError("transport_error", budget.endpoint) from None


def _header(response: Response, name: str, endpoint: str) -> str | None:
    values = [v for k, v in response.headers if k.lower() == name]
    if len(values) > 1 or (values and not isinstance(values[0], str)):
        raise DownloadError("invalid_headers", endpoint)
    return values[0] if values else None


def _body_headers(response: Response, maximum: int, endpoint: str, *, binary: bool) -> int | None:
    encoding = _header(response, "content-encoding", endpoint)
    if encoding is not None and encoding.strip().lower() != "identity":
        raise DownloadError("content_encoding", endpoint)
    transfer = _header(response, "transfer-encoding", endpoint)
    length = _header(response, "content-length", endpoint)
    if transfer is not None and (transfer.strip().lower() != "chunked" or length is not None):
        raise DownloadError("invalid_headers", endpoint)
    if binary:
        content_type = _header(response, "content-type", endpoint)
        if content_type is not None and content_type.split(";", 1)[0].strip().lower() not in (
            "application/octet-stream", "application/zip", "application/x-zip-compressed",
        ):
            raise DownloadError("binary_content_type", endpoint)
    if length is None:
        return None
    if not re.fullmatch(r"0|[1-9][0-9]{0,15}", length):
        raise DownloadError("invalid_length", endpoint)
    expected_length = int(length)
    if expected_length > maximum:
        raise DownloadError("body_limit", endpoint)
    return expected_length


def _chunks(response: Response, maximum: int, budget: Budget):
    total = 0
    while True:
        requested = min(CHUNK_BYTES, maximum - total + 1)
        try:
            budget.remaining()
            data = response.read(requested, budget)
            budget.remaining()
        except DownloadError:
            raise
        except (TimeoutError, socket.timeout):
            raise DownloadError("timeout", budget.endpoint) from None
        except Exception:
            raise DownloadError("transport_error", budget.endpoint) from None
        if not isinstance(data, bytes) or len(data) > requested:
            raise DownloadError("invalid_read", budget.endpoint)
        if not data:
            return
        total += len(data)
        if total > maximum:
            raise DownloadError("body_limit", budget.endpoint)
        yield data


def _json_object(data: bytes, endpoint: str) -> dict:
    def unique_pairs(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError
            result[key] = value
        return result

    def invalid_constant(_value):
        raise ValueError

    try:
        # Bound parser nesting independently of interpreter recursion settings.
        # Quotes/escapes are tracked without normalizing or logging JSON content.
        depth, quoted, escaped = 0, False, False
        for byte in data:
            if quoted:
                if escaped:
                    escaped = False
                elif byte == 92:
                    escaped = True
                elif byte == 34:
                    quoted = False
            elif byte == 34:
                quoted = True
            elif byte in (91, 123):
                depth += 1
                if depth > 64:
                    raise ValueError
            elif byte in (93, 125):
                depth -= 1
        value = json.loads(data.decode("utf-8"), object_pairs_hook=unique_pairs,
                           parse_constant=invalid_constant)
        if not isinstance(value, dict):
            raise ValueError
        return value
    except (ValueError, UnicodeError, RecursionError):
        raise DownloadError("metadata_json", endpoint) from None


def _metadata(transport: Transport, url: str, token: str, maximum: int,
              clock: Callable[[], float], process_deadline: float, endpoint: str) -> dict:
    _validated_url(url, initial=True)
    budget = Budget(clock, clock() + METADATA_SECONDS, process_deadline, endpoint)
    headers = {"Accept": "application/vnd.github+json", "User-Agent": USER_AGENT,
               "Authorization": "Bearer " + token, "X-GitHub-Api-Version": API_VERSION,
               "Accept-Encoding": "identity"}
    response = _open(transport, url, headers, budget)
    try:
        if response.status != 200:
            raise DownloadError("http_status", endpoint, response.status)
        length = _body_headers(response, maximum, endpoint, binary=False)
        data = b"".join(_chunks(response, maximum, budget))
        if length is not None and length != len(data):
            raise DownloadError("length_mismatch", endpoint)
        result = _json_object(data, endpoint)
        budget.remaining()
        return result
    finally:
        _safe_close(response)


def _validate_metadata(repository: dict, asset: dict, contract: AssetContract) -> None:
    if (repository.get("private") is not True
            or repository.get("full_name") != REPOSITORY
            or type(repository.get("id")) is not int or repository["id"] != REPOSITORY_ID):
        raise DownloadError("metadata_mismatch", "repository-metadata")
    expected = {"id": ASSET_ID, "name": ASSET_NAME, "size": contract.size,
                "digest": "sha256:" + contract.sha256, "state": "uploaded"}
    if any(type(asset.get(k)) is not type(v) or asset.get(k) != v for k, v in expected.items()):
        raise DownloadError("metadata_mismatch", "asset-metadata")


def _remove_owned(directory_fd: int, name: str, identity: tuple[int, int]) -> None:
    """Never unlink a file that replaced our exclusively created temporary file."""
    try:
        current = os.stat(name, dir_fd=directory_fd, follow_symlinks=False)
        if (current.st_dev, current.st_ino) == identity:
            os.unlink(name, dir_fd=directory_fd)
    except FileNotFoundError:
        pass


class _PrivateOutput:
    """Exclusive 0600 staging, then atomic no-overwrite publication by hard link."""

    def __init__(self, output: Path, checkout: Path):
        self.output = output
        self.checkout = checkout
        self.directory_fd = None
        self.file = None
        self.temporary_name = None
        self.identity = None
        self.published = False
        self.raw_fd = None

    def __enter__(self):
        try:
            raw = os.fspath(self.output)
            if not raw or any(ord(c) < 32 or ord(c) == 127 for c in raw):
                raise DownloadError("invalid_output", "output")
            parent = self.output.parent.resolve(strict=True)
            self.output = parent / self.output.name
            root = self.checkout.resolve(strict=True)
            if self.output == root or root in self.output.parents:
                raise DownloadError("output_inside_checkout", "output")
            if self.output.name in ("", ".", ".."):
                raise DownloadError("invalid_output", "output")
            self.directory_fd = os.open(parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
            try:
                os.stat(self.output.name, dir_fd=self.directory_fd, follow_symlinks=False)
            except FileNotFoundError:
                pass
            else:
                raise DownloadError("output_exists", "output")
            # Names are generated by stdlib, but file creation is relative to the
            # held directory fd to prevent parent-path replacement from retargeting it.
            for _ in range(16):
                name = ".official-skill-" + os.urandom(12).hex() + ".tmp"
                try:
                    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=self.directory_fd)
                    break
                except FileExistsError:
                    continue
            else:
                raise DownloadError("temporary_create", "output")
            self.raw_fd = fd
            self.temporary_name = name
            st = os.fstat(fd)
            self.identity = (st.st_dev, st.st_ino)
            os.fchmod(fd, 0o600)
            self.file = os.fdopen(fd, "wb")
            self.raw_fd = None
            return self
        except DownloadError:
            self.__exit__(None, None, None)
            raise
        except Exception:
            self.__exit__(None, None, None)
            raise DownloadError("output_error", "output") from None

    def publish(self) -> Path:
        try:
            self.file.flush()
            os.fsync(self.file.fileno())
            self.file.close()
            self.file = None
            current = os.stat(self.temporary_name, dir_fd=self.directory_fd, follow_symlinks=False)
            if (current.st_dev, current.st_ino) != self.identity:
                raise DownloadError("temporary_replaced", "output")
            os.link(self.temporary_name, self.output.name,
                    src_dir_fd=self.directory_fd, dst_dir_fd=self.directory_fd,
                    follow_symlinks=False)
            self.published = True
            _remove_owned(self.directory_fd, self.temporary_name, self.identity)
            return self.output
        except DownloadError:
            raise
        except FileExistsError:
            raise DownloadError("output_exists", "output") from None
        except Exception:
            raise DownloadError("output_error", "output") from None

    def __exit__(self, exc_type, exc_value, traceback):
        if self.raw_fd is not None:
            os.close(self.raw_fd)
            self.raw_fd = None
        if self.file is not None:
            try:
                self.file.close()
            except Exception:
                pass
            self.file = None
        try:
            if self.directory_fd is not None and self.temporary_name is not None:
                _remove_owned(self.directory_fd, self.temporary_name, self.identity)
        finally:
            if self.directory_fd is not None:
                os.close(self.directory_fd)
                self.directory_fd = None


def _observe(observer, *, phase: str, status: int, accepted: bool) -> None:
    if observer is None:
        return
    # Only fixed literals and already validated HTTP status enter diagnostics.
    origin = ("https://api.github.com" if phase == "initial" else
              "https://release-assets.githubusercontent.com") if accepted else "unapproved-or-invalid"
    record = {"event": "source_origin", "phase": phase, "status": status,
              "origin": origin, "accepted": accepted}
    try:
        observer(record)
    except Exception:
        # Even a callback-raised DownloadError must never bypass sanitation.
        raise DownloadError("local_error", "observation") from None


def _write_observation(record: dict) -> None:
    print(json.dumps(record, separators=(",", ":")), file=sys.stderr, flush=True)


def _binary(transport: Transport, token: str, staging: _PrivateOutput,
            contract: AssetContract, clock: Callable[[], float], process_deadline: float,
            observer=None) -> None:
    budget = Budget(clock, clock() + BINARY_SECONDS, process_deadline, "binary")
    url = ASSET_URL
    headers = {"Accept": "application/octet-stream", "User-Agent": USER_AGENT,
               "Authorization": "Bearer " + token, "X-GitHub-Api-Version": API_VERSION,
               "Accept-Encoding": "identity"}
    seen = {url}
    redirects = 0
    while True:
        _validated_url(url, initial=redirects == 0)
        response = _open(transport, url, headers, budget)
        try:
            if response.status in (302, 303, 307, 308):
                if redirects >= MAX_REDIRECTS:
                    raise DownloadError("redirect_limit", "binary", response.status)
                location = _header(response, "location", "binary")
                if not location:
                    raise DownloadError("missing_location", "binary", response.status)
                try:
                    _validated_url(location, initial=False)
                except DownloadError:
                    _observe(observer, phase="redirect", status=response.status, accepted=False)
                    raise
                if location in seen:
                    raise DownloadError("redirect_loop", "binary", response.status)
                _observe(observer, phase="redirect", status=response.status, accepted=True)
                seen.add(location)
                url = location
                redirects += 1
                headers = {"Accept": "application/octet-stream", "User-Agent": USER_AGENT}
                continue
            if response.status != 200:
                raise DownloadError("http_status", "binary", response.status)
            if redirects == 0:
                _observe(observer, phase="initial", status=200, accepted=True)
            length = _body_headers(response, contract.size, "binary", binary=True)
            digest = hashlib.sha256()
            total = 0
            prefix = b""
            for block in _chunks(response, contract.size, budget):
                prefix = (prefix + block)[:4] if len(prefix) < 4 else prefix
                if len(prefix) == 4 and prefix != b"PK\x03\x04":
                    raise DownloadError("binary_signature", "binary")
                staging.file.write(block)
                digest.update(block)
                total += len(block)
            if total != contract.size or (length is not None and length != total):
                raise DownloadError("length_mismatch", "binary")
            if prefix != b"PK\x03\x04":
                raise DownloadError("binary_signature", "binary")
            if digest.hexdigest() != contract.sha256:
                raise DownloadError("hash_mismatch", "binary")
            budget.remaining()
            return
        finally:
            _safe_close(response)


def download(output: Path, token: str, *, transport: Transport,
             clock: Callable[[], float] = time.monotonic,
             checkout: Path = ROOT, contract: AssetContract = FROZEN_ASSET,
             observer=None) -> Path:
    """Pure injectable execution helper; never reads environment or lock itself."""
    if (not isinstance(token, str) or not token or len(token) > 8192
            or not token.isascii() or any(ord(c) <= 32 or ord(c) >= 127 for c in token)):
        raise DownloadError("token_invalid", "api")
    if (type(contract.size) is not int or not 4 <= contract.size <= ASSET_BYTES
            or not isinstance(contract.sha256, str)
            or not re.fullmatch(r"[0-9a-f]{64}", contract.sha256)):
        raise DownloadError("invalid_contract", "local")
    process_deadline = clock() + PROCESS_SECONDS
    try:
        with _PrivateOutput(output, checkout) as staging:
            repository = _metadata(transport, REPOSITORY_URL, token, REPOSITORY_LIMIT,
                                   clock, process_deadline, "repository-metadata")
            # Validate identity before making even the second private-source request.
            if (repository.get("private") is not True or repository.get("full_name") != REPOSITORY
                    or type(repository.get("id")) is not int or repository["id"] != REPOSITORY_ID):
                raise DownloadError("metadata_mismatch", "repository-metadata")
            asset = _metadata(transport, ASSET_URL, token, ASSET_METADATA_LIMIT,
                              clock, process_deadline, "asset-metadata")
            _validate_metadata(repository, asset, contract)
            _binary(transport, token, staging, contract, clock, process_deadline, observer)
            Budget(clock, process_deadline, process_deadline, "output").remaining()
            return staging.publish()
    except DownloadError:
        raise
    except Exception:
        raise DownloadError("local_error", "output") from None


def _load_known_lock() -> None:
    try:
        if LOCK_PATH.is_symlink():
            raise DownloadError("lock_mismatch", "lock")
        with LOCK_PATH.open("rb") as handle:
            raw = handle.read(65537)
        if len(raw) > 65536:
            raise DownloadError("lock_mismatch", "lock")
        parsed = _json_object(raw, "lock")
        # Canonical serialization distinguishes true/false from integer 1/0.
        if json.dumps(parsed, sort_keys=True, separators=(",", ":")) != json.dumps(
                EXPECTED_LOCK, sort_keys=True, separators=(",", ":")):
            raise DownloadError("lock_mismatch", "lock")
    except DownloadError:
        raise
    except Exception:
        raise DownloadError("lock_unavailable", "lock") from None


class _ArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        raise DownloadError("invalid_arguments", "cli")


def main(argv: list[str] | None = None) -> int:
    try:
        parser = _ArgumentParser(description=__doc__, allow_abbrev=False)
        parser.add_argument("--output", required=True, type=Path)
        args = parser.parse_args(argv)
        _load_known_lock()
        # The only environment read in this module. Never echo or persist it.
        token = os.environ.get("GH_TOKEN", "")
        output = download(args.output, token, transport=HTTPSTransport(), observer=_write_observation)
        print(str(output))  # Publish a path only after complete hash/length verification.
        return 0
    except DownloadError as error:
        print(str(error), file=sys.stderr)
        return 1
    except Exception:
        print("download_failed category=local_error endpoint=cli", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
