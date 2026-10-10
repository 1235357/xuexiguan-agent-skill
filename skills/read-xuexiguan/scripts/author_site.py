"""Read and verify preserved author-site sources without executing JavaScript.

The original HTML is authoritative for HTML/SVG/CSS content. Text is a readable
projection, not a replacement. Current online and user-uploaded versions stay
separate from the scanned book and the previous editor's annotations.
"""
import argparse
import base64
import gzip
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import struct
from common import ROOT, checked_path, digest, load_json


class Blocks(HTMLParser):
    """Capture exact source substrings for all identified section elements."""
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.source = source
        self.lines = [0]
        self.lines.extend(m.end() for m in re.finditer("\n", source))
        self.sections = []
        self.depth = 0
        self.open = []
        self.feed(source)

    def position(self):
        line, column = self.getpos()
        return self.lines[line-1] + column

    def handle_starttag(self, tag, attrs):
        if tag == "section":
            self.depth += 1
            fields = dict(attrs)
            if fields.get("id"):
                self.open.append((self.depth, self.position(), fields))

    def handle_endtag(self, tag):
        if tag != "section":
            return
        if self.open and self.open[-1][0] == self.depth:
            _, start, attrs = self.open.pop()
            end = self.source.index(">", self.position()) + 1
            self.sections.append({"id": attrs["id"], "attrs": attrs,
                                  "start_char": start, "end_char": end,
                                  "html": self.source[start:end]})
        self.depth -= 1


class Text(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.output = []
        self.hidden = 0
        self.references = []
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        if self.hidden:
            return
        fields = dict(attrs)
        if tag in ("p", "h1", "h2", "h3", "li", "tr", "br", "dt", "dd", "section", "figcaption", "text"):
            self.output.append("\n")
        if fields.get("data-ref"):
            self.references.append(fields["data-ref"].split())

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden -= 1
        if not self.hidden and tag in ("p", "h1", "h2", "h3", "li", "tr", "dt", "dd", "section", "figcaption", "text"):
            self.output.append("\n")

    def handle_data(self, text):
        if not self.hidden:
            self.output.append(text)

    def text(self):
        # Whitespace changes apply only to this explicitly labelled projection.
        return re.sub(r"\n[ \t]*\n+", "\n\n", "".join(self.output)).strip()


def extract_c1e(raw, layer):
    source = raw.decode("utf-8")
    match = re.search(r"\bconst\s+DATA\s*=\s*", source)
    if not match:
        raise ValueError("Chapter source lacks paragraph metadata")
    data, _ = json.JSONDecoder().raw_decode(source[match.end():])
    groups = {"passages": [], "guides": [], "preread": []}
    for block in sorted(Blocks(source).sections, key=lambda row: row["start_char"]):
        ident = block["id"]
        kind = "passages" if re.fullmatch(r"p\d+", ident) else "guides" if re.fullmatch(r"g\d+", ident) else "preread" if re.fullmatch(r"pre\d+", ident) else None
        if kind is None:
            continue
        readable = Text(block["html"])
        headings = re.findall(r"<h[23]\b[^>]*>([\s\S]*?)</h[23]>", block["html"])
        block.update({"title": Text(headings[0]).text() if headings else ident,
                      "text": readable.text(), "inline_references": readable.references,
                      "targets": block["attrs"].get("data-targets", "").split(),
                      "html_sha256": hashlib.sha256(block["html"].encode("utf-8")).hexdigest()})
        groups[kind].append(block)
    return {"schema": "modevol-author-guide/1", "content_layer": layer,
            "source_sha256": hashlib.sha256(raw).hexdigest(),
            "paragraph_metadata": data, **groups,
            "projection_boundary": "Exact HTML blocks and metadata plus readable text. SVG geometry and styling remain in HTML; visual layout was not inspected."}


def extract_atlas(raw):
    source = raw.decode("utf-8")
    match = re.search(r'<script\b[^>]*\bid="atlas-payload"[^>]*>([\s\S]*?)</script>', source)
    if not match:
        raise ValueError("Framework source lacks atlas-payload")
    payload = gzip.decompress(base64.b64decode(match[1]))
    length = struct.unpack("<I", payload[:4])[0]
    if length > len(payload)-4:
        raise ValueError("Invalid atlas header length")
    envelope = json.loads(payload[4:4+length].decode("utf-8"))
    return envelope["atlas"]


def save_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def rebuild(input_dir):
    folder = ROOT / "assets/web-snapshots"
    folder.mkdir(parents=True, exist_ok=True)
    sources = []
    names = [("modevol-home.html", "https://www.modevol.com/"),
             ("modevol-xxg.html", "https://www.modevol.com/p/xxg"),
             ("modevol-c1e.html", "https://www.modevol.com/p/c1e")]
    for filename, url in names:
        raw = (input_dir / filename).read_bytes()
        (folder / filename).write_bytes(raw)
        sources.append({"url": url, "path": (folder / filename).relative_to(ROOT).as_posix(),
                        "bytes": len(raw), "sha256": hashlib.sha256(raw).hexdigest(),
                        "http_status_at_capture": 200, "captured_date_utc": "2026-10-10"})
    supplemental = load_json(ROOT / "assets/preservation-manifest.json")["supplements"][0]
    if len(supplemental["parts"]) != 1:
        raise ValueError("Expected unsegmented HTML supplement")
    uploaded = checked_path(supplemental["parts"][0]["path"])
    uploaded_source = {"url": "https://www.modevol.com/p/c1e", "path": uploaded.relative_to(ROOT).as_posix(),
                       "bytes": uploaded.stat().st_size, "sha256": digest(uploaded),
                       "capture_origin": "user_uploaded_html", "captured_date_utc": None}
    sources.append(uploaded_source)
    output = ROOT / "references/author-site"
    versions = [("current", folder / "modevol-c1e.html", "author_site_current_snapshot"),
                ("user-uploaded", uploaded, "author_site_user_uploaded_snapshot")]
    for version, path, layer in versions:
        save_json(output / f"c1e-{version}.json", extract_c1e(path.read_bytes(), layer))
    atlas = extract_atlas((folder / "modevol-xxg.html").read_bytes())
    save_json(output / "atlas.json", atlas)
    report = {"schema": "modevol-sources/1", "sources": sources,
              "versions": {v: f"references/author-site/c1e-{v}.json" for v, _, _ in versions},
              "atlas_path": "references/author-site/atlas.json", "atlas_concepts": len(atlas["concepts"]),
              "atlas_chapters": len(atlas["chapters"]),
              "access_boundary": "HTTP HTML and embedded data obtained; no successful browser visual inspection and no claim that all chapter annotation websites were fetched."}
    save_json(output / "manifest.json", report)
    return verify_sources()


def verify_sources():
    manifest = load_json(ROOT / "references/author-site/manifest.json")
    for source in manifest["sources"]:
        path = checked_path(source["path"])
        if path.stat().st_size != source["bytes"] or digest(path) != source["sha256"]:
            raise ValueError("Author-site source bytes changed")
    results = []
    for version, relative in manifest["versions"].items():
        source = next(s for s in manifest["sources"] if (s.get("capture_origin") == "user_uploaded_html") == (version == "user-uploaded") and s["url"].endswith("/c1e"))
        expected = extract_c1e(checked_path(source["path"]).read_bytes(), "author_site_current_snapshot" if version == "current" else "author_site_user_uploaded_snapshot")
        actual = load_json(checked_path(relative))
        if actual != expected:
            raise ValueError("Author-guide extraction is incomplete or changed")
        passages = {p["id"] for p in actual["passages"]}
        if passages != {p["id"] for p in actual["paragraph_metadata"]}:
            raise ValueError("Missing source passage")
        for block in actual["guides"] + actual["preread"] + actual["passages"]:
            referenced = set(block["targets"]) | {r for refs in block["inline_references"] for r in refs}
            if not referenced <= passages:
                raise ValueError("Unknown author-guide passage reference")
        results.append({"version": version, "complete_passages": len(actual["passages"]),
                        "complete_guides": len(actual["guides"]), "complete_preread": len(actual["preread"])})
    atlas_source = next(s for s in manifest["sources"] if s["url"].endswith("/xxg"))
    atlas = load_json(checked_path(manifest["atlas_path"]))
    if atlas != extract_atlas(checked_path(atlas_source["path"]).read_bytes()):
        raise ValueError("Atlas data changed or omitted")
    return {"status": "PASS", "snapshot_bytes_verified": len(manifest["sources"]),
            "guide_versions": results, "atlas_concepts": len(atlas["concepts"]), "atlas_chapters": len(atlas["chapters"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("index")
    sub.add_parser("verify")
    build = sub.add_parser("rebuild")
    build.add_argument("--input-dir", type=Path, required=True)
    for name in ("guide", "preread", "passage"):
        item = sub.add_parser(name)
        item.add_argument("id", nargs="?", help="Omit to return all complete blocks")
        item.add_argument("--version", choices=("current", "user-uploaded"), default="current")
        item.add_argument("--json", action="store_true", help="Include exact HTML and all original block metadata")
        if name == "guide":
            item.add_argument("--include-original", action="store_true")
    atlas = sub.add_parser("atlas")
    filters = atlas.add_mutually_exclusive_group()
    filters.add_argument("--chapter", type=int, choices=range(1,35))
    filters.add_argument("--concept")
    args = parser.parse_args()
    try:
        if args.command == "rebuild":
            result = rebuild(args.input_dir)
        elif args.command == "verify":
            result = verify_sources()
        elif args.command == "atlas":
            result = load_json(ROOT / "references/author-site/atlas.json")
            if args.chapter:
                result = {"content_layer": "author_site_current_atlas", "chapter": args.chapter,
                          "chapters": [c for c in result["chapters"] if c["id"] == args.chapter],
                          "concepts": [c for c in result["concepts"] if args.chapter in c["chapters"]]}
            elif args.concept:
                result = {"content_layer": "author_site_current_atlas", "query": args.concept,
                          "concepts": [c for c in result["concepts"] if args.concept in c["name"]]}
        elif args.command == "index":
            manifest = load_json(ROOT / "references/author-site/manifest.json")
            result = dict(manifest)
            result["guide_index"] = {version: [{"id": g["id"], "title": g["title"], "targets": g["targets"]} for g in load_json(checked_path(path))["guides"]] for version, path in manifest["versions"].items()}
        else:
            data = load_json(ROOT / f"references/author-site/c1e-{args.version}.json")
            key = {"guide": "guides", "preread": "preread", "passage": "passages"}[args.command]
            blocks = [b for b in data[key] if not args.id or b["id"] == args.id]
            if not blocks:
                raise ValueError("Unknown block id; use index to locate the source")
            result = {"content_layer": data["content_layer"], "version": args.version,
                      "source_sha256": data["source_sha256"], "blocks": blocks}
            if args.command == "guide" and args.include_original:
                targets = {t for b in blocks for t in b["targets"]}
                result["original_passages"] = [p for p in data["passages"] if p["id"] in targets]
            if not args.json:
                print(f"[{result['content_layer']}; {args.version}; HTML来源SHA256 {result['source_sha256']}]")
                print("文本是阅读投影；HTML/SVG原属性使用 --json，原HTML见来源manifest。")
                for block in blocks + result.get("original_passages", []):
                    print(f"\n--- {block['id']} {block['title']}；原文关联 {' '.join(block['targets'])} ---\n{block['text']}")
                return
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Author-site source read failed: {exc}\n")


if __name__ == "__main__":
    main()
