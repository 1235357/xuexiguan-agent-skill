"""Shared, read-only paths and integrity helpers (Python 3.9+, standard library)."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]


def load_json(path):
    return json.loads(Path(path).read_bytes().decode("utf-8"))


def digest(path):
    sha = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()


def checked_path(relative):
    path = (ROOT / relative).resolve()
    if path != ROOT and ROOT not in path.parents:
        raise ValueError("Path escapes skill directory")
    return path


def catalog():
    return load_json(ROOT / "references/catalog.json")


def reading_catalog():
    """Select only a completely accepted additive proofreading layer."""
    active = ROOT / "references/proofread/active.json"
    if not active.is_file():
        return catalog()
    state = load_json(active)
    report = load_json(checked_path(state["report"]))
    if state.get("complete") is not True or report.get("passed") is not True:
        raise ValueError("Active proofreading layer is incomplete; inspect its report")
    return load_json(checked_path(state["catalog"]))


def read_utf8(relative):
    return checked_path(relative).read_bytes().decode("utf-8")


def absolute(relative):
    return str(checked_path(relative))
