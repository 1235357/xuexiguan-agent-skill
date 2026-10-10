"""Restore exact original ZIP, original PDF, or full Obsidian vault.

No recompression, OCR, PDF recomposition, or overwrite of existing bytes.
All parts and the assembled output are checked before it becomes visible.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from common import ROOT, checked_path, digest, load_json


def restore_record(record, output):
    output = Path(output).resolve()
    if output.exists():
        if output.is_file() and output.stat().st_size == record["bytes"] and digest(output) == record["sha256"]:
            return "existing-identical"
        raise ValueError(f"Refusing to overwrite different existing file: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        sha, count = hashlib.sha256(), 0
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".restore-", delete=False) as out:
            temp_path = Path(out.name)
            for part in record["parts"]:
                source = checked_path(part["path"])
                if source.stat().st_size != part["bytes"] or digest(source) != part["sha256"]:
                    raise ValueError(f"Corrupt original part: {part['path']}")
                with source.open("rb") as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        out.write(block); sha.update(block); count += len(block)
        if count != record["bytes"] or sha.hexdigest() != record["sha256"]:
            raise ValueError("Restored output differs from the original")
        # Same-directory hard link publishes all verified bytes atomically and
        # fails if another process created the destination in the meantime.
        os.link(temp_path, output)
        return "restored-verified"
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=["archive", "pdf", "vault"])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = load_json(ROOT / "assets/preservation-manifest.json")
    try:
        if args.kind == "archive":
            result = restore_record(manifest["archive"], args.output)
            print(json.dumps({"status": result, "path": str(args.output.resolve()), "sha256": manifest["archive"]["sha256"]}, ensure_ascii=False))
        elif args.kind == "pdf":
            matches = [x for x in manifest["entries"] if not x["directory"] and x["archive_path"].lower().endswith(".pdf")]
            if len(matches) != 1:
                raise ValueError("Expected one original PDF")
            result = restore_record(matches[0], args.output)
            print(json.dumps({"status": result, "path": str(args.output.resolve()), "sha256": matches[0]["sha256"]}, ensure_ascii=False))
        else:
            destination = args.output.resolve()
            results = []
            for entry in manifest["entries"]:
                path = (destination / entry["archive_path"]).resolve()
                if destination not in path.parents:
                    raise ValueError("Archive path escapes output directory")
                if entry["directory"]:
                    path.mkdir(parents=True, exist_ok=True)
                else:
                    results.append(restore_record(entry, path))
            print(json.dumps({"status": "restored-verified", "directory": str(destination), "files": len(results)}))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
