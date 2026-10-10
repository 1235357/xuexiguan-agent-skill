"""Verify lossless preservation, full coverage, references, and size limits.

Usage: python scripts/verify.py [--source-archive INPUT.zip] [--report OUT.json]
Checks all bundled original bytes; it does not certify OCR or scientific truth.
"""
import argparse
import collections
import hashlib
import json
from pathlib import Path
import re
import sys
import zipfile
from book import resolve_target
from common import ROOT, catalog, checked_path, digest, load_json, read_utf8
from lz_decode import decompress_base64
from links import current_links
from author_site import verify_sources
from understanding import verify_plan


def verify_record(record):
    sha, count = hashlib.sha256(), 0
    for part in record["parts"]:
        path = checked_path(part["path"])
        if path.stat().st_size != part["bytes"] or digest(path) != part["sha256"]:
            raise ValueError(f"Part missing or changed: {part['path']}")
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                sha.update(block); count += len(block)
    if count != record["bytes"] or sha.hexdigest() != record["sha256"]:
        raise ValueError("Parts do not reconstruct original bytes")


def run(source_archive=None):
    data = catalog()
    author_site_report = verify_sources()
    understanding_report = verify_plan()
    manifest = load_json(ROOT / "assets/preservation-manifest.json")
    records = [x for x in manifest["entries"] if not x["directory"]]
    for row in records + [manifest["archive"]] + manifest["supplements"]:
        verify_record(row)
    archive_entry_comparisons = 0
    if source_archive:
        if digest(source_archive) != manifest["archive"]["sha256"]:
            raise ValueError("Input archive differs from preserved source archive")
        with zipfile.ZipFile(source_archive) as archive:
            if archive.namelist() != [r["archive_path"] for r in manifest["entries"]]:
                raise ValueError("Original archive entries were omitted or reordered")
            for record in records:
                sha = hashlib.sha256()
                with archive.open(record["archive_path"]) as stream:
                    for block in iter(lambda: stream.read(1024 * 1024), b""):
                        sha.update(block)
                if sha.hexdigest() != record["sha256"]:
                    raise ValueError("Original file bytes changed")
                archive_entry_comparisons += 1
    raw = load_json(checked_path(data["book_root"] + "/Assets/Audit/page-transcriptions.json"))
    if [p["pdf_page"] for p in data["pages"]] != list(range(1, 351)):
        raise ValueError("Missing or duplicate page")
    for page in data["pages"]:
        original = raw[f"page-{page['pdf_page']:04d}.md"]
        blob = checked_path(page["text_path"]).read_bytes()
        if blob != original["utf8"].encode("utf-8") or hashlib.sha256(blob).hexdigest() != original["sha256"]:
            raise ValueError("Page transcription was changed")
        if digest(checked_path(page["scan_path"])) != page["scan_sha256"]:
            raise ValueError("Source page image was changed")
    coverage = []
    guide = read_utf8(data["book_root"] + "/附录/全书解说与批注.md")
    headings = list(re.finditer(r"(?m)^## ([^\r\n]+)\r?$", guide))
    sections = {h[1]: guide[h.start():headings[i+1].start() if i+1<len(headings) else len(guide)] for i,h in enumerate(headings)}
    for unit in data["units"]:
        pages = list(range(unit["pdf_start"], unit["pdf_end"]+1)); coverage.extend(pages)
        expected = "\n\n".join(raw[f"page-{page:04d}.md"]["utf8"] for page in pages)
        if read_utf8(unit["text_path"]) != expected:
            raise ValueError("Chapter body is not complete source-page concatenation")
        if read_utf8(unit["annotation_path"]) != sections[unit["annotation_heading"]]:
            raise ValueError("Annotation section changed or omitted")
        if not checked_path(unit["source_note"]).exists():
            raise ValueError("Delivered continuous source note missing")
    if sorted(coverage) != list(range(1,351)):
        raise ValueError("Chapter coverage gap or duplicate")
    for figure in data["figures"]:
        if digest(checked_path(figure["path"])) != figure["sha256"]:
            raise ValueError("Original figure bytes changed")
    ids = [s["id"] for s in data["segments"]]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate segment id")
    page_discrepancies = []
    heading_aliases = []
    for unit in data["units"]:
        segments = [s for s in data["segments"] if s["unit_id"] == unit["id"]]
        body = read_utf8(unit["text_path"])
        if segments[0]["start_char"] != 0 or segments[-1]["end_char"] != len(body):
            raise ValueError("Segment spans omit chapter boundaries")
        for i, segment in enumerate(segments):
            if segment["end_char"] <= segment["start_char"]:
                raise ValueError("Empty or reversed segment")
            if i and segments[i-1]["end_char"] != segment["start_char"]:
                raise ValueError("Segment spans are discontinuous")
            if segment["pdf_page"] != segment["prior_manifest_page"]:
                page_discrepancies.append({"id": segment["id"], "source_page": segment["pdf_page"], "prior_page": segment["prior_manifest_page"]})
            if segment["heading_alignment"] != "exact":
                heading_aliases.append({"id": segment["id"], "source_title": segment["title"], "prior_title": segment["prior_manifest_title"]})
    for concept in data["concepts"]:
        if concept["segmentId"] not in ids:
            raise ValueError("Concept locator points to unknown segment")
    for drawing in data["drawings"]:
        source = read_utf8(drawing["source_path"])
        compressed = re.search(r"```compressed-json\s*\n([\s\S]*?)\n```", source)[1]
        if read_utf8(drawing["scene_path"]) != decompress_base64(compressed):
            raise ValueError("Decoded drawing is not the complete original scene")
        scene = load_json(checked_path(drawing["scene_path"]))
        if len(scene["elements"]) != drawing["elements"]:
            raise ValueError("Drawing elements omitted")
    prior_links = load_json(ROOT / "references/links.json")["references"]
    historical_links_absent = []
    for ref in prior_links:
        if ref.get("raw") and ref.get("source_kind") == "markdown":
            source = next((n for n in data["notes"] if n["book_path"]==ref["source"]),None)
            if source and ref["raw"] not in read_utf8(source["path"]):
                historical_links_absent.append({"source":ref["source"],"target":ref["target"]})
    references = current_links(data)
    link_counts = collections.Counter()
    problems = []
    for ref in references:
        if ref["category"] == "external":
            link_counts["external_not_fetched"] += 1
            continue
        try:
            resolved = resolve_target(data, ref["target"], ref.get("source"))
            fragment = resolved.get("fragment", "")
            if fragment.startswith("^") and resolved.get("path", "").endswith(".md"):
                text = read_utf8(resolved["path"])
                block = fragment[1:]
                if not re.search(r"\^" + re.escape(block) + r"(?:\s|$)", text):
                    raise ValueError("Missing block anchor")
            link_counts["resolved_local"] += 1
        except (ValueError, OSError, KeyError) as exc:
            problems.append({"source": ref.get("source"), "target": ref["target"], "error": str(exc)})
    if problems:
        raise ValueError("Unresolved local references: " + json.dumps(problems[:12], ensure_ascii=False))
    all_files = [p for p in ROOT.rglob("*") if p.is_file() and "__pycache__" not in p.parts]
    largest = max(all_files, key=lambda p:p.stat().st_size)
    if largest.stat().st_size >= 100 * 1024 * 1024:
        raise ValueError("GitHub individual file size exceeded")
    prior_inventory = load_json(checked_path(data["book_root"] + "/Assets/Audit/final-inventory.json"))
    prior_snapshot_differences = []
    for row in prior_inventory["files"]:
        path = checked_path(data["book_root"] + "/" + row["path"])
        logical_pdf = next((x for x in records if x["archive_path"].endswith("/" + row["path"])), None)
        current_hash = digest(path) if path.is_file() else logical_pdf["sha256"] if logical_pdf else None
        if current_hash != row["sha256"]:
            prior_snapshot_differences.append(row["path"])
    return {"status": "PASS", "schema": "xuexiguan-verification/1",
            "author_site_sources": author_site_report,
            "full_understanding_organization": understanding_report,
            "original_files_checked": len(records), "source_archive_entries_compared": archive_entry_comparisons,
            "all_original_entries_preserved": True, "archive_sha256": manifest["archive"]["sha256"],
            "page_texts_byte_identical": len(data["pages"]), "page_images_preserved": len(data["pages"]),
            "figures_byte_identical": len(data["figures"]), "reading_units": len(data["units"]),
            "chapters": sum(bool(re.fullmatch(r"\d{2}", u["id"])) for u in data["units"]),
            "annotations_byte_identical": len(data["units"]), "segments_complete_and_contiguous": len(ids),
            "concept_locators": len(data["concepts"]), "drawing_scenes_exactly_decoded": len(data["drawings"]),
            "drawing_elements_preserved": sum(d["elements"] for d in data["drawings"]),
            "link_counts": dict(link_counts), "largest_file_bytes": largest.stat().st_size,
            "current_reference_occurrences": len(references),
            "historical_reference_occurrences_absent_from_current_source": len(historical_links_absent),
            "historical_missing_target_no_longer_present": [r for r in historical_links_absent if "第一章带读" in r["target"]],
            "skill_file_count": len(all_files), "skill_bytes": sum(p.stat().st_size for p in all_files),
            "prior_manifest_page_discrepancies": page_discrepancies,
            "documented_prior_heading_aliases": heading_aliases,
            "prior_inventory_snapshot_differences": prior_snapshot_differences,
            "verification_boundary": "Byte preservation, coverage, source spans, local destinations and full scene decoding. No new exhaustive visual proofreading, online-site availability test, scientific validation, or learner-mastery claim."}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-archive", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    try:
        report = run(args.source_archive)
        if args.report:
            args.report.parent.mkdir(parents=True, exist_ok=True)
            args.report.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError) as exc:
        parser.exit(1, f"Verification failed: {exc}\n")
