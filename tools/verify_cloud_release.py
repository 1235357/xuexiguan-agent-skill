#!/usr/bin/env python3
"""Verify every cloud ZIP and execute each shipped read-only CLI from extracted bytes."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import zipfile

from build_cloud_skills import acceptance_gate
from build_release import digest, verify_archive

ROOT = Path(__file__).resolve().parents[1]

def packaged_bytes(package: Path, relative: str) -> bytes:
    path = (package / relative).resolve()
    if package not in path.parents or path.is_symlink():
        raise ValueError("Unsafe packaged source path")
    return path.read_bytes() if path.is_file() else gzip.decompress(Path(str(path) + ".gz").read_bytes())


def run(package: Path, script: str, *args: str):
    result = subprocess.run(["python", str(package / "scripts" / script), *args],
                            capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(f"Actual cloud CLI failed: {script}: {result.stderr[-1500:]}")
    return json.loads(result.stdout)


def check(root: Path, assets: Path) -> dict:
    skill = root / "skills/read-xuexiguan"
    acceptance = acceptance_gate(skill)
    catalog = json.loads((skill / "references/catalog.json").read_bytes())
    collection = json.loads((assets / "cloud-release-assets.json").read_bytes())
    if collection.get("package_count") != 37 or len(collection["packages"]) != 37:
        raise ValueError("Expected exactly 37 cloud Skills")
    rows = {row["unit_id"]: row for row in collection["packages"]}
    if set(rows) != {u["id"] for u in catalog["units"]}:
        raise ValueError("Cloud Skills do not match all original units")
    results = []
    source_common = (skill / "scripts/common.py").read_bytes()
    source_skill = (skill / "SKILL.md").read_bytes()
    for unit in catalog["units"]:
        row = rows[unit["id"]]
        archive = assets / row["file"]
        if archive.stat().st_size != row["size"] or digest(archive) != row["sha256"]:
            raise ValueError("Cloud asset differs from its release checksum")
        archive_check = verify_archive(archive, root=root)
        with tempfile.TemporaryDirectory(prefix="cloud skill verification ") as temporary:
            with zipfile.ZipFile(archive) as z:
                z.extractall(temporary)
            package = Path(temporary) / archive_check["root"]
            integrity = run(package, "platform_package.py", "--verify")
            evidence = json.loads(packaged_bytes(package, f"references/study-evidence/{unit['id']}.json"))
            for case in evidence.get("held_out_validation", []):
                if not case.get("answer_skill_path"):
                    raise ValueError("Held-out raw answer source is not independently packaged")
                raw_answer = packaged_bytes(package, case["answer_skill_path"])
                if hashlib.sha256(raw_answer).hexdigest() != case.get("answer_file_sha256"):
                    raise ValueError("Packaged held-out answer provenance differs")
            index = run(package, "book.py", "index")
            if index["counts"] != {"pages": 350, "units": 37, "segments": 1055,
                                    "concepts": 247, "figures": 83, "drawings": 4, "notes": 56}:
                raise ValueError("Packaged canonical catalogue counts changed")
            study = run(package, "study.py", "chapter", unit["id"], "--json")
            original = (skill / unit["text_path"]).read_bytes().decode("utf-8")
            if "".join(segment["original_text"] for segment in study["segments"]) != original:
                raise ValueError("Cloud study omits or changes original paragraphs")
            annotations = run(package, "book.py", "annotation", unit["id"], "--json")
            old_annotation = (skill / unit["annotation_path"]).read_bytes().decode("utf-8")
            if annotations.get("text") != old_annotation:
                raise ValueError("Cloud package old annotation differs")
            packet = run(package, "understanding.py", "packet", unit["id"], "--json", "--with-prior-definitions", "--include-annotations")
            if packet.get("complete_original_text") != original or "".join(block["complete_original_text"] for block in packet["source_blocks"]) != original:
                raise ValueError("Cloud full original packet differs from source")
            if packet.get("previous_editor_annotation", {}).get("text") != old_annotation or "earlier_definition_source_blocks" not in packet:
                raise ValueError("Cloud prior-definition or old annotation packet is incomplete")
            for note in catalog["notes"]:
                if (package / note["path"]).read_bytes() != (skill / note["path"]).read_bytes():
                    raise ValueError("Original cloud Markdown note changed")
            for drawing in catalog["drawings"]:
                scene = run(package, "book.py", "drawing", drawing["id"], "--json")
                source_scene = json.loads((skill / drawing["scene_path"]).read_bytes())
                if scene.get("scene") != source_scene:
                    raise ValueError("Cloud Excalidraw scene loses original properties")
            for page in packet["scan_pages"]:
                if not Path(page["absolute_path"]).is_file():
                    raise ValueError("Current-unit original scan is unavailable")
            for figure in packet["original_figures"]:
                if not Path(figure["absolute_path"]).is_file():
                    raise ValueError("Current-unit original figure is unavailable")
            site = run(package, "author_site.py", "verify")
            if site.get("status") != "PASS" or site.get("atlas_chapters") != 34 or site.get("atlas_concepts") != 296 or len(site.get("guide_versions", [])) != 2:
                raise ValueError("Packaged author-site sources failed verification")
            if (package / "references/canonical-skill.md").read_bytes() != source_skill:
                raise ValueError("Canonical SKILL copy changed")
            if (package / "scripts/canonical-common.py").read_bytes() != source_common:
                raise ValueError("Canonical common.py copy changed")
            results.append({"unit_id": unit["id"], "asset": row["file"],
                "all_archive_and_decoded_source_bytes_match": True,
                "actual_platform_verify_passed": integrity["passed"],
                "actual_book_index_passed": True,
                "actual_complete_original_study_passed": True,
                "actual_old_annotation_read_passed": True,
                "actual_prior_definitions_packet_passed": bool(packet),
                "actual_complete_scene_read_passed": 4,
                "actual_author_site_verify_passed": True,
                "uncompressed_bytes": integrity["uncompressed_bytes"]})
            print(json.dumps({"unit_id": unit["id"], "actual_shipped_cli_execution": "passed"}), flush=True)
    return {"schema": "cloud-release-executed/1", "passed": True,
            "packages_actually_extracted_and_executed": len(results),
            "original_text_pages_in_each_package": 350,
            "original_segments_in_each_package": 1055,
            "original_markdown_notes_in_each_package": 56,
            "collective_original_scans": 350, "collective_original_figures": 83,
            "maximum_actual_uncompressed_bytes": max(row["uncompressed_bytes"] for row in results),
            "hosted_account_import_tested": False,
            "acceptance_evidence": acceptance, "results": results,
            "semantic_truth_certified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    report = check(args.root.resolve(), args.assets.resolve())
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value for key, value in report.items() if key != "results"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
