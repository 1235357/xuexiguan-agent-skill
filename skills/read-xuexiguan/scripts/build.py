"""Incrementally import an unchanged Obsidian delivery into an agent skill.

Usage: python scripts/build.py --archive INPUT.zip --supplement INPUT.html
No OCR, summaries, or author-text corrections are performed by this script.
"""
import argparse
import bisect
import collections
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import zipfile

from common import ROOT, digest
from lz_decode import decompress_base64

PART_BYTES = 32 * 1024 * 1024  # below GitHub's 50-MiB warning and 100-MiB limit


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rel(path):
    return path.relative_to(ROOT).as_posix()


def store_stream(stream, destination, size):
    destination.parent.mkdir(parents=True, exist_ok=True)
    sha = hashlib.sha256()
    stored, total = [], 0
    if size <= PART_BYTES:
        with destination.open("wb") as out:
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                sha.update(block); total += len(block); out.write(block)
        stored.append({"path": rel(destination), "bytes": total, "sha256": digest(destination)})
    else:
        destination.mkdir(exist_ok=True)
        index = 0
        while True:
            block = stream.read(PART_BYTES)
            if not block:
                break
            index += 1
            part = destination / f"part-{index:04d}.bin"
            part.write_bytes(block)
            sha.update(block); total += len(block)
            stored.append({"path": rel(part), "bytes": len(block), "sha256": digest(part)})
    if total != size:
        raise ValueError(f"Size changed during import: {destination}")
    return {"bytes": total, "sha256": sha.hexdigest(), "parts": stored}


def normal_heading(kind, title):
    title = re.sub(r"<[^>]+>", "", title).strip()
    title = re.sub(r"\s+", " ", title)
    if kind == "c" and title.startswith("说明 "):
        title = title[3:]
    return kind, title


def heading_spans(text):
    result = []
    for match in re.finditer(r"(?m)^(?:(#+) ([^\r\n]+)|#([cdet]) ([^\r\n]+))\r?$", text):
        if match[1]:
            kind, title = "h", match[2]
        else:
            kind, title = match[3], match[4]
        result.append({"start": match.start(), "key": normal_heading(kind, title)})
    return result


def run(archive, supplement):
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        for info in entries:
            path = PurePosixPath(info.filename)
            if path.is_absolute() or ".." in path.parts or (info.external_attr >> 16) & 0o170000 == 0o120000:
                raise ValueError("Unsafe archive entry")
        original = []
        for info in entries:
            if info.is_dir():
                original.append({"archive_path": info.filename, "directory": True})
                continue
            target = ROOT / "assets/original-vault" / info.filename
            if info.file_size > PART_BYTES:
                target = ROOT / "assets/binary-parts" / f"file-{len(original):04d}"
            with z.open(info) as stream:
                item = store_stream(stream, target, info.file_size)
            item.update({"archive_path": info.filename, "directory": False,
                         "zip_crc32": f"{info.CRC:08x}"})
            original.append(item)
    with archive.open("rb") as stream:
        archive_record = store_stream(stream, ROOT / "assets/source-archive", archive.stat().st_size)
    archive_record["name"] = archive.name
    supplements = []
    if supplement:
        target = ROOT / "assets/supplements" / supplement.name
        with supplement.open("rb") as stream:
            item = store_stream(stream, target, supplement.stat().st_size)
        item["name"] = supplement.name
        supplements.append(item)
    manifest = {"schema": "xuexiguan-preservation/1", "chunk_bytes": PART_BYTES,
                "archive": archive_record, "entries": original, "supplements": supplements}
    dump(ROOT / "assets/preservation-manifest.json", manifest)
    vault = ROOT / "assets/original-vault/Obsidian prepared"
    book = next(vault.glob("[[]Course]/*/学习观"))
    raw = json.loads((book / "Assets/Audit/page-transcriptions.json").read_bytes())
    reader = json.loads((book / "Assets/Reader/book.json").read_bytes())
    figure_data = json.loads((book / "Assets/Audit/figure-integration.json").read_bytes())
    catalog = {"schema": "xuexiguan-catalog/1", "title": reader["title"],
               "author": reader["author"], "book_root": rel(book), "vault_root": rel(vault),
               "print_page_offset": reader["printPageOffset"],
               "pages": [], "units": [], "segments": [], "concepts": reader["concepts"],
               "figures": [], "drawings": [], "notes": []}
    page_to_unit = {}
    for unit in reader["units"]:
        for page in range(unit["pdfStart"], unit["pdfEnd"] + 1):
            if page in page_to_unit:
                raise ValueError(f"Overlapping reading units on page {page}")
            page_to_unit[page] = unit["id"]
    if sorted(page_to_unit) != list(range(1, len(raw) + 1)):
        raise ValueError("Reading units do not cover every source page")
    for key in sorted(raw):
        page = int(re.search(r"\d+", key)[0])
        text = raw[key]["utf8"]
        blob = text.encode("utf-8")
        if hashlib.sha256(blob).hexdigest() != raw[key]["sha256"]:
            raise ValueError(f"Historical transcription hash mismatch: {key}")
        target = ROOT / "references/pages" / f"p{page:04d}.md"
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(blob)
        scan = book / "Assets/Pages" / f"page-{page:04d}.png"
        catalog["pages"].append({"pdf_page": page, "print_page": page - reader["printPageOffset"] if page > 6 else None,
                                 "unit_id": page_to_unit[page], "text_path": rel(target),
                                 "text_sha256": raw[key]["sha256"], "scan_path": rel(scan),
                                 "scan_sha256": digest(scan), "text_layer": "prior_page_transcription"})
    guide_path = book / "附录/全书解说与批注.md"
    guide = guide_path.read_bytes().decode("utf-8")
    guide_headings = list(re.finditer(r"(?m)^## ([^\r\n]+)\r?$", guide))
    guide_sections = {m[1]: guide[m.start():guide_headings[i+1].start() if i+1 < len(guide_headings) else len(guide)]
                      for i, m in enumerate(guide_headings)}
    for unit in reader["units"]:
        unit_pages = [p for p in catalog["pages"] if p["unit_id"] == unit["id"]]
        pieces, page_offsets, offset = [], [], 0
        for page in unit_pages:
            piece = (ROOT / page["text_path"]).read_bytes().decode("utf-8")
            page_offsets.append(offset); pieces.append(piece); offset += len(piece) + 2
        full = "\n\n".join(pieces)
        target = ROOT / "references/units" / (unit["id"] + ".md")
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(full.encode("utf-8"))
        annotation = guide_sections[unit["guideHeading"]]
        annotation_path = ROOT / "references/annotations" / (unit["id"] + ".md")
        annotation_path.parent.mkdir(parents=True, exist_ok=True); annotation_path.write_bytes(annotation.encode("utf-8"))
        row = {"id": unit["id"], "title": unit["title"], "pdf_start": unit["pdfStart"], "pdf_end": unit["pdfEnd"],
               "text_path": rel(target), "source_note": rel(vault / unit["path"]),
               "annotation_path": rel(annotation_path), "annotation_source": rel(guide_path),
               "annotation_heading": unit["guideHeading"], "annotation_sha256": digest(annotation_path)}
        catalog["units"].append(row)
        candidates = heading_spans(full)
        cursor = 0
        aligned = []
        for segment in unit["segments"]:
            wanted = normal_heading(segment["type"], segment["title"])
            # The delivered UI manifest shortened this heading. Preserve the
            # original heading (including X) and expose the alias explicitly.
            prior_wanted = wanted
            if segment["id"] == "02-s0019":
                wanted = ("e", "真正的 X")
            matched = next((i for i in range(cursor, len(candidates)) if candidates[i]["key"] == wanted), None)
            if matched is None:
                raise ValueError(f"Cannot align original heading {segment['id']}: {wanted}")
            span = candidates[matched]
            page_index = bisect.bisect_right(page_offsets, span["start"]) - 1
            aligned.append({"id": segment["id"], "unit_id": unit["id"], "type": segment["type"],
                            "title": span["key"][1], "prior_manifest_title": segment["title"],
                            "heading_alignment": "exact" if prior_wanted == wanted else "documented_ui_title_alias",
                            "pdf_page": unit_pages[page_index]["pdf_page"],
                            "prior_manifest_page": segment["page"], "unit_text_path": rel(target),
                            "start_char": span["start"], "page_start_char": span["start"] - page_offsets[page_index]})
            cursor = matched + 1
        for i, segment in enumerate(aligned):
            segment["end_char"] = aligned[i+1]["start_char"] if i+1 < len(aligned) else len(full)
            segment["pdf_end"] = unit_pages[bisect.bisect_right(page_offsets, max(segment["start_char"], segment["end_char"]-1)) - 1]["pdf_page"]
        catalog["segments"].extend(aligned)
    for item in figure_data["figures"]:
        path = book / "Assets/Figures" / item["filename"]
        if digest(path) != item["sha256"]:
            raise ValueError("Original figure hash mismatch")
        catalog["figures"].append({"id": item["filename"].removesuffix(".png"), "pdf_page": item["page"],
                                   "labels": item.get("figures") or ([item["figure"]] if item.get("figure") else []),
                                   "path": rel(path), "sha256": item["sha256"],
                                   "unit_id": page_to_unit[item["page"]], "size_px": item["size_px"],
                                   "content_layer": "original_figure_crop", "prior_visual_pass": item["visual_pass"]})
    for i, path in enumerate(sorted(book.rglob("*.excalidraw.md")), 1):
        text = path.read_bytes().decode("utf-8")
        match = re.search(r"```compressed-json\s*\n([\s\S]*?)\n```", text)
        if not match:
            raise ValueError(f"Missing compressed drawing: {path}")
        decoded = decompress_base64(match[1])
        scene = json.loads(decoded)
        target = ROOT / "references/drawings" / f"drawing-{i:02d}.json"
        target.parent.mkdir(parents=True, exist_ok=True); target.write_bytes(decoded.encode("utf-8"))
        catalog["drawings"].append({"id": f"drawing-{i:02d}", "title": path.stem.removesuffix(".excalidraw"),
                                    "source_path": rel(path), "scene_path": rel(target),
                                    "scene_sha256": digest(target), "elements": len(scene["elements"]),
                                    "content_layer": "prior_navigation_or_editor_diagram"})
    for path in sorted(book.rglob("*.md")):
        if path.name.endswith(".excalidraw.md"):
            layer = "prior_navigation_or_editor_diagram"
        elif "正文" in path.relative_to(book).parts:
            layer = "mixed_original_and_labeled_editor_transclusion"
        else:
            layer = "prior_editor_or_navigation"
        catalog["notes"].append({"book_path": path.relative_to(book).as_posix(), "path": rel(path),
                                  "sha256": digest(path), "content_layer": layer})
    links = json.loads((book / "Assets/Audit/final-links-20261009.json").read_bytes())
    dump(ROOT / "references/links.json", {"schema": "xuexiguan-links/1", "provenance": "preserved prior final-link audit; destinations rechecked by verify.py",
                                          "references": links["references"]})
    dump(ROOT / "references/catalog.json", catalog)
    from links import current_links
    dump(ROOT / "references/current-links.json", {
        "schema": "xuexiguan-current-links/1",
        "source": "new extraction from all current notes, active native scene links, and page texts",
        "references": current_links(catalog)})
    unit_rows = ["# 全书目录与直接阅读入口", "", "PDF 序号为 1–350；正文印刷页＝PDF 序号－6。以下路径均相对 skill 根目录。", "",
                 "| 单元 | 原书页范围 | 完整逐页正文 | 编者批注（独立） |", "| --- | --- | --- | --- |"]
    for unit in catalog["units"]:
        unit_rows.append(f"| {unit['title']} | {unit['pdf_start']}–{unit['pdf_end']} | `{unit['text_path']}` | `{unit['annotation_path']}` |")
    (ROOT / "references/book-index.md").write_text("\n".join(unit_rows) + "\n", encoding="utf-8")
    concept_lines = ["# 概念索引（来自前阶段 reader manifest）", "", "本索引仅负责定位。定义是否忠实，以相应原文与扫描页为准。", "", "| 术语 | 原索引定义 | 章节 | 段落 | PDF页 |", "| --- | --- | --- | --- | --- |"]
    for c in catalog["concepts"]:
        definition = str(c.get("definition", "")).replace("|", "\\|").replace("\n", " ")
        concept_lines.append(f"| {c['term']} | {definition} | {c['unitId']} | {c['segmentId']} | {c['page']} |")
    (ROOT / "references/concept-index.md").write_text("\n".join(concept_lines) + "\n", encoding="utf-8")
    fig_lines = ["# 原图索引", "", "图像是原书证据；本索引不把编者关系图当成作者原图。一个 PNG 可以包含数个原书图号。", "",
                 "| 图号 | PDF页 | 图像路径 |", "| --- | --- | --- |"]
    for f in catalog["figures"]:
        fig_lines.append(f"| {', '.join(f['labels']) or f['id']} | {f['pdf_page']} | `{f['path']}` |")
    (ROOT / "references/figure-index.md").write_text("\n".join(fig_lines) + "\n", encoding="utf-8")
    summary = {"original_files": sum(not x["directory"] for x in original), "original_bytes": sum(x.get("bytes", 0) for x in original),
               "archive_sha256": archive_record["sha256"], "pages": len(catalog["pages"]), "units": len(catalog["units"]),
               "chapters": sum(bool(re.fullmatch(r"\d{2}", u["id"])) for u in catalog["units"]),
               "figures": len(catalog["figures"]), "segments": len(catalog["segments"]),
               "concepts": len(catalog["concepts"]), "drawings": len(catalog["drawings"]),
               "drawing_elements": sum(x["elements"] for x in catalog["drawings"]),
               "annotation_units": len(guide_sections), "supplements": len(supplements)}
    dump(ROOT / "references/import-report.json", summary)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--supplement", type=Path)
    args = parser.parse_args()
    run(args.archive, args.supplement)
