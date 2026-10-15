#!/usr/bin/env python3
"""Hermetic synthetic downloader tests. No live network, token or book reads.

These tests exercise protocol/bounds policy, not GitHub host observation, runtime
entitlement, private-source integration, web import, or the workflow's OS timeout.
"""
from __future__ import annotations

import contextlib
import copy
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import stat
import tempfile
import unittest
from unittest.mock import patch

import download_official_skill as d

TOKEN = "synthetic-never-a-real-token"
SIGNED = "https://release-assets.githubusercontent.com/path/fixture.zip?signature=synthetic-sensitive-query"
SIGNED2 = "https://release-assets.githubusercontent.com/path/fixture2.zip?signature=synthetic-other-query"
SIGNED3 = "https://release-assets.githubusercontent.com/path/fixture3.zip?signature=synthetic-third-query"
PRIVATE = "synthetic-private-response-not-real-book-text"
BODY = b"PK\x03\x04" + b"synthetic-fixture" * 128
CONTRACT = d.AssetContract(len(BODY), hashlib.sha256(BODY).hexdigest())


class FakeClock:
    def __init__(self):
        self.value = 0.0

    def __call__(self):
        return self.value

    def advance(self, seconds):
        self.value += seconds


class FakeResponse:
    def __init__(self, body=b"", *, status=200, headers=(), chunk_size=d.CHUNK_BYTES,
                 error=None, on_read=None):
        self.body = body
        self.status = status
        self.headers = list(headers)
        self.chunk_size = chunk_size
        self.error = error
        self.on_read = on_read
        self.offset = 0
        self.closed = False
        self.read_sizes = []

    def read(self, size, budget):
        self.read_sizes.append(size)
        if self.on_read:
            self.on_read(self)
        if self.error:
            raise self.error
        block = self.body[self.offset:self.offset + min(size, self.chunk_size)]
        self.offset += len(block)
        return block

    def close(self):
        self.closed = True


class FakeTransport:
    def __init__(self, responses, *, clock=None, open_delays=()):
        self.responses = list(responses)
        self.requests = []
        self.clock = clock
        self.open_delays = list(open_delays)

    def open(self, url, headers, budget):
        self.requests.append((url, dict(headers), budget.timeout(d.CONNECT_SECONDS),
                              budget.timeout(d.READ_SECONDS)))
        if self.open_delays:
            self.clock.advance(self.open_delays.pop(0))
        if not self.responses:
            raise AssertionError("Unexpected request; never fall through to network")
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response


def metadata(contract=CONTRACT):
    repository = {"id": d.REPOSITORY_ID, "full_name": d.REPOSITORY, "private": True}
    asset = {"id": d.ASSET_ID, "name": d.ASSET_NAME, "size": contract.size,
             "digest": "sha256:" + contract.sha256, "state": "uploaded"}
    return repository, asset


def json_response(value, **kwargs):
    return FakeResponse(json.dumps(value).encode(), **kwargs)


def responses(binary=None, *, repository=None, asset=None, contract=CONTRACT):
    repo, ast = metadata(contract)
    return [json_response(repo if repository is None else repository),
            json_response(ast if asset is None else asset),
            binary if binary is not None else FakeResponse(BODY)]


class DownloaderTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="synthetic-downloader-tests-")
        self.root = Path(self.temporary.name)
        self.checkout = self.root / "checkout"
        self.checkout.mkdir()
        self.output = self.root / "official.zip"
        self.clock = FakeClock()
        # A production transport accidentally invoked by any ordinary test fails
        # immediately; never inspect the process environment for credentials.
        self.no_network = patch.object(d.HTTPSTransport, "open", side_effect=AssertionError("Network forbidden"))
        self.no_network.start()
        self.addCleanup(self.no_network.stop)
        self.addCleanup(self.temporary.cleanup)

    def run_download(self, reply=None, *, contract=CONTRACT, token=TOKEN, output=None, observer=None, **kwargs):
        self.transport = FakeTransport(reply if reply is not None else responses(),
                                       clock=self.clock, **kwargs)
        return d.download(output or self.output, token, transport=self.transport,
                          clock=self.clock, checkout=self.checkout, contract=contract, observer=observer)

    def assert_failure(self, category, reply, **kwargs):
        with self.assertRaises(d.DownloadError) as caught:
            self.run_download(reply, **kwargs)
        self.assertEqual(caught.exception.category, category)
        rendered = str(caught.exception)
        for secret in (TOKEN, SIGNED, "synthetic-sensitive-query", PRIVATE):
            self.assertNotIn(secret, rendered)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.glob(".official-skill-*.tmp")), [])
        return caught.exception

    def test_observation_exact_order_and_before_follow_or_body(self):
        for hops in (0, 1, 2):
            with self.subTest(hops=hops):
                records = []
                reply = responses()
                redirects = [FakeResponse(status=302, headers=[("Location", url)])
                             for url in (SIGNED, SIGNED2)[:hops]]
                final = reply[-1]
                reply[-1:] = redirects + [final]
                def observe(record):
                    self.assertEqual(final.read_sizes, [])
                    self.assertEqual(len(self.transport.requests), 3 + len(records))
                    records.append(record)
                self.run_download(reply, observer=observe)
                expected = [{"event":"source_origin", "phase":"redirect", "status":302,
                             "origin":"https://release-assets.githubusercontent.com", "accepted":True}] * hops
                if not hops:
                    expected = [{"event":"source_origin", "phase":"initial", "status":200,
                                 "origin":"https://api.github.com", "accepted":True}]
                self.assertEqual(records, expected)
                self.output.unlink()

    def test_observation_rejected_urls_never_follow_or_process_body(self):
        for url in ("https://evil.example/?"+TOKEN, "https://user@release-assets.githubusercontent.com/x",
                    "https://release-assets.githubusercontent.com:444/x", SIGNED+"#"+PRIVATE):
            records=[];binary=FakeResponse(PRIVATE.encode(), status=302, headers=[("Location",url)])
            self.assert_failure("invalid_url", responses(binary), observer=records.append)
            self.assertEqual(records,[{"event":"source_origin", "phase":"redirect", "status":302,
                                      "origin":"unapproved-or-invalid", "accepted":False}])
            self.assertEqual(len(self.transport.requests),3)
            self.assertEqual(binary.read_sizes,[]);self.assertTrue(binary.closed)

    def test_observation_failure_categories_no_extra_records(self):
        cases=[(FakeResponse(status=302),"missing_location"),
               (FakeResponse(status=302,headers=[("Location",SIGNED),("Location",SIGNED2)]),"invalid_headers"),
               (FakeResponse(status=301),"http_status")]
        for binary,category in cases:
            records=[]
            self.assert_failure(category,responses(binary),observer=records.append)
            self.assertEqual(records,[]);self.assertEqual(binary.read_sizes,[])
        records=[]
        reply=responses(FakeResponse(status=302,headers=[("Location",SIGNED)]))
        reply += [FakeResponse(status=302,headers=[("Location",SIGNED2)]),
                  FakeResponse(status=302,headers=[("Location",SIGNED3)])]
        self.assert_failure("redirect_limit",reply,observer=records.append)
        self.assertEqual(len(records),2)

    def test_observation_metadata_failure_has_no_record(self):
        records=[];reply=responses();reply[0]=FakeResponse(status=302,headers=[("Location",SIGNED)])
        self.assert_failure("http_status",reply,observer=records.append)
        self.assertEqual(records,[])

    def test_observation_acceptance_is_not_hash_success(self):
        records=[]
        self.assert_failure("hash_mismatch",responses(FakeResponse(BODY[:-1]+b"x")),observer=records.append)
        self.assertEqual(len(records),1);self.assertIs(records[0]["accepted"],True)

    def test_observation_callback_errors_sanitized_closed_and_cleaned(self):
        for error in (ValueError(TOKEN+SIGNED+PRIVATE), d.DownloadError(TOKEN,SIGNED), OSError(PRIVATE)):
            for redirected in (False,True):
                binary=FakeResponse(PRIVATE.encode(),status=302,headers=[("Location",SIGNED)]) if redirected else FakeResponse(BODY)
                def broken(_record): raise error
                caught=self.assert_failure("local_error",responses(binary),observer=broken)
                self.assertEqual(str(caught),"download_failed category=local_error endpoint=observation")
                self.assertEqual(binary.read_sizes,[]);self.assertTrue(binary.closed)
                self.assertEqual(len(self.transport.requests),3)

    def test_observation_stderr_only_fixed_literals_no_secrets(self):
        stdout,stderr=io.StringIO(),io.StringIO()
        reply=responses(FakeResponse(status=302,headers=[("Location",SIGNED)]))+[FakeResponse(BODY)]
        with contextlib.redirect_stdout(stdout),contextlib.redirect_stderr(stderr):
            self.run_download(reply,observer=d._write_observation)
        self.assertEqual(stdout.getvalue(),"")
        record=json.loads(stderr.getvalue());self.assertEqual(record["origin"],"https://release-assets.githubusercontent.com")
        for secret in (TOKEN,SIGNED,PRIVATE,"synthetic-sensitive-query"):
            self.assertNotIn(secret,stdout.getvalue()+stderr.getvalue())

    def test_observation_stderr_write_failure_is_safe(self):
        binary=FakeResponse(BODY)
        with patch.object(d.sys,"stderr") as stderr:
            stderr.write.side_effect=OSError(TOKEN+SIGNED+PRIVATE)
            self.assert_failure("local_error",responses(binary),observer=d._write_observation)
        self.assertEqual(binary.read_sizes,[]);self.assertTrue(binary.closed)

    def test_initial_200_exact_bytes_private_mode_and_closed_responses(self):
        reply = responses()
        result = self.run_download(reply)
        self.assertEqual(result, self.output)
        self.assertEqual(result.read_bytes(), BODY)
        self.assertEqual(stat.S_IMODE(result.stat().st_mode), 0o600)
        self.assertTrue(all(r.closed for r in reply))
        self.assertEqual([r[0] for r in self.transport.requests],
                         [d.REPOSITORY_URL, d.ASSET_URL, d.ASSET_URL])
        for _, headers, connect, read in self.transport.requests:
            self.assertEqual(headers["Authorization"], "Bearer " + TOKEN)
            self.assertEqual(headers["X-GitHub-Api-Version"], "2022-11-28")
            self.assertEqual(headers["Accept-Encoding"], "identity")
            self.assertLessEqual(connect, 5)
            self.assertLessEqual(read, 10)

    def test_cross_origin_302_strips_all_sensitive_headers(self):
        redirect = FakeResponse(status=302, headers=[("Location", SIGNED)])
        reply = responses(redirect) + [FakeResponse(BODY)]
        self.run_download(reply)
        self.assertEqual(self.transport.requests[-1][1],
                         {"Accept": "application/octet-stream", "User-Agent": d.USER_AGENT})
        self.assertTrue(redirect.closed)
        self.assertEqual(redirect.read_sizes, [])

    def test_two_allowed_redirects_strip_every_time(self):
        reply = responses(FakeResponse(status=302, headers=[("Location", SIGNED)]))
        reply += [FakeResponse(status=307, headers=[("Location", SIGNED2)]), FakeResponse(BODY)]
        self.run_download(reply)
        for _, headers, _, _ in self.transport.requests[3:]:
            self.assertEqual(set(headers), {"Accept", "User-Agent"})
            self.assertNotIn(TOKEN, repr(headers))

    def test_all_supported_redirect_statuses(self):
        for code in (302, 303, 307, 308):
            with self.subTest(code=code):
                self.run_download(responses(FakeResponse(status=code, headers=[("Location", SIGNED)]))
                                  + [FakeResponse(BODY)])
                self.output.unlink()

    def test_rejects_disallowed_redirect_url_forms(self):
        bad = [
            "https://evil.example/file", "https://sub.release-assets.githubusercontent.com/file",
            "https://release-assets.githubusercontent.com.evil.example/file", "https://github.com/file",
            "http://release-assets.githubusercontent.com/file", "https://user@release-assets.githubusercontent.com/file",
            "https://user:pass@release-assets.githubusercontent.com/file", "https://127.0.0.1/file",
            "https://[::1]/file", "https://localhost/file", "https://release-assets.githubusercontent.com:444/file",
            "https://release-assets.githubusercontent.com:0443/file", "https://release-assets.githubusercontent.com:/file",
            "https://release-assets.githubusercontent.com/file#fragment", "https://release-assets.githubusercontent.com/file#",
            "https://release-assets.githubusercontent.com./file", "https://RELEASE-ASSETS.githubusercontent.com/file",
            "https://release-assets.githubusercontent.com%2eevil.example/file", "https://[malformed/file",
            "https://rélease-assets.githubusercontent.com/file", "https://release-assets.githubusercontent.com\\@evil.example/file",
            "https://release-assets.githubusercontent.com/\nfile", " https://release-assets.githubusercontent.com/file",
            "https://release-assets.githubusercontent.com//file", "//release-assets.githubusercontent.com/file",
            "/relative/path", d.ASSET_URL, d.REPOSITORY_URL, d.ASSET_URL + "?secret=bad",
            "https://release-assets.githubusercontent.com/" + "a" * 16384,
        ]
        for location in bad:
            with self.subTest(location=location[:90]):
                self.assert_failure("invalid_url", responses(FakeResponse(status=302, headers=[("Location", location)])))
                self.assertEqual(len(self.transport.requests), 3)

    def test_explicit_443_release_host_is_allowed(self):
        url = "https://release-assets.githubusercontent.com:443/path?opaque=still-not-logged"
        self.run_download(responses(FakeResponse(status=302, headers=[("Location", url)])) + [FakeResponse(BODY)])

    def test_initial_urls_are_exact_and_never_response_derived(self):
        for url in (d.ASSET_URL + "?x=1", d.ASSET_URL + "/", d.REPOSITORY_URL.replace("https", "http"),
                    d.ASSET_URL.replace("api.github.com", "api.github.com:443"), SIGNED):
            with self.subTest(url=url):
                with self.assertRaises(d.DownloadError):
                    d._validated_url(url, initial=True)

    def test_missing_location(self):
        for headers in ([], [("Location", "")]):
            with self.subTest(headers=headers):
                self.assert_failure("missing_location", responses(FakeResponse(status=302, headers=headers)))

    def test_duplicate_location_is_rejected(self):
        self.assert_failure("invalid_headers", responses(FakeResponse(status=302, headers=[("Location", SIGNED), ("location", SIGNED2)])))

    def test_redirect_loop(self):
        reply = responses(FakeResponse(status=302, headers=[("Location", SIGNED)]))
        reply += [FakeResponse(status=302, headers=[("Location", SIGNED)])]
        self.assert_failure("redirect_loop", reply)

    def test_redirect_overflow(self):
        reply = responses(FakeResponse(status=302, headers=[("Location", SIGNED)]))
        reply += [FakeResponse(status=302, headers=[("Location", SIGNED2)]),
                  FakeResponse(status=302, headers=[("Location", SIGNED3)])]
        self.assert_failure("redirect_limit", reply)
        self.assertEqual(len(self.transport.requests), 5)

    def test_back_redirect_to_api_never_reattaches_token(self):
        reply = responses(FakeResponse(status=302, headers=[("Location", SIGNED)]))
        reply += [FakeResponse(status=302, headers=[("Location", d.ASSET_URL)])]
        self.assert_failure("invalid_url", reply)
        self.assertEqual(set(self.transport.requests[-1][1]), {"Accept", "User-Agent"})

    def test_metadata_and_binary_denial_statuses_and_other_statuses(self):
        for stage in (0, 1, 2):
            for status in (401, 403, 404, 201, 204, 301, 304, 418, 500):
                with self.subTest(stage=stage, status=status):
                    reply = responses()
                    reply[stage] = FakeResponse(PRIVATE.encode(), status=status)
                    error = self.assert_failure("http_status", reply)
                    self.assertEqual(error.status, status)
                    self.assertEqual(reply[stage].read_sizes, [])

    def test_metadata_redirect_never_followed(self):
        for stage in (0, 1):
            for status in (302, 303, 307, 308):
                with self.subTest(stage=stage, status=status):
                    reply = responses()
                    reply[stage] = FakeResponse(status=status, headers=[("Location", SIGNED)])
                    self.assert_failure("http_status", reply)
                    self.assertEqual(len(self.transport.requests), stage + 1)

    def test_invalid_http_status_types(self):
        for value in (True, "200", 99, 600):
            with self.subTest(value=value):
                reply = responses()
                reply[0].status = value
                self.assert_failure("invalid_status", reply)

    def test_repository_privacy_identity_and_types(self):
        for key, value in (("private", False), ("private", None), ("private", 1),
                           ("full_name", "1235357/other"), ("id", 1), ("id", True), ("id", str(d.REPOSITORY_ID))):
            with self.subTest(key=key, value=value):
                repo, _ = metadata()
                repo[key] = value
                self.assert_failure("metadata_mismatch", responses(repository=repo))
                self.assertEqual(len(self.transport.requests), 1)

    def test_asset_all_identity_fields(self):
        for key, value in (("id", 1), ("id", True), ("id", str(d.ASSET_ID)), ("name", "other.zip"),
                           ("size", CONTRACT.size - 1), ("size", True), ("size", str(CONTRACT.size)),
                           ("state", "new"), ("state", None), ("digest", "sha256:" + "0" * 64),
                           ("digest", None), ("digest", CONTRACT.sha256), ("digest", "SHA256:" + CONTRACT.sha256)):
            with self.subTest(key=key, value=value):
                _, asset = metadata()
                asset[key] = value
                self.assert_failure("metadata_mismatch", responses(asset=asset))
                self.assertEqual(len(self.transport.requests), 2)

    def test_absent_digest_and_other_fields(self):
        for key in ("id", "name", "size", "digest", "state"):
            with self.subTest(key=key):
                _, asset = metadata()
                del asset[key]
                self.assert_failure("metadata_mismatch", responses(asset=asset))

    def test_malformed_truncated_invalid_utf8_nonobject_duplicate_json(self):
        bad = (b"{", b'{"id":', b"\xff", b"[]", b"null", b'{"x":1,"x":2}',
               b'{"x":NaN}', b'{"x":Infinity}', b'{"x":' + b"[" * 2000 + b"0" + b"]" * 2000 + b"}")
        for stage in (0, 1):
            for body in bad:
                with self.subTest(stage=stage, body=body[:30]):
                    reply = responses()
                    reply[stage] = FakeResponse(body)
                    self.assert_failure("metadata_json", reply)

    def test_oversize_metadata_even_without_content_length(self):
        for stage, maximum in ((0, d.REPOSITORY_LIMIT), (1, d.ASSET_METADATA_LIMIT)):
            with self.subTest(stage=stage):
                reply = responses()
                reply[stage] = FakeResponse(b" " * (maximum + 1))
                self.assert_failure("body_limit", reply)
                self.assertEqual(reply[stage].offset, maximum + 1)

    def test_metadata_exact_bounds_succeed(self):
        repo, asset = metadata()
        reply = []
        for value, limit in ((repo, d.REPOSITORY_LIMIT), (asset, d.ASSET_METADATA_LIMIT)):
            raw = json.dumps(value).encode()
            reply.append(FakeResponse(raw + b" " * (limit - len(raw)), headers=[("Content-Length", str(limit))]))
        self.run_download(reply + [FakeResponse(BODY)])

    def test_declared_metadata_limit_fails_before_body(self):
        for stage, limit in ((0, d.REPOSITORY_LIMIT), (1, d.ASSET_METADATA_LIMIT)):
            with self.subTest(stage=stage):
                reply = responses()
                reply[stage].headers = [("Content-Length", str(limit + 1))]
                self.assert_failure("body_limit", reply)
                self.assertEqual(reply[stage].read_sizes, [])

    def test_connect_timeouts_sanitized_no_retry(self):
        for stage in (0, 1, 2):
            with self.subTest(stage=stage):
                reply = responses()
                reply[stage] = TimeoutError(TOKEN + SIGNED + PRIVATE)
                self.assert_failure("timeout", reply)
                self.assertEqual(len(self.transport.requests), stage + 1)

    def test_read_timeouts_sanitized(self):
        for stage in (0, 1, 2):
            with self.subTest(stage=stage):
                reply = responses()
                reply[stage].error = TimeoutError(TOKEN + SIGNED + PRIVATE)
                self.assert_failure("timeout", reply)
                self.assertTrue(reply[stage].closed)

    def test_transport_errors_never_expose_exception(self):
        for kind in (OSError, http.client.HTTPException, ValueError):
            for stage in (0, 1, 2):
                with self.subTest(kind=kind, stage=stage):
                    reply = responses()
                    reply[stage] = kind(TOKEN + SIGNED + PRIVATE)
                    self.assert_failure("transport_error", reply)

    def test_metadata_absolute_deadline_open_and_read(self):
        self.assert_failure("response_deadline", responses(), open_delays=[30])
        self.clock.value = 0
        reply = responses()
        reply[0].on_read = lambda response: self.clock.advance(30)
        self.assert_failure("response_deadline", reply)

    def test_metadata_deadline_includes_json_parsing(self):
        original = d._json_object
        def slow_parse(data, endpoint):
            value = original(data, endpoint)
            self.clock.advance(30)
            return value
        with patch.object(d, "_json_object", side_effect=slow_parse):
            self.assert_failure("response_deadline", responses())

    def test_binary_absolute_deadline_across_redirects(self):
        reply = responses(FakeResponse(status=302, headers=[("Location", SIGNED)])) + [FakeResponse(BODY)]
        self.assert_failure("response_deadline", reply, open_delays=[0, 0, 70, 51])

    def test_binary_read_absolute_deadline(self):
        response = FakeResponse(BODY, on_read=lambda response: self.clock.advance(120))
        self.assert_failure("response_deadline", responses(response))

    def test_process_deadline_cooperatively_enforced(self):
        # The workflow's real OS-level timeout remains a separate integration gate.
        reply = responses(FakeResponse(status=302, headers=[("Location", SIGNED)])) + [FakeResponse(BODY)]
        self.assert_failure("process_deadline", reply, open_delays=[29, 29, 70, 52])

    def test_remaining_deadline_reduces_socket_timeouts(self):
        budget = d.Budget(self.clock, 2.5, 180, "binary")
        self.assertEqual(budget.timeout(d.CONNECT_SECONDS), 2.5)
        self.assertEqual(budget.timeout(d.READ_SECONDS), 2.5)
        self.clock.advance(2)
        self.assertEqual(budget.timeout(d.READ_SECONDS), 0.5)
        self.clock.advance(0.5)
        with self.assertRaises(d.DownloadError):
            budget.timeout(d.READ_SECONDS)

    def test_full_frozen_length_synthetic_body_and_chunk_bound(self):
        body = b"PK\x03\x04" + b"f" * (d.ASSET_BYTES - 4)
        contract = d.AssetContract(len(body), hashlib.sha256(body).hexdigest())
        binary = FakeResponse(body, headers=[("Content-Length", str(len(body)))])
        self.run_download(responses(binary, contract=contract), contract=contract)
        self.assertEqual(self.output.stat().st_size, d.ASSET_BYTES)
        self.assertLessEqual(max(binary.read_sizes), 65536)
        self.assertEqual(binary.read_sizes[-1], 1)

    def test_first_extra_byte_rejected_with_and_without_length(self):
        for headers in ([], [("Content-Length", str(len(BODY))) ]):
            with self.subTest(headers=headers):
                binary = FakeResponse(BODY + b"x" * 100, headers=headers)
                self.assert_failure("body_limit", responses(binary))
                self.assertEqual(binary.offset, len(BODY) + 1)

    def test_short_binary(self):
        self.assert_failure("length_mismatch", responses(FakeResponse(BODY[:-1])))

    def test_false_content_length_short_long_and_non_numeric(self):
        for length, category in ((str(len(BODY) - 1), "length_mismatch"),
                                 (str(len(BODY) + 1), "body_limit"),
                                 ("-1", "invalid_length"), ("+1", "invalid_length"),
                                 (" 1", "invalid_length"), ("01", "invalid_length"),
                                 ("1,1", "invalid_length"), ("x", "invalid_length"),
                                 ("9" * 30, "invalid_length")):
            with self.subTest(length=length):
                self.assert_failure(category, responses(FakeResponse(BODY, headers=[("Content-Length", length)])))

    def test_metadata_content_length_inconsistency(self):
        for stage in (0, 1):
            with self.subTest(stage=stage):
                reply = responses()
                reply[stage].headers = [("Content-Length", str(len(reply[stage].body) - 1))]
                self.assert_failure("length_mismatch", reply)

    def test_duplicate_and_conflicting_headers(self):
        for headers in ([('Content-Length', str(len(BODY))), ('content-length', str(len(BODY)))],
                        [('Transfer-Encoding', 'chunked'), ('Content-Length', str(len(BODY)))],
                        [('Transfer-Encoding', 'gzip')], [('Content-Encoding', 'identity'), ('content-encoding', 'identity')]):
            with self.subTest(headers=headers):
                self.assert_failure("invalid_headers", responses(FakeResponse(BODY, headers=headers)))

    def test_content_encoding_rejected_for_every_stage(self):
        for stage in (0, 1, 2):
            for encoding in ("gzip", "br", "deflate", "identity,gzip", ""):
                with self.subTest(stage=stage, encoding=encoding):
                    reply = responses()
                    reply[stage].headers = [("Content-Encoding", encoding)]
                    self.assert_failure("content_encoding", reply)
                    self.assertEqual(reply[stage].read_sizes, [])

    def test_identity_encoding_accepted(self):
        reply = responses()
        for item in reply:
            item.headers = [("Content-Encoding", "identity")]
        self.run_download(reply)

    def test_json_text_and_compressed_binary_masquerades_rejected(self):
        for content_type in ("application/json", "application/problem+json", "text/plain", "application/gzip"):
            with self.subTest(content_type=content_type):
                self.assert_failure("binary_content_type", responses(FakeResponse(PRIVATE.encode(), headers=[("Content-Type", content_type)])))
        self.assert_failure("binary_signature", responses(FakeResponse(b"{\"x\":\"" + b"x" * (len(BODY) - 6))))

    def test_zip_signature_can_span_chunks(self):
        self.run_download(responses(FakeResponse(BODY, chunk_size=1)))

    def test_hash_mismatch(self):
        wrong = BODY[:-1] + b"!"
        self.assert_failure("hash_mismatch", responses(FakeResponse(wrong)))

    def test_transport_overread_is_rejected(self):
        binary = FakeResponse(BODY)
        binary.read = lambda size, budget: b"x" * (size + 1)
        self.assert_failure("invalid_read", responses(binary))

    def test_invalid_read_type(self):
        binary = FakeResponse(BODY)
        binary.read = lambda size, budget: "not-bytes"
        self.assert_failure("invalid_read", responses(binary))

    def test_existing_destination_is_preserved_without_request(self):
        self.output.write_bytes(b"existing-user-file")
        with self.assertRaises(d.DownloadError) as caught:
            self.run_download()
        self.assertEqual(caught.exception.category, "output_exists")
        self.assertEqual(self.output.read_bytes(), b"existing-user-file")
        self.assertEqual(self.transport.requests, [])

    def test_destination_symlink_and_dangling_symlink_rejected(self):
        for existing in (True, False):
            with self.subTest(existing=existing):
                target = self.root / "other"
                if existing:
                    target.write_bytes(b"user-data")
                self.output.symlink_to(target)
                with self.assertRaises(d.DownloadError) as caught:
                    self.run_download()
                self.assertEqual(caught.exception.category, "output_exists")
                self.assertTrue(self.output.is_symlink())
                self.assertEqual(self.transport.requests, [])
                self.output.unlink()
                if existing:
                    self.assertEqual(target.read_bytes(), b"user-data")
                    target.unlink()

    def test_output_inside_checkout_and_symlink_alias_rejected(self):
        alias = self.root / "alias"
        alias.symlink_to(self.checkout, target_is_directory=True)
        for output in (self.checkout / "x.zip", alias / "x.zip"):
            with self.subTest(output=output):
                with self.assertRaises(d.DownloadError) as caught:
                    self.run_download(output=output)
                self.assertEqual(caught.exception.category, "output_inside_checkout")
                self.assertEqual(self.transport.requests, [])

    def test_failure_cleanup_touches_only_own_temp(self):
        unrelated = self.root / ".official-skill-not-ours.tmp"
        unrelated.write_bytes(b"old-file")
        reply = responses(FakeResponse(BODY[:-1]))
        with self.assertRaises(d.DownloadError):
            self.run_download(reply)
        self.assertFalse(self.output.exists())
        self.assertEqual(list(self.root.glob(".official-skill-*.tmp")), [unrelated])
        self.assertEqual(unrelated.read_bytes(), b"old-file")

    def test_destination_created_mid_download_is_never_overwritten(self):
        def race(response):
            self.output.write_bytes(b"created-by-someone-else")
        with self.assertRaises(d.DownloadError) as caught:
            self.run_download(responses(FakeResponse(BODY, on_read=race)))
        self.assertEqual(caught.exception.category, "output_exists")
        self.assertEqual(self.output.read_bytes(), b"created-by-someone-else")
        self.assertEqual(list(self.root.glob(".official-skill-*.tmp")), [])

    def test_cleanup_does_not_unlink_replacement_inode(self):
        owned = self.root / "owned"
        owned.write_bytes(b"ours")
        info = owned.stat()
        owned.rename(self.root / "original-moved")
        owned.write_bytes(b"replacement-user-file")
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            d._remove_owned(fd, owned.name, (info.st_dev, info.st_ino))
        finally:
            os.close(fd)
        self.assertEqual(owned.read_bytes(), b"replacement-user-file")

    def test_replaced_temporary_prevents_publication(self):
        def replace_temp(response):
            if response.offset == 0:
                temporary, = self.root.glob(".official-skill-*.tmp")
                temporary.rename(self.root / "original-moved")
                temporary.write_bytes(b"replacement-user-file")
        with self.assertRaises(d.DownloadError) as caught:
            self.run_download(responses(FakeResponse(BODY, on_read=replace_temp)))
        self.assertEqual(caught.exception.category, "temporary_replaced")
        self.assertFalse(self.output.exists())
        temporary, = self.root.glob(".official-skill-*.tmp")
        self.assertEqual(temporary.read_bytes(), b"replacement-user-file")

    def test_invalid_token_fails_without_transport_or_file(self):
        for token in ("", "x\ny", "x\ry", "x y", "é", "x" * 8193, None):
            with self.subTest(token_type=type(token).__name__):
                self.assert_failure("token_invalid", responses(), token=token)
                self.assertEqual(self.transport.requests, [])

    def test_invalid_contract_has_no_network(self):
        for contract in (d.AssetContract(True, "0" * 64), d.AssetContract(3, "0" * 64),
                         d.AssetContract(d.ASSET_BYTES + 1, "0" * 64), d.AssetContract(4, "BAD")):
            with self.subTest(contract=contract):
                self.assert_failure("invalid_contract", responses(), contract=contract)
                self.assertEqual(self.transport.requests, [])


class LocalCLITests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="synthetic-downloader-cli-")
        self.root = Path(self.temporary.name)
        self.lock = self.root / "source-lock.json"
        self.lock.write_text(json.dumps(d.EXPECTED_LOCK))
        self.patch_lock = patch.object(d, "LOCK_PATH", self.lock)
        self.patch_lock.start()
        self.no_network = patch.object(d.HTTPSTransport, "open", side_effect=AssertionError("Network forbidden"))
        self.no_network.start()
        self.addCleanup(self.no_network.stop)
        self.addCleanup(self.patch_lock.stop)
        self.addCleanup(self.temporary.cleanup)

    def test_exact_known_lock(self):
        d._load_known_lock()

    def test_lock_mutation_every_top_level_field(self):
        for key in d.EXPECTED_LOCK:
            with self.subTest(key=key):
                changed = copy.deepcopy(d.EXPECTED_LOCK)
                changed[key] = None
                self.lock.write_text(json.dumps(changed))
                with self.assertRaises(d.DownloadError):
                    d._load_known_lock()

    def test_lock_missing_extra_duplicate_boolean_and_bad_json_rejected(self):
        bad = [b"{", b" " * 65537, b'{"schema":"a","schema":"b"}']
        changed = copy.deepcopy(d.EXPECTED_LOCK)
        changed["unexpected"] = True
        bad.append(json.dumps(changed).encode())
        changed = copy.deepcopy(d.EXPECTED_LOCK)
        changed["asset_id"] = True
        bad.append(json.dumps(changed).encode())
        for raw in bad:
            with self.subTest(raw=raw[:40]):
                self.lock.write_bytes(raw)
                with self.assertRaises(d.DownloadError):
                    d._load_known_lock()
        self.lock.unlink()
        with self.assertRaises(d.DownloadError):
            d._load_known_lock()

    def test_lock_symlink_rejected(self):
        real = self.root / "real.json"
        self.lock.rename(real)
        self.lock.symlink_to(real)
        with self.assertRaises(d.DownloadError):
            d._load_known_lock()

    def test_cli_rejects_all_override_options_without_echo(self):
        for option in ("--url", "--source-url", "--source-sha256", "--overlay", "--fixture", "--lock", "--token", "--out"):
            with self.subTest(option=option):
                stdout, stderr = io.StringIO(), io.StringIO()
                with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                    result = d.main(["--output", str(self.root / "x.zip"), option, TOKEN + SIGNED + PRIVATE])
                self.assertEqual(result, 1)
                self.assertEqual(stdout.getvalue(), "")
                for secret in (TOKEN, SIGNED, PRIVATE):
                    self.assertNotIn(secret, stderr.getvalue())

    def test_cli_missing_output_fails_before_token_read(self):
        class ForbiddenEnvironment:
            def get(self, key, default=None):
                if key == "GH_TOKEN":
                    raise AssertionError("Credentials must not be read")
                return default

            def __getitem__(self, key):
                raise KeyError(key)
        with patch.object(d.os, "environ", ForbiddenEnvironment()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(d.main([]), 1)

    def test_cli_missing_lock_fails_before_token_read(self):
        self.lock.unlink()
        class ForbiddenEnvironment:
            def get(self, key, default=None):
                if key == "GH_TOKEN":
                    raise AssertionError("Credentials must not be read")
                return default

            def __getitem__(self, key):
                raise KeyError(key)
        stderr = io.StringIO()
        with patch.object(d.os, "environ", ForbiddenEnvironment()), contextlib.redirect_stderr(stderr):
            self.assertEqual(d.main(["--output", str(self.root / "x.zip")]), 1)
        self.assertIn("lock_unavailable", stderr.getvalue())

    def test_cli_success_path_published_only_after_verified_helper(self):
        output = self.root / "synthetic.zip"
        with patch.object(d.os, "environ", {"GH_TOKEN": TOKEN}), patch.object(d, "download", return_value=output) as call:
            stdout = io.StringIO()
            with contextlib.redirect_stdout(stdout):
                self.assertEqual(d.main(["--output", str(output)]), 0)
            self.assertEqual(stdout.getvalue(), str(output) + "\n")
            self.assertEqual(call.call_args.args, (output, TOKEN))
            self.assertEqual(set(call.call_args.kwargs), {"transport", "observer"})

    def test_cli_failure_has_no_success_path_and_sanitized_error(self):
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(d.os, "environ", {"GH_TOKEN": TOKEN}), patch.object(d, "download", side_effect=OSError(TOKEN + SIGNED + PRIVATE)):
            with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
                self.assertEqual(d.main(["--output", str(self.root / "x.zip")]), 1)
        self.assertEqual(stdout.getvalue(), "")
        self.assertEqual(stderr.getvalue(), "download_failed category=local_error endpoint=cli\n")


class WireSocket:
    """In-memory fake of socket.makefile reference lifetime; no socket is opened."""
    def __init__(self, wire):
        self.wire = wire
        self.timeouts = []
        self.sent = []
        self.closed = False
        self.file = None

    def makefile(self, mode, buffering=-1):
        self.file = io.BytesIO(self.wire)
        return self.file

    def settimeout(self, timeout):
        self.timeouts.append(timeout)

    def sendall(self, data):
        self.sent.append(data)

    def close(self):
        self.closed = True


class WireConnection(http.client.HTTPConnection):
    default_port = 443
    wire = b""
    instances = []

    def __init__(self, host, port, *, timeout, context):
        super().__init__(host, port, timeout=timeout)
        self.instances.append(self)

    def connect(self):
        self.original_socket = WireSocket(self.wire)
        self.sock = self.original_socket


class ExplicitTransportTests(unittest.TestCase):
    def setUp(self):
        WireConnection.instances = []
        self.clock = FakeClock()

    def open_wire(self, wire, *, endpoint="binary", url=SIGNED):
        WireConnection.wire = wire
        budget = d.Budget(self.clock, 120, 180, endpoint)
        with patch.object(d.http.client, "HTTPSConnection", WireConnection):
            response = d.HTTPSTransport().open(url, {"Accept": "application/octet-stream", "User-Agent": d.USER_AGENT}, budget)
        return response, budget

    def test_explicit_transport_wire_headers_and_no_authorization(self):
        response, budget = self.open_wire(b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\nConnection: close\r\n\r\nPK\x03\x04")
        try:
            self.assertEqual(response.read(5, budget), b"PK\x03\x04")
            self.assertEqual(response.read(1, budget), b"")
            wire = b"".join(WireConnection.instances[-1].original_socket.sent)
            self.assertIn(b"Accept-Encoding: identity\r\n", wire)
            self.assertIn(b"Connection: close\r\n", wire)
            self.assertIn(b"Host: release-assets.githubusercontent.com\r\n", wire)
            self.assertNotIn(b"Authorization", wire)
            self.assertNotIn(b"X-GitHub-Api-Version", wire)
        finally:
            response.close()
        self.assertTrue(WireConnection.instances[-1].original_socket.file.closed)

    def test_transport_exposes_first_extra_byte_beyond_content_length(self):
        response, budget = self.open_wire(b"HTTP/1.1 200 OK\r\nContent-Length: 4\r\n\r\nPK\x03\x04EXTRA")
        try:
            with self.assertRaises(d.DownloadError) as caught:
                list(d._chunks(response, 4, budget))
            self.assertEqual(caught.exception.category, "body_limit")
        finally:
            response.close()

    def test_transport_chunked_body_is_bounded(self):
        response, budget = self.open_wire(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n4\r\nPK\x03\x04\r\n1\r\nX\r\n0\r\n\r\n")
        try:
            with self.assertRaises(d.DownloadError) as caught:
                list(d._chunks(response, 4, budget))
            self.assertEqual(caught.exception.category, "body_limit")
        finally:
            response.close()

    def test_header_reads_reduce_timeout_and_stop_at_absolute_deadline(self):
        socket = WireSocket(b"HTTP/1.1 200 OK\r\n\r\n")
        budget = d.Budget(self.clock, 2, 180, "binary")
        reader = d._DeadlineReader(socket, budget)
        try:
            self.clock.advance(1.5)
            reader.readinto(bytearray(1))
            self.assertEqual(socket.timeouts[-1], 0.5)
            self.clock.advance(0.5)
            with self.assertRaises(d.DownloadError) as caught:
                reader.readinto(bytearray(1))
            self.assertEqual(caught.exception.category, "response_deadline")
        finally:
            reader.close()

    def test_redirect_transport_rejects_any_extra_application_header(self):
        budget = d.Budget(self.clock, 120, 180, "binary")
        for name in ("Authorization", "authorization", "Cookie", "X-GitHub-Api-Version", "Referer"):
            headers = {"Accept": "application/octet-stream", "User-Agent": d.USER_AGENT, name: TOKEN}
            with self.subTest(name=name), patch.object(d.http.client, "HTTPSConnection") as connection:
                with self.assertRaises(d.DownloadError) as caught:
                    d.HTTPSTransport().open(SIGNED, headers, budget)
                self.assertEqual(caught.exception.category, "invalid_headers")
                connection.assert_not_called()

    def test_invalid_url_is_blocked_before_connection_creation(self):
        budget = d.Budget(self.clock, 120, 180, "binary")
        with patch.object(d.http.client, "HTTPSConnection") as connection:
            with self.assertRaises(d.DownloadError):
                d.HTTPSTransport().open("https://evil.example/", {}, budget)
            connection.assert_not_called()


if __name__ == "__main__":
    unittest.main()
