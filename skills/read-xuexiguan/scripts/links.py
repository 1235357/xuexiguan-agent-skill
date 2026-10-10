"""Extract current Obsidian wiki/Markdown destinations without third parties."""
import re
from common import checked_path, load_json, read_utf8


def extract(text, source):
    # Preserve newlines so positions still identify source lines.
    def blank(match):
        return "\n" * match[0].count("\n")
    visible = re.sub(r"%%[\s\S]*?%%", blank, text)
    visible = re.sub(r"```[\s\S]*?```", blank, visible)
    visible = re.sub(r"`[^`\n]+`", "", visible)
    rows, consumed = [], []
    offset = 0
    while True:
        start = visible.find("[[", offset)
        if start < 0:
            break
        end = visible.find("]]", start+2)
        if end < 0:
            raise ValueError(f"Unclosed wiki link: {source}")
        body = visible[start+2:end].replace("\\|", "|")
        target = body.split("|",1)[0]
        rows.append({"source":source,"syntax":"wiki_embed" if start and visible[start-1]=="!" else "wiki_link",
                     "line":visible.count("\n",0,start)+1,"target":target,"raw":visible[start:end+2]})
        consumed.append((start,end+2)); offset=end+2
    i = 0
    while i < len(visible):
        if visible[i] != "[" or any(a <= i < b for a,b in consumed):
            i += 1; continue
        start, bracket_depth, j = i, 1, i+1
        while j < len(visible) and bracket_depth:
            if visible[j] == "[" and (j==0 or visible[j-1]!="\\"):
                bracket_depth += 1
            elif visible[j] == "]" and visible[j-1]!="\\":
                bracket_depth -= 1
            j += 1
        if bracket_depth or j >= len(visible) or visible[j] != "(":
            i += 1; continue
        target_start, depth, k = j+1, 1, j+1
        while k < len(visible) and depth:
            if visible[k] == "(" and visible[k-1]!="\\":
                depth += 1
            elif visible[k] == ")" and visible[k-1]!="\\":
                depth -= 1
            k += 1
        if depth:
            raise ValueError(f"Unclosed Markdown target: {source}")
        target = visible[target_start:k-1].strip()
        if target.startswith("<") and target.endswith(">"):
            target = target[1:-1]
        rows.append({"source":source,"syntax":"markdown_embed" if start and visible[start-1]=="!" else "markdown_link",
                     "line":visible.count("\n",0,start)+1,"target":target,"raw":visible[start:k]})
        i = k
    for row in rows:
        row["category"] = "external" if row["target"].startswith(("http://","https://")) else "local_protocol" if row["target"].startswith("obsidian://") else "internal"
    return rows


def current_links(data):
    rows = []
    for note in data["notes"]:
        rows.extend(extract(read_utf8(note["path"]),note["book_path"]))
    for drawing in data["drawings"]:
        scene = load_json(checked_path(drawing["scene_path"]))
        source = next(n["book_path"] for n in data["notes"] if n["path"]==drawing["source_path"])
        for element in scene["elements"]:
            if element.get("link") and not element.get("isDeleted",False):
                target=element["link"]
                rows.append({"source":source,"syntax":"native_element_link","element_id":element["id"],"target":target,
                             "category":"external" if target.startswith(("http://","https://")) else "local_protocol" if target.startswith("obsidian://") else "internal"})
    for page in data["pages"]:
        rows.extend(extract(read_utf8(page["text_path"]),f"page-transcriptions/p{page['pdf_page']:04d}.md"))
    return rows
