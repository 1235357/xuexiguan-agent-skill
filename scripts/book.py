"""Read the complete book and locate evidence. Python 3.9+, no dependencies.

Every read returns complete requested text; only search snippets are bounded.
Use --json after a subcommand to receive explicit source layers and paths.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlsplit
from common import ROOT, absolute, catalog, reading_catalog, checked_path, load_json, read_utf8


EDITION_BOOK_JSON_REL = "assets/edition-1.0.0/vault/Assets/Reader/book.json"
EDITION_DRAWIO_REL = "assets/edition-1.0.0/vault/Assets/Drawio"
EDITION_REDRAW_REL = "assets/edition-1.0.0/vault/Assets/Redraw"
EDITION_COMPARE_NOTE_REL = "assets/edition-1.0.0/vault/附录/原图与重绘对照.md"
EDITION_MISCONCEPTION_DEMO_REL = "assets/edition-1.0.0/vault/练习/从一次错答开始.md"
FOUR_CORE_REDRAWS = ("27-1", "34-1", "34-3", "34-6")
PRACTICE_FIELDS = ("ask", "check", "retry", "compare")


def edition_book():
    return load_json(checked_path(EDITION_BOOK_JSON_REL))


def normalize_chapter_id(value):
    raw = str(value).strip()
    if raw.isdigit():
        num = int(raw)
        if 1 <= num <= 34:
            return f"{num:02d}"
    return raw


def valid_practice(practice):
    return isinstance(practice, dict) and all(
        isinstance(practice.get(k), str) and bool(practice[k].strip()) for k in PRACTICE_FIELDS
    )


def extract_markdown_section(text, heading_prefix, level=2):
    hashes = "#" * level
    headings = list(re.finditer(r"(?m)^(#+) ([^\r\n]+)\r?$", text))
    for idx, match in enumerate(headings):
        if match.group(1) == hashes and match.group(2).strip().startswith(heading_prefix):
            end = next(
                (m.start() for m in headings[idx + 1:] if len(m.group(1)) <= level),
                len(text),
            )
            return text[match.start():end].strip()
    return ""


def drawio_pair(stem):
    drawio_rel = f"{EDITION_DRAWIO_REL}/{stem}.drawio"
    svg_rel = f"{EDITION_DRAWIO_REL}/{stem}.svg"
    if not checked_path(drawio_rel).is_file() or not checked_path(svg_rel).is_file():
        raise ValueError(f"Missing drawio/svg pair for target: {stem}")
    return {
        "id": stem,
        "drawio_path": drawio_rel,
        "drawio_absolute_path": absolute(drawio_rel),
        "svg_path": svg_rel,
        "svg_absolute_path": absolute(svg_rel),
    }


def redraw_entries():
    redraw_dir = checked_path(EDITION_REDRAW_REL)
    items = []
    if redraw_dir.is_dir():
        for path in sorted(redraw_dir.iterdir()):
            if path.is_file():
                rel = path.relative_to(ROOT).as_posix()
                items.append({"name": path.name, "path": rel, "absolute_path": str(path)})
    return items


def drawio_collection(filename):
    rel = f"{EDITION_DRAWIO_REL}/{filename}"
    if not checked_path(rel).is_file():
        raise ValueError(f"Missing drawio collection: {filename}")
    return {"name": filename, "path": rel, "absolute_path": absolute(rel)}


def unit_lookup(data, value):
    if value.isdigit():
        value = f"{int(value):02d}"
    matches = [u for u in data["units"] if u["id"] == value or u["title"] == value]
    if len(matches) != 1:
        raise ValueError("Choose one unit id from: " + ", ".join(u["id"] for u in data["units"]))
    return matches[0]


def page_record(data, page):
    matches = [p for p in data["pages"] if p["pdf_page"] == page]
    if not matches:
        raise ValueError("PDF page must be in 1–350")
    item = dict(matches[0])
    item.update({"citation": f"《学习观》PDF {page}" + (f" / 书页 {item['print_page']}" if item["print_page"] else "（前置页）"),
                 "scan_absolute_path": absolute(item["scan_path"]),
                 "text": read_utf8(item["text_path"]),
                 "figures": [dict(f, absolute_path=absolute(f["path"])) for f in data["figures"] if f["pdf_page"] == page]})
    return item


def resolve_target(data, target, source=None):
    raw = target.strip()
    if raw.startswith("![["):
        raw = raw[3:-2]
    elif raw.startswith("[["):
        raw = raw[2:-2]
    raw = raw.replace("\\|", "|").split("|", 1)[0]
    if raw.startswith("[") and "](" in raw and raw.endswith(")"):
        raw = raw.split("](", 1)[1][:-1]
    if raw.startswith("obsidian://"):
        query = {k: v[-1] for k, v in parse_qs(urlsplit(raw).query).items()}
        if query.get("segment"):
            rows = [s for s in data["segments"] if s["id"] == query["segment"]]
            if len(rows) != 1:
                raise ValueError("Protocol link references unknown segment")
            return {"kind": "segment", "segment_id": rows[0]["id"], "pdf_page": rows[0]["pdf_page"], "text_path": rows[0]["unit_text_path"]}
        if query.get("unit"):
            unit = unit_lookup(data, query["unit"])
            return {"kind": "unit", "unit_id": unit["id"], "text_path": unit["text_path"]}
        if query.get("file") or query.get("path"):
            raw = query.get("file") or query["path"]
        else:
            return {"kind": "book", "text_path": "references/book-index.md", "query": query}
    elif raw.startswith(("https://", "http://")):
        return {"kind": "external", "url": raw, "availability": "not_fetched"}
    raw = unquote(raw)
    fragment = ""
    if "#" in raw:
        raw, fragment = raw.split("#", 1)
    raw = raw.replace("\\", "/")
    if raw.startswith("D:/"):
        marker = "/学习观/"
        if marker in raw:
            raw = raw.split(marker, 1)[1]
    bases = [ROOT / data["book_root"], ROOT / data["vault_root"], ROOT]
    if source:
        bases.insert(0, (ROOT / data["book_root"] / source).parent)
    candidates = []
    for base in bases:
        for extension in ("", ".md"):
            p = (base / (raw + extension)).resolve()
            if ROOT in p.parents and p.is_file():
                candidates.append(p)
    if not candidates:
        for note in data["notes"]:
            if note["book_path"] in (raw, raw + ".md") or note["book_path"].removesuffix(".md") == raw:
                candidates.append(checked_path(note["path"]))
    candidates = list(dict.fromkeys(candidates))
    if len(candidates) != 1:
        raise ValueError(f"Link destination missing or ambiguous: {target}")
    path = candidates[0]
    if fragment.startswith("^pdf-"):
        return {"kind": "page", "pdf_page": int(fragment[5:]), "path": str(path.relative_to(ROOT)), "fragment": fragment}
    return {"kind": "file", "path": path.relative_to(ROOT).as_posix(), "absolute_path": str(path), "fragment": fragment}


def execute(args, data):
    if args.command == "index":
        return {"title": data["title"], "units": data["units"], "counts": {k: len(data[k]) for k in ["pages", "units", "segments", "concepts", "figures", "drawings", "notes"]}}
    if args.command == "page":
        return page_record(data, args.number)
    if args.command == "chapter":
        unit = unit_lookup(data, args.unit)
        result = {"unit": unit, "content_layer": data.get("text_layer", "prior_page_transcription"), "pages": [page_record(data, n) for n in range(unit["pdf_start"], unit["pdf_end"]+1)]}
        if args.include_annotations:
            result["annotation"] = {"content_layer": "prior_editor_annotation", "source": unit["annotation_source"], "text": read_utf8(unit["annotation_path"])}
        return result
    if args.command == "annotation":
        unit = unit_lookup(data, args.unit)
        return {"unit_id": unit["id"], "content_layer": "prior_editor_annotation", "source": unit["annotation_source"], "text": read_utf8(unit["annotation_path"])}
    if args.command == "segment":
        matches = [i for i, s in enumerate(data["segments"]) if s["id"] == args.segment]
        if not matches:
            raise ValueError("Unknown segment id")
        index = matches[0]
        selected = [s for s in data["segments"][max(0, index-args.context):index+args.context+1] if s["unit_id"] == data["segments"][index]["unit_id"]]
        start, end = selected[0]["start_char"], selected[-1]["end_char"]
        source = read_utf8(selected[0]["unit_text_path"])
        return {"requested": args.segment, "content_layer": data.get("text_layer", "prior_page_transcription"), "segments": selected,
                "pdf_start": selected[0]["pdf_page"], "pdf_end": selected[-1]["pdf_end"],
                "text": source[start:end], "scan_paths": [absolute(p["scan_path"]) for p in data["pages"] if selected[0]["pdf_page"] <= p["pdf_page"] <= selected[-1]["pdf_end"]]}
    if args.command == "figure":
        label = args.figure.removeprefix("图")
        rows = [f for f in data["figures"] if f["id"] == label or label in f["labels"]]
        if not rows:
            raise ValueError("Unknown figure id or figure number")
        return {"content_layer": "original_figure_crop", "figures": [dict(f, absolute_path=absolute(f["path"])) for f in rows],
                "pages": [page_record(data, n) for n in sorted({f["pdf_page"] for f in rows})],
                "visual_requirement": "Open the image and whole source page before interpreting its labels, arrows, or layout."}
    if args.command == "drawing":
        rows = [d for d in data["drawings"] if d["id"] == args.drawing or d["title"] == args.drawing]
        if len(rows) != 1:
            raise ValueError("Choose one drawing: " + ", ".join(d["id"] + " " + d["title"] for d in data["drawings"]))
        scene = load_json(checked_path(rows[0]["scene_path"]))
        return {"drawing": rows[0], "scene": scene}
    if args.command == "resolve":
        return resolve_target(data, args.target, args.from_note)
    if args.command == "note":
        resolved = resolve_target(data, args.target)
        if resolved["kind"] != "file" or not resolved["path"].endswith(".md"):
            raise ValueError("Use page, segment, drawing, or figure for that resource")
        text = read_utf8(resolved["path"])
        if resolved.get("fragment"):
            fragment = resolved["fragment"]
            if fragment.startswith("^"):
                lines = text.splitlines(keepends=True)
                matches = [i for i, line in enumerate(lines) if fragment in line]
                if len(matches) != 1:
                    raise ValueError("Block id missing or ambiguous")
                text = "".join(lines[max(0, matches[0]-1):matches[0]+2])
            else:
                headings = list(re.finditer(r"(?m)^(#+) ([^\r\n]+)\r?$", text))
                matches = [i for i, m in enumerate(headings) if m[2].strip() == fragment]
                if len(matches) != 1:
                    raise ValueError("Heading missing or ambiguous")
                index = matches[0]; first = headings[index]
                following = next((m.start() for m in headings[index+1:] if len(m[1]) <= len(first[1])), len(text))
                text = text[first.start():following]
        layer = next((n["content_layer"] for n in data["notes"] if n["path"] == resolved["path"]), "source_resource")
        return {"content_layer": layer, "source": resolved, "text": text}
    if args.command == "concept":
        terms = args.term.split()
        found = [c for c in data["concepts"] if all(t in (c["term"] + c.get("definition", "")) for t in terms)]
        return {"content_layer": "prior_locator_definitions", "query": args.term, "matches": found,
                "instruction": "Read each segment in original context; index definitions do not override source pages."}
    if args.command == "search":
        pattern = re.compile(args.query if args.regex else re.escape(args.query), re.IGNORECASE)
        sources = []
        if args.scope in ("author", "all"):
            sources.extend((p["text_path"], p.get("text_layer", "prior_page_transcription"), p["pdf_page"], p["unit_id"]) for p in data["pages"])
        if args.scope in ("editor", "all"):
            sources.extend((u["annotation_path"], "prior_editor_annotation", None, u["id"]) for u in data["units"])
            sources.extend((n["path"], n["content_layer"], None, None) for n in data["notes"] if n["book_path"].startswith(("知识网络/", "练习/")))
        found = []
        for path, layer, page, unit in sources:
            text = read_utf8(path)
            for match in pattern.finditer(text):
                found.append({"path": path, "content_layer": layer, "pdf_page": page, "unit_id": unit,
                              "line": text.count("\n", 0, match.start()) + 1, "start_char": match.start(),
                              "snippet": text[max(0, match.start()-args.context):match.end()+args.context]})
        selected = found[args.offset:args.offset+args.limit]
        return {"query": args.query, "scope": args.scope, "total_matches": len(found), "returned_matches": len(selected),
                "truncated": args.offset > 0 or args.offset + len(selected) < len(found), "matches": selected,
                "offset": args.offset, "instruction": "Search snippets are navigation only. Read complete cited pages or chapters."}
    if args.command == "practice":
        book = edition_book()
        if getattr(args, "list", False):
            exercises = []
            for u in book["units"]:
                if valid_practice(u.get("practice")):
                    exercises.append({
                        "unit_id": u["id"],
                        "title": u["title"],
                        "pdf_start": u.get("pdfStart"),
                        "pdf_end": u.get("pdfEnd"),
                        "practice": u["practice"],
                    })
            return {
                "edition": book.get("edition", "1.0.0"),
                "content_layer": "edition_1_0_0_practice",
                "source_path": EDITION_BOOK_JSON_REL,
                "count": len(exercises),
                "exercises": exercises,
                "protocol_note": "Reveal step-by-step: lock ask judgment+reason before check+retry; lock retry before compare. No automatic grading badge.",
            }
        if not args.unit:
            raise ValueError("Specify a chapter unit (01-34) or --list")
        target = normalize_chapter_id(args.unit)
        matches = [u for u in book["units"] if u["id"] == target or u["title"] == args.unit]
        if len(matches) != 1:
            raise ValueError("Choose one unit id from 01-34 or use --list")
        unit = matches[0]
        if not valid_practice(unit.get("practice")):
            raise ValueError(f"Unit {unit['id']} has no 1.0.0 practice exercise; choose a chapter from 01-34 or use --list")
        return {
            "edition": book.get("edition", "1.0.0"),
            "content_layer": "edition_1_0_0_practice",
            "source_path": EDITION_BOOK_JSON_REL,
            "unit_id": unit["id"],
            "title": unit["title"],
            "pdf_start": unit.get("pdfStart"),
            "pdf_end": unit.get("pdfEnd"),
            "practice": unit["practice"],
            "protocol_note": "Reveal step-by-step: lock ask judgment+reason before check+retry; lock retry before compare. No automatic grading badge.",
        }
    if args.command == "drawio":
        target = str(args.target).strip()
        compare_text = read_utf8(EDITION_COMPARE_NOTE_REL)
        compare_meta = {
            "edition": "1.0.0",
            "content_layer": "edition_1_0_0_drawio",
            "compare_note_path": EDITION_COMPARE_NOTE_REL,
            "compare_note_absolute_path": absolute(EDITION_COMPARE_NOTE_REL),
        }
        if target == "compare":
            return {
                **compare_meta,
                "target": "compare",
                "collections": [drawio_collection("全书图解.drawio"), drawio_collection("原书四图对读.drawio")],
                "compare_note_text": compare_text,
            }
        if target == "all":
            chapters = [drawio_pair(f"{i:02d}") for i in range(1, 35)]
            core = [drawio_pair(stem) for stem in FOUR_CORE_REDRAWS]
            collections = [drawio_collection("全书图解.drawio"), drawio_collection("原书四图对读.drawio")]
            drawio_dir = checked_path(EDITION_DRAWIO_REL)
            return {
                **compare_meta,
                "target": "all",
                "drawio_file_count": len([p for p in drawio_dir.iterdir() if p.is_file()]),
                "chapter_diagrams": chapters,
                "core_figure_redraws": core,
                "collections": collections,
                "redraw_files": redraw_entries(),
            }
        if target == "four-core":
            core = [drawio_pair(stem) for stem in FOUR_CORE_REDRAWS]
            sections = {stem: extract_markdown_section(compare_text, f"图 {stem}", level=3) for stem in FOUR_CORE_REDRAWS}
            return {
                **compare_meta,
                "target": "four-core",
                "core_figure_redraws": core,
                "collection": drawio_collection("原书四图对读.drawio"),
                "redraw_files": redraw_entries(),
                "compare_sections": sections,
            }
        if target in FOUR_CORE_REDRAWS:
            return {
                **compare_meta,
                "target": target,
                "diagram": drawio_pair(target),
                "collection": drawio_collection("原书四图对读.drawio"),
                "redraw_files": redraw_entries() if target == "34-1" else [],
                "compare_section_text": extract_markdown_section(compare_text, f"图 {target}", level=3),
            }
        chap = normalize_chapter_id(target)
        if chap.isdigit() and 1 <= int(chap) <= 34:
            core_for_chap = [drawio_pair(stem) for stem in FOUR_CORE_REDRAWS if stem.startswith(f"{chap}-")]
            colls = [drawio_collection("全书图解.drawio")]
            if core_for_chap:
                colls.append(drawio_collection("原书四图对读.drawio"))
            return {
                **compare_meta,
                "target": chap,
                "chapter": chap,
                "diagram": drawio_pair(chap),
                "core_figure_redraws": core_for_chap,
                "collections": colls,
                "redraw_files": redraw_entries() if chap == "34" else [],
                "compare_section_text": extract_markdown_section(compare_text, f"{chap} ", level=2),
            }
        raise ValueError("Choose drawio target: 01-34, 27-1, 34-1, 34-3, 34-6, four-core, all, or compare")
    if args.command == "misconception-demo":
        return {
            "edition": "1.0.0",
            "content_layer": "edition_1_0_0_misconception_demo",
            "path": EDITION_MISCONCEPTION_DEMO_REL,
            "absolute_path": absolute(EDITION_MISCONCEPTION_DEMO_REL),
            "text": read_utf8(EDITION_MISCONCEPTION_DEMO_REL),
        }
    raise ValueError("Unsupported command")


def render(result, args):
    if args.json:
        return json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    if args.command == "page":
        figures = "\n".join(f"原图 {', '.join(f['labels'])}: {f['absolute_path']}" for f in result["figures"])
        layer = "本轮逐页视觉复核转写" if result.get("text_layer") == "visually_proofread_transcription" else "前阶段逐页转写"
        return f"[{result['citation']}; {layer}]\n原页图: {result['scan_absolute_path']}\n{figures}\n\n" + result["text"]
    if args.command == "chapter":
        layer = '本轮逐页视觉复核转写' if result['content_layer'] == 'visually_proofread_transcription' else '前阶段逐页转写'
        blocks = [f"# {result['unit']['title']} · 完整逐页原文（{layer}）\n"]
        for page in result["pages"]:
            blocks.append(f"\n--- {page['citation']} ---\n原页图: {page['scan_absolute_path']}\n\n" + page["text"])
        if "annotation" in result:
            blocks.append("\n\n--- 以下是编者批注，独立于作者原文 ---\n\n" + result["annotation"]["text"])
        return "\n".join(blocks)
    if args.command in ("note", "annotation", "segment"):
        metadata = {k: v for k, v in result.items() if k != "text"}
        return json.dumps(metadata, ensure_ascii=False, indent=2) + "\n\n" + result["text"]
    if args.command == "drawing":
        # A readable projection; the complete scene remains available with --json.
        scene = result["scene"]
        texts = [{"id": e["id"], "text": e.get("text"), "link": e.get("link"), "containerId": e.get("containerId")}
                 for e in scene["elements"] if e.get("text") is not None]
        arrows = [{k: e.get(k) for k in ["id", "type", "startBinding", "endBinding", "points", "startArrowhead", "endArrowhead", "link"]}
                  for e in scene["elements"] if e.get("type") in ("arrow", "line")]
        return json.dumps({"drawing": result["drawing"], "text_elements": texts, "arrows_and_lines": arrows,
                           "projection": "Text and connections only; use --json for all original scene properties."}, ensure_ascii=False, indent=2) + "\n"
    if args.command == "misconception-demo":
        return result["text"]
    if args.command == "practice":
        if "exercises" in result:
            lines = [f"# 《学习观》1.0.0 逐章试一题（共 {result['count']} 组两步练习）\n"]
            for ex in result["exercises"]:
                lines.append(f"- {ex['unit_id']} {ex['title']}（PDF {ex['pdf_start']}–{ex['pdf_end']}）：{ex['practice']['ask']}")
            return "\n".join(lines) + "\n"
        p = result["practice"]
        return (
            f"# {result['title']} · 1.0.0 试一题（PDF {result['pdf_start']}–{result['pdf_end']}）\n\n"
            f"[ask · 第一问（先锁判断与理由，再展开 check）]\n{p['ask']}\n\n"
            f"[check · 首答核对]\n{p['check']}\n\n"
            f"[retry · 换条件再试（先锁再答，再展开 compare）]\n{p['retry']}\n\n"
            f"[compare · 两次对照（不自动评分）]\n{p['compare']}\n"
        )
    if args.command == "drawio" and result.get("target") == "compare":
        return result["compare_note_text"]
    return json.dumps(result, ensure_ascii=False, indent=2) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    commands = {}
    for name in ["index", "page", "chapter", "annotation", "segment", "figure", "drawing", "note", "resolve", "concept", "search", "practice", "drawio", "misconception-demo"]:
        commands[name] = sub.add_parser(name)
        commands[name].add_argument("--json", action="store_true")
        commands[name].add_argument("--prior-transcription", action="store_true", help="Read the unchanged historical transcription rather than the accepted proofreading layer")
    commands["page"].add_argument("number", type=int)
    for name in ["chapter", "annotation"]:
        commands[name].add_argument("unit")
    commands["chapter"].add_argument("--include-annotations", action="store_true")
    commands["segment"].add_argument("segment")
    commands["segment"].add_argument("--context", type=int, choices=range(0, 11), default=0)
    commands["figure"].add_argument("figure")
    commands["drawing"].add_argument("drawing")
    for name in ["note", "resolve"]:
        commands[name].add_argument("target")
    commands["resolve"].add_argument("--from-note")
    commands["concept"].add_argument("term")
    commands["search"].add_argument("query")
    commands["search"].add_argument("--scope", choices=["author", "editor", "all"], default="author")
    commands["search"].add_argument("--regex", action="store_true")
    commands["search"].add_argument("--limit", type=int, default=12)
    commands["search"].add_argument("--offset", type=int, default=0)
    commands["search"].add_argument("--context", type=int, default=90)
    commands["practice"].add_argument("unit", nargs="?")
    commands["practice"].add_argument("--list", action="store_true", help="List all 34 two-step practice exercises")
    commands["drawio"].add_argument("target", help="Chapter 01-34, core figure (27-1/34-1/34-3/34-6), four-core, all, or compare")
    args = parser.parse_args()
    if args.command == "search" and (args.limit < 1 or args.offset < 0 or args.context < 0):
        parser.error("limit must be positive; offset and context must be nonnegative")
    try:
        result = execute(args, catalog() if args.prior_transcription else reading_catalog())
        sys.stdout.write(render(result, args))
    except (ValueError, OSError, KeyError, re.error) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    main()
