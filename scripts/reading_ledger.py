"""Record actual text/visual reading coverage, separate from package completeness.

Mark only pages actually read or viewed. Never equate file presence with reading.
Keep the output outside the immutable skill package.
"""
import argparse
import json
from pathlib import Path
from common import catalog, reading_catalog, digest, load_json, checked_path


def parse_pages(value):
    pages = set()
    for item in value.split(","):
        ends = item.split("-")
        if len(ends) == 1:
            pages.add(int(ends[0]))
        elif len(ends) == 2:
            if int(ends[0]) > int(ends[1]):
                raise ValueError("Reversed page range")
            pages.update(range(int(ends[0]), int(ends[1])+1))
        else:
            raise ValueError("Invalid page range")
    if not pages or min(pages)<1 or max(pages)>350:
        raise ValueError("PDF pages must be in 1–350")
    return sorted(pages)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "mark", "status"])
    parser.add_argument("--file", required=True, type=Path)
    parser.add_argument("--pages")
    parser.add_argument("--text-read", action="store_true")
    parser.add_argument("--scan-viewed", action="store_true")
    parser.add_argument("--note", default="")
    parser.add_argument("--prior-transcription",action="store_true")
    args = parser.parse_args()
    try:
        if args.command == "init":
            ledger = {"schema": "xuexiguan-reading-ledger/1", "pages": {}, "notes": []}
            args.file.parent.mkdir(parents=True, exist_ok=True)
            with args.file.open("x", encoding="utf-8") as stream:
                json.dump(ledger, stream, ensure_ascii=False, indent=2)
        else:
            ledger = load_json(args.file)
        if args.command == "mark":
            if not args.pages or not (args.text_read or args.scan_viewed):
                raise ValueError("Provide pages and at least one actual reading activity")
            data = catalog() if args.prior_transcription else reading_catalog()
            for page in parse_pages(args.pages):
                resource = next(p for p in data["pages"] if p["pdf_page"] == page)
                record = ledger["pages"].setdefault(str(page), {})
                if args.text_read:
                    record["text_read_sha256"] = digest(checked_path(resource["text_path"]))
                if args.scan_viewed:
                    record["scan_viewed_sha256"] = digest(checked_path(resource["scan_path"]))
            if args.note:
                ledger["notes"].append({"pages": args.pages, "note": args.note})
            args.file.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        data = catalog() if args.prior_transcription else reading_catalog()
        current_text, current_scan, stale = set(), set(), []
        for p in data["pages"]:
            record = ledger["pages"].get(str(p["pdf_page"]), {})
            for key, expected, target in [("text_read_sha256",p["text_sha256"],current_text), ("scan_viewed_sha256",p["scan_sha256"],current_scan)]:
                if record.get(key) == expected:
                    target.add(p["pdf_page"])
                elif record.get(key):
                    stale.append({"page":p["pdf_page"],"activity":key})
        report = {"text_pages_read": len(current_text), "scan_pages_viewed": len(current_scan),
                  "full_text_read": len(current_text)==350, "full_visual_review": len(current_scan)==350,
                  "unread_text_pages": sorted(set(range(1,351))-current_text),
                  "unviewed_scan_pages": sorted(set(range(1,351))-current_scan), "stale_records": stale,
                  "boundary": "These are agent/user activity declarations; hashes guard source identity, not the truth of a reading declaration."}
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(2, f"Error: {exc}\n")


if __name__ == "__main__":
    main()
