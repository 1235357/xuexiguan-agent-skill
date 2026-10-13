#!/usr/bin/env python3
"""Verify every cloud ZIP and execute each shipped read-only CLI from extracted bytes."""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

from build_cloud_skills import acceptance_gate, proofreading_gate
from build_release import digest, verify_archive

ROOT = Path(__file__).resolve().parents[1]

def packaged_bytes(package: Path, relative: str) -> bytes:
    path = (package / relative).resolve()
    if package not in path.parents or path.is_symlink():
        raise ValueError("Unsafe packaged source path")
    return path.read_bytes() if path.is_file() else gzip.decompress(Path(str(path) + ".gz").read_bytes())


def run(package: Path, script: str, *args: str):
    result = subprocess.run([sys.executable, str(package / "scripts" / script), *args],
                            capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError(f"Actual cloud CLI failed: {script}: {result.stderr[-1500:]}")
    return json.loads(result.stdout)


def run_text(package: Path, script: str, *args: str) -> str:
    result = subprocess.run([sys.executable, str(package / "scripts" / script), *args], capture_output=True)
    if result.returncode:
        raise ValueError("Actual plain-text cloud CLI failed: " + result.stderr.decode("utf-8")[-1500:])
    return result.stdout.decode("utf-8")


def check_packet_original(packet: dict, original: str) -> None:
    """Accept the shipped block-only JSON contract and reject omitted source text."""
    blocks = packet.get("source_blocks", [])
    if not blocks or "".join(block["complete_original_text"] for block in blocks) != original:
        raise ValueError("Cloud full original packet differs from source")
    if "complete_original_text" in packet and packet["complete_original_text"] != original:
        raise ValueError("Cloud repeated original packet differs from source")


def evidence_sources(package: Path, evidence: dict) -> dict:
    """Check exact packaged raw responses, including retained unsuccessful attempts."""
    attempts = 0
    accepted_questions = set()
    for case in evidence.get("held_out_validation", []):
        if not case.get("answer_skill_path"):
            raise ValueError("Held-out raw answer source is not independently packaged")
        raw_answer = packaged_bytes(package, case["answer_skill_path"])
        if hashlib.sha256(raw_answer).hexdigest() != case.get("answer_file_sha256"):
            raise ValueError("Packaged held-out answer provenance differs")
        attempts += 1
        if case.get("review_result") == "supported" and case.get("unseen_before_answer") is True:
            response = case.get("answer_response", {})
            identity = (response.get("source_question_id") or case.get("source_question_id") or
                        response.get("id") or case.get("id"))
            if identity:
                accepted_questions.add(identity)
    return {"recorded_attempts": attempts, "distinct_accepted_questions": len(accepted_questions)}


def check(root: Path, assets: Path) -> dict:
    skill = root / "skills/read-xuexiguan"
    acceptance = acceptance_gate(skill)
    acceptance["visual_proofreading"] = proofreading_gate(skill)
    active = json.loads((skill / "references/proofread/active.json").read_bytes())
    catalog = json.loads((skill / active["catalog"]).read_bytes())
    study_index = json.loads((skill / active["study_index"]).read_bytes())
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
        if archive_check["source_commit"] != collection["source_commit"]:
            raise ValueError("Cloud archive and collection source checkpoints differ")
        with tempfile.TemporaryDirectory(prefix="cloud skill verification ") as temporary:
            with zipfile.ZipFile(archive) as z:
                z.extractall(temporary)
            package = Path(temporary) / archive_check["root"]
            integrity = run(package, "platform_package.py", "--verify")
            index = run(package, "book.py", "index")
            if index["counts"] != {"pages": 350, "units": 37, "segments": 1055,
                                    "concepts": 247, "figures": 83, "drawings": 4, "notes": 56}:
                raise ValueError("Packaged canonical catalogue counts changed")
            study_status = run(package, "study.py", "status")
            if study_status.get("completed_units") != 37 or study_status.get("paragraphs_explained") != 1055:
                raise ValueError("Packaged study index omits actual completed units")
            plan_status = run(package, "understanding.py", "verify")
            if plan_status.get("status") != "PASS":
                raise ValueError("Packaged full reading path differs from source")
            route = run(package, "understanding.py", "path")
            if [r["unit_id"] for r in route] != [u["id"] for u in catalog["units"]]:
                raise ValueError("Packaged unit dependency order differs")
            # Every package carries the entire book. Execute every unit's complete
            # original/study/annotation/evidence interfaces from each extracted ZIP.
            evidence_checks = []
            for source_unit in catalog["units"]:
                uid = source_unit["id"]
                original = (skill / source_unit["text_path"]).read_bytes().decode("utf-8")
                study = run(package, "study.py", "chapter", uid, "--json")
                if "".join(segment["original_text"] for segment in study["segments"]) != original:
                    raise ValueError("Cloud study omits or changes original paragraphs: " + uid)
                if study.get("current_proofreading", {}).get("complete") is not True:
                    raise ValueError("Cloud study did not activate the current proofreading layer")
                source_study = next(s for s in study_index["units"] if s["unit_id"] == uid)
                if run_text(package, "study.py", "chapter", uid) != (skill / source_study["path"]).read_bytes().decode("utf-8") + "\n":
                    raise ValueError("Actual plain-text study omits or changes current source: " + uid)
                old_annotation = (skill / source_unit["annotation_path"]).read_bytes().decode("utf-8")
                annotations = run(package, "book.py", "annotation", uid, "--json")
                if annotations.get("text") != old_annotation:
                    raise ValueError("Cloud package old annotation differs: " + uid)
                packet = run(package, "understanding.py", "packet", uid, "--json", "--with-prior-definitions", "--include-annotations")
                check_packet_original(packet, original)
                if packet.get("source_layer") != "visually_proofread_transcription":
                    raise ValueError("Cloud packet is reading a historical source by default")
                for earlier in packet["earlier_definition_source_blocks"]:
                    s = earlier["source"]
                    full = (skill / s["unit_text_path"]).read_bytes().decode("utf-8")
                    if earlier["complete_original_text"] != full[s["start_char"]:s["end_char"]]:
                        raise ValueError("Cloud prior definition differs from the current source")
                if packet.get("previous_editor_annotation", {}).get("text") != old_annotation or "earlier_definition_source_blocks" not in packet:
                    raise ValueError("Cloud prior-definition or old annotation packet is incomplete: " + uid)
                evidence_path = package / f"references/study-evidence/{uid}.json"
                evidence = json.loads(packaged_bytes(package, f"references/study-evidence/{uid}.json"))
                structure = run(package, "understanding.py", "check-evidence", str(evidence_path), "--prior-transcription")
                if not structure.get("structure_valid") or structure.get("semantic_truth_certified") is not False:
                    raise ValueError("Cloud evidence structure or boundary changed: " + uid)
                if structure.get("segments_pending") or structure.get("reconstruction_fields_pending") or structure.get("figures_pending") or not structure.get("independent_review_declared"):
                    raise ValueError("Cloud source review is incomplete: " + uid)
                responses = evidence_sources(package, evidence)
                if responses["distinct_accepted_questions"] < 2:
                    raise ValueError("Cloud omitted distinct accepted applications: " + uid)
                evidence_checks.append({"unit_id": uid, "actual_structure_check_passed": True,
                    "held_out_validation_declared": structure["held_out_validation_declared"],
                    "structured_evidence_complete": structure["structured_evidence_complete"], **responses})
                if uid == unit["id"]:
                    current_packet = packet
            first_segment = next(s for s in catalog["segments"] if s["unit_id"] == unit["id"])
            segment = run(package, "book.py", "segment", first_segment["id"], "--json")
            source_text = (skill / first_segment["unit_text_path"]).read_bytes().decode("utf-8")
            if segment.get("text") != source_text[first_segment["start_char"]:first_segment["end_char"]]:
                raise ValueError("Packaged individual source segment differs")
            explained_segment = run(package, "study.py", "segment", first_segment["id"], "--json")
            if explained_segment.get("original_text") != segment["text"]:
                raise ValueError("Packaged individual study segment differs")
            chapter = run(package, "book.py", "chapter", unit["id"], "--include-annotations", "--json")
            if [p["pdf_page"] for p in chapter["pages"]] != list(range(unit["pdf_start"], unit["pdf_end"] + 1)):
                raise ValueError("Packaged chapter pages omitted")
            for page in chapter["pages"]:
                if page["text"] != (skill / catalog["pages"][page["pdf_page"] - 1]["text_path"]).read_bytes().decode("utf-8"):
                    raise ValueError("Packaged full page text differs")
            page = run(package, "book.py", "page", str(unit["pdf_start"]), "--json")
            if not Path(page["scan_absolute_path"]).is_file():
                raise ValueError("Packaged page CLI does not locate a current-unit scan")
            term = catalog["concepts"][0]["term"]
            if not run(package, "book.py", "concept", term, "--json")["matches"]:
                raise ValueError("Packaged concept reader failed")
            if not run(package, "book.py", "search", term, "--scope", "all", "--limit", "1", "--json")["matches"]:
                raise ValueError("Packaged full-text search failed")
            first_note = catalog["notes"][0]
            note = run(package, "book.py", "note", first_note["book_path"], "--json")
            if note.get("text") != (skill / first_note["path"]).read_bytes().decode("utf-8"):
                raise ValueError("Packaged original note CLI changes source text")
            if run(package, "book.py", "resolve", first_note["book_path"], "--json").get("path") != first_note["path"]:
                raise ValueError("Packaged original note resolver failed")
            for note in catalog["notes"]:
                if (package / note["path"]).read_bytes() != (skill / note["path"]).read_bytes():
                    raise ValueError("Original cloud Markdown note changed")
            for drawing in catalog["drawings"]:
                scene = run(package, "book.py", "drawing", drawing["id"], "--json")
                source_scene = json.loads((skill / drawing["scene_path"]).read_bytes())
                if scene.get("scene") != source_scene:
                    raise ValueError("Cloud Excalidraw scene loses original properties")
            for page in current_packet["scan_pages"]:
                if not Path(page["absolute_path"]).is_file():
                    raise ValueError("Current-unit original scan is unavailable")
            for figure in current_packet["original_figures"]:
                if not Path(figure["absolute_path"]).is_file():
                    raise ValueError("Current-unit original figure is unavailable")
            if current_packet["original_figures"]:
                located = run(package, "book.py", "figure", current_packet["original_figures"][0]["id"], "--json")
                if not all(Path(f["absolute_path"]).is_file() for f in located["figures"]):
                    raise ValueError("Packaged figure CLI does not locate current-unit original images")
            site = run(package, "author_site.py", "verify")
            if site.get("status") != "PASS" or site.get("atlas_chapters") != 34 or site.get("atlas_concepts") != 296 or len(site.get("guide_versions", [])) != 2:
                raise ValueError("Packaged author-site sources failed verification")
            site_index = run(package, "author_site.py", "index")
            if set(site_index["versions"]) != {"current", "user-uploaded"}:
                raise ValueError("Packaged author-site version index changed")
            for version in ("current", "user-uploaded"):
                source_site = json.loads((skill / f"references/author-site/c1e-{version}.json").read_bytes())
                for command, key in (("guide", "guides"), ("preread", "preread"), ("passage", "passages")):
                    options = ("--include-original",) if command == "guide" else ()
                    read = run(package, "author_site.py", command, "--version", version, "--json", *options)
                    if read["blocks"] != source_site[key]:
                        raise ValueError("Packaged complete author-site reader differs: " + command)
            atlas = run(package, "author_site.py", "atlas")
            if atlas != json.loads((skill / "references/author-site/atlas.json").read_bytes()):
                raise ValueError("Packaged entire author atlas differs")
            if (package / "references/canonical-skill.md").read_bytes() != source_skill:
                raise ValueError("Canonical SKILL copy changed")
            if (package / "scripts/canonical-common.py").read_bytes() != source_common:
                raise ValueError("Canonical common.py copy changed")
            results.append({"unit_id": unit["id"], "asset": row["file"],
                "all_archive_and_decoded_source_bytes_match": True,
                "actual_platform_verify_passed": integrity["passed"],
                "actual_book_index_passed": True,
                "actual_complete_original_study_units_passed": 37,
                "actual_current_plain_text_study_units_passed": 37,
                "actual_old_annotation_units_passed": 37,
                "actual_prior_definitions_packet_units_passed": 37,
                "actual_evidence_units_checked": 37, "evidence_checks": evidence_checks,
                "actual_book_reading_subcommands_passed": ["index", "chapter", "page", "annotation", "segment", "concept", "search", "note", "resolve", "drawing"] + (["figure"] if current_packet["original_figures"] else []),
                "actual_complete_scene_read_passed": 4,
                "actual_author_site_verify_passed": True,
                "actual_author_site_complete_readers_passed": ["index", "guide (both versions)", "preread (both versions)", "passage (both versions)", "atlas"],
                "uncompressed_bytes": integrity["uncompressed_bytes"]})
            print(json.dumps({"unit_id": unit["id"], "actual_shipped_cli_execution": "passed"}), flush=True)
    return {"schema": "cloud-release-executed/1", "passed": True,
            "source_commit": collection["source_commit"],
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
        temporary = args.report.with_name(args.report.name + ".partial")
        temporary.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(args.report)
    print(json.dumps({key: value for key, value in report.items() if key != "results"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
