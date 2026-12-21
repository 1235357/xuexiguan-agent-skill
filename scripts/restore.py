"""Restore exact original ZIP, original PDF, original vault, or 1.0.0 Obsidian vault.

No recompression, OCR, PDF recomposition, or overwrite of existing bytes.
All parts and the assembled output are checked before it becomes visible.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
from common import ROOT, checked_path, digest, load_json


BOOK_REL_IN_VAULT = "[Course]/README_FIRST_学习观 从感觉懂了到真正学会 - 于建国/学习观"
OBSIDIAN_PREPARED_PREFIX = "Obsidian prepared/"
EDITION_VAULT_REL = "assets/edition-1.0.0/vault"
EDITION_PLUGIN_REL = "assets/edition-1.0.0/plugin"
BINARY_ASSET_PREFIXES = tuple(
    f"{OBSIDIAN_PREPARED_PREFIX}{BOOK_REL_IN_VAULT}/Assets/{sub}/"
    for sub in ("Pages", "Figures", "Fonts", "Original")
)
SUPERSEDED_PLUGIN_FILES = {
    f"{OBSIDIAN_PREPARED_PREFIX}.obsidian/plugins/xuexiguan-reader/{name}"
    for name in ("main.js", "manifest.json", "styles.css")
}


def copy_verified_file(source, output):
    source = Path(source).resolve()
    output = Path(output).resolve()
    expected_size = source.stat().st_size
    expected_sha = digest(source)
    if output.exists():
        if output.is_file() and output.stat().st_size == expected_size and digest(output) == expected_sha:
            return "existing-identical"
        raise ValueError(f"Refusing to overwrite different existing file: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    temp_path = None
    try:
        sha, count = hashlib.sha256(), 0
        with tempfile.NamedTemporaryFile(dir=output.parent, prefix=".restore-", delete=False) as out:
            temp_path = Path(out.name)
            with source.open("rb") as stream:
                for block in iter(lambda: stream.read(1024 * 1024), b""):
                    out.write(block)
                    sha.update(block)
                    count += len(block)
        if count != expected_size or sha.hexdigest() != expected_sha:
            raise ValueError(f"Copied output differs from source: {source}")
        os.link(temp_path, output)
        return "restored-verified"
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


def restore_vault_1_0_0(manifest, destination):
    destination = Path(destination).resolve()
    edition_vault = checked_path(EDITION_VAULT_REL)
    edition_plugin = checked_path(EDITION_PLUGIN_REL)
    if not edition_vault.is_dir() or not edition_plugin.is_dir():
        raise ValueError("Bundled edition-1.0.0 vault or plugin assets are missing")

    book_dest = (destination / BOOK_REL_IN_VAULT).resolve()
    plugin_dest = (destination / ".obsidian/plugins/xuexiguan-reader").resolve()
    if destination not in book_dest.parents or destination not in plugin_dest.parents:
        raise ValueError("Resolved target escapes output directory")

    obsidian_files = 0
    for entry in manifest["entries"]:
        ap = entry["archive_path"]
        if not ap.startswith(OBSIDIAN_PREPARED_PREFIX + ".obsidian/"):
            continue
        if ap in SUPERSEDED_PLUGIN_FILES:
            continue
        rel = ap[len(OBSIDIAN_PREPARED_PREFIX):]
        path = (destination / rel).resolve()
        if destination not in path.parents:
            raise ValueError("Archive path escapes output directory")
        if entry["directory"]:
            path.mkdir(parents=True, exist_ok=True)
        else:
            restore_record(entry, path)
            obsidian_files += 1

    plugin_files = 0
    for src in sorted(edition_plugin.iterdir()):
        if src.is_file():
            copy_verified_file(src, plugin_dest / src.name)
            plugin_files += 1
    plugin_manifest = load_json(plugin_dest / "manifest.json")

    edition_files = 0
    markdown_notes = 0
    drawio_files = 0
    for src in sorted(edition_vault.rglob("*")):
        if not src.is_file():
            continue
        rel = src.relative_to(edition_vault)
        dst = (book_dest / rel).resolve()
        if book_dest not in dst.parents:
            raise ValueError("Edition path escapes book directory")
        copy_verified_file(src, dst)
        edition_files += 1
        if src.suffix.lower() == ".md":
            markdown_notes += 1
        if len(rel.parts) >= 2 and rel.parts[0] == "Assets" and rel.parts[1] == "Drawio":
            drawio_files += 1

    binary_counts = {"page_scans": 0, "figure_crops": 0, "fonts": 0, "pdf": 0}
    pdf_sha256 = None
    for entry in manifest["entries"]:
        if entry["directory"]:
            continue
        ap = entry["archive_path"]
        if not ap.startswith(BINARY_ASSET_PREFIXES):
            continue
        rel = ap[len(OBSIDIAN_PREPARED_PREFIX):]
        dst = (destination / rel).resolve()
        if destination not in dst.parents:
            raise ValueError("Binary archive path escapes output directory")
        restore_record(entry, dst)
        if "/Assets/Pages/" in ap:
            binary_counts["page_scans"] += 1
        elif "/Assets/Figures/" in ap:
            binary_counts["figure_crops"] += 1
        elif "/Assets/Fonts/" in ap:
            binary_counts["fonts"] += 1
        elif "/Assets/Original/" in ap and ap.lower().endswith(".pdf"):
            binary_counts["pdf"] += 1
            pdf_sha256 = entry["sha256"]

    return {
        "status": "restored-verified",
        "edition": "1.0.0",
        "directory": str(destination),
        "book_directory": str(book_dest),
        "plugin_directory": str(plugin_dest),
        "plugin_version": plugin_manifest.get("version"),
        "pdf_sha256": pdf_sha256,
        "counts": {
            "edition_vault_files": edition_files,
            "markdown_notes": markdown_notes,
            "drawio_files": drawio_files,
            "binary_restored_files": sum(binary_counts.values()),
            **binary_counts,
            "plugin_files": plugin_files,
            "obsidian_config_files": obsidian_files,
        },
    }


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
    parser.add_argument("kind", choices=["archive", "pdf", "vault", "vault-1.0.0"])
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
        elif args.kind == "vault-1.0.0":
            result = restore_vault_1_0_0(manifest, args.output)
            print(json.dumps(result, ensure_ascii=False, indent=2))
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
            print(json.dumps({"status": "restored-verified", "directory": str(destination), "files": len(results)}, ensure_ascii=False))
    except (ValueError, OSError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
