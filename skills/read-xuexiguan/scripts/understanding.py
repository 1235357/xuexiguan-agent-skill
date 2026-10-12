"""Complete reading paths, source-grounded chapter packets, and review evidence.

This organizes every source segment without shortening the original book.
Literal term matches are candidates, not inferred semantic prerequisites.
Review validates evidence structure; no program can certify complete meaning.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
from book import unit_lookup
from common import ROOT, absolute, catalog, reading_catalog, checked_path, load_json, read_utf8

TASKS = {
    "c": "说明这段提出或回应什么问题、连接哪两段论证；列出文中限定和未解决的问题。",
    "d": "按原文说明知识／概念的规定、适用条件与边界；与易混概念比较，引用完整原段。",
    "e": "还原这个具体例子的对象、条件、过程和结果；说明它对应哪个知识点，以及哪部分只是例子的具体取值。",
    "t": "还原类比或对比的双方；指出对应关系、保持和改变的条件，以及文本没有支持的外推。",
    "h": "保留该标题、提要、版权、目录或格式内容；说明其实际作用，不能因它不是知识定义而跳过。",
}
RECONSTRUCTION = ["chapter_question", "definitions_and_distinctions", "argument_in_source_order",
                  "examples_and_analogies", "figures_and_tables", "conditions_and_limits",
                  "links_to_previous_and_next", "author_editor_new_separation", "unresolved_questions"]


def make_plan(data=None):
    data = catalog() if data is None else data
    atlas = load_json(ROOT / "references/author-site/atlas.json")
    units = []
    occurrences = []
    for position, unit in enumerate(data["units"]):
        body = read_utf8(unit["text_path"])
        segments = [s for s in data["segments"] if s["unit_id"] == unit["id"]]
        prior = {}
        for concept in data["concepts"]:
            for segment in segments:
                text = body[segment["start_char"]:segment["end_char"]]
                for match in re.finditer(re.escape(concept["term"]), text):
                    occurrences.append({"term": concept["term"], "segment_id": segment["id"],
                                        "start_char": segment["start_char"]+match.start(),
                                        "end_char": segment["start_char"]+match.end(),
                                        "definition_segment_id": concept["segmentId"],
                                        "evidence_kind": "literal_occurrence_candidate"})
                    if concept["unitId"] != unit["id"] and concept["page"] < unit["pdf_start"]:
                        prior[concept["segmentId"]] = concept
        pages = [p for p in data["pages"] if unit["pdf_start"] <= p["pdf_page"] <= unit["pdf_end"]]
        figures = [f for f in data["figures"] if unit["pdf_start"] <= f["pdf_page"] <= unit["pdf_end"]]
        website_chapter = next((c for c in atlas["chapters"] if str(c["id"]).zfill(2) == unit["id"]), None)
        units.append({"unit_id": unit["id"], "title": unit["title"], "sequence": position+1,
                      "previous_unit": data["units"][position-1]["id"] if position else None,
                      "next_unit": data["units"][position+1]["id"] if position+1<len(data["units"]) else None,
                      "pdf_pages": [p["pdf_page"] for p in pages], "text_path": unit["text_path"],
                      "text_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
                      "segment_ids": [s["id"] for s in segments],
                      "material_counts": dict(Counter(s["type"] for s in segments)),
                      "figure_ids": [f["id"] for f in figures],
                      "concepts_located_in_unit": [c for c in data["concepts"] if c["unitId"] == unit["id"]],
                      "earlier_definition_candidates": sorted(prior.values(),key=lambda c:c["page"]),
                      "author_site_chapter_frame": website_chapter,
                      "reconstruction_fields": RECONSTRUCTION})
    return {"schema": "xuexiguan-understanding-plan/1", "content_layer": "new_reading_organization",
            "units": units, "material_tasks": TASKS, "literal_term_occurrences": occurrences,
            "source_coverage": {"units": len(units), "segments": len(data["segments"]),
                                "pages": len(data["pages"]), "figures": len(data["figures"])},
            "boundary": "All original sequence and bytes are retained. Candidate terms are not a certified semantic graph; templates and structure checks do not prove understanding."}


def rebuild():
    plan = make_plan()
    output = ROOT / "references/understanding/plan.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(plan,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    lines = ["# 全书完整阅读路径", "", "本路径只组织原文，不以任务卡替换正文。按37单元顺序读完；每一单元都包含全部段落。",
             "术语出现关系由字面匹配生成，须回到定义原段判断实际意义，不能当作已确认的依赖图。", "",
             "| 顺序 | 单元 | PDF页 | 完整段落 | 原图 | 完整阅读与理解任务 |", "| --- | --- | --- | --- | --- | --- |"]
    for unit in plan["units"]:
        pages = unit["pdf_pages"]
        lines.append(f"| {unit['sequence']} | {unit['unit_id']} {unit['title']} | {pages[0]}–{pages[-1]} | {len(unit['segment_ids'])} | {len(unit['figure_ids'])} | `python scripts/understanding.py packet {unit['unit_id']}` |")
    (ROOT/"references/reading-path.md").write_text("\n".join(lines)+"\n",encoding="utf-8")
    return verify_plan()


def verify_plan():
    plan = load_json(ROOT/"references/understanding/plan.json")
    if plan != make_plan():
        raise ValueError("Reading path differs from full source-derived organization")
    data = catalog()
    if [s for u in plan["units"] for s in u["segment_ids"]] != [s["id"] for s in data["segments"]]:
        raise ValueError("Source segments omitted or reordered")
    if [p for u in plan["units"] for p in u["pdf_pages"]] != list(range(1,351)):
        raise ValueError("Pages omitted or duplicated")
    if sorted(f for u in plan["units"] for f in u["figure_ids"]) != sorted(f["id"] for f in data["figures"]):
        raise ValueError("Figure coverage differs")
    return {"status": "PASS", **plan["source_coverage"],
            "literal_occurrences": len(plan["literal_term_occurrences"]),
            "meaning_boundary": "Exact source coverage and evidence organization, not proof of semantic understanding."}


def reading_plan(prior_transcription=False):
    data = catalog() if prior_transcription else reading_catalog()
    path = "references/proofread/understanding-plan.json" if data.get("text_layer") == "visually_proofread_transcription" else "references/understanding/plan.json"
    return load_json(ROOT/path)


def packet(unit_id, include_annotations=False, with_prior_definitions=False, prior_transcription=False):
    data = catalog() if prior_transcription else reading_catalog()
    unit = unit_lookup(data,unit_id)
    plan = reading_plan(prior_transcription)
    route = next(u for u in plan["units"] if u["unit_id"] == unit["id"])
    body = read_utf8(unit["text_path"])
    segments = [s for s in data["segments"] if s["unit_id"] == unit["id"]]
    blocks = [{"source": s, "complete_original_text": body[s["start_char"]:s["end_char"]],
               "understanding_task": TASKS[s["type"]]} for s in segments]
    if "".join(b["complete_original_text"] for b in blocks) != body:
        raise ValueError("Chapter packet drops or changes source text")
    result = {"route": route, "source_layer": data.get("text_layer", "prior_page_transcription"), "complete_original_text": body,
              "source_blocks": blocks,
              "scan_pages": [{"pdf_page": p["pdf_page"], "absolute_path": absolute(p["scan_path"])} for p in data["pages"] if p["unit_id"] == unit["id"]],
              "original_figures": [dict(f,absolute_path=absolute(f["path"])) for f in data["figures"] if f["id"] in route["figure_ids"]],
              "reading_order": ["前言和所属部分任务", "本章全部作者原文与扫描／原图", "按原段顺序重构论证",
                                "复查实际需要的前章定义与跨章联系", "独立编者批注与第一章作者带读", "新情境作答、独立复核与勘误"],
              "task_layer": "new_understanding_tasks", "no_mastery_claim": True}
    if include_annotations:
        result["previous_editor_annotation"] = {"content_layer": "prior_editor_annotation", "text": read_utf8(unit["annotation_path"])}
    if with_prior_definitions:
        result["earlier_definition_source_blocks"] = []
        for concept in route["earlier_definition_candidates"]:
            source = next(s for s in data["segments"] if s["id"] == concept["segmentId"])
            full = read_utf8(source["unit_text_path"])
            result["earlier_definition_source_blocks"].append({"locator":concept,"source":source,
                "complete_original_text":full[source["start_char"]:source["end_char"]],
                "relationship_status":"literal_candidate_requires_contextual_review"})
    return result


def template(unit_id, prior_transcription=False):
    data = packet(unit_id, prior_transcription=prior_transcription)
    return {"schema":"xuexiguan-understanding-evidence/1", "unit_id":data["route"]["unit_id"],
            "source_sha256":data["route"]["text_sha256"], "attempt_identity":"",
            "source_reconstruction":{key:"" for key in RECONSTRUCTION},
            "segment_checks":[{"segment_id":s["source"]["id"],"explanation":"","source_citations":[],
                               "status":"not_assessed"} for s in data["source_blocks"]],
            "visual_checks":[{"figure_id":f["id"],"actually_viewed":False,"observation":"","uncertainties":[]} for f in data["original_figures"]],
            "held_out_validation":[],
            "independent_review":{"reviewer_identity":"","reviewer_is_independent":False,"method":"",
                                  "source_support_findings":[],"missing_or_distorted_content":[],
                                  "result":"not_assessed"},
            "meaning_limit":"Evidence declarations require substantive review. File coverage and self-assessment do not certify complete author intent."}


def check_evidence(path, prior_transcription=False):
    evidence = load_json(path)
    expected = template(evidence["unit_id"], prior_transcription)
    if evidence["source_sha256"] != expected["source_sha256"]:
        raise ValueError("Evidence was recorded against another source version")
    rows = evidence["segment_checks"]
    expected_ids = [r["segment_id"] for r in expected["segment_checks"]]
    ids = [r["segment_id"] for r in rows]
    if ids != expected_ids:
        raise ValueError("Evidence must cover every segment in original order")
    source_ids = {s["id"] for s in catalog()["segments"]}
    for row in rows:
        citations = row["source_citations"]
        if not isinstance(citations,list) or not all(isinstance(c,str) and c in source_ids for c in citations):
            raise ValueError("Source citations must use actual source segment IDs")
        if row["status"] == "supported" and row["segment_id"] not in citations:
            raise ValueError("Supported segment explanation must cite its own complete source")
    if [f["figure_id"] for f in evidence["visual_checks"]] != [f["figure_id"] for f in expected["visual_checks"]]:
        raise ValueError("Original figure checks missing or reordered")
    unknown_status = [r["status"] for r in rows if r["status"] not in ("not_assessed","needs_review","supported")]
    if unknown_status:
        raise ValueError("Unknown segment review status")
    not_supported = [r["segment_id"] for r in rows if r["status"] != "supported" or not r["explanation"].strip() or not r["source_citations"]]
    missing_fields = [key for key in RECONSTRUCTION if not evidence["source_reconstruction"].get(key,"").strip()]
    missing_figures = [f["figure_id"] for f in evidence["visual_checks"] if not f["actually_viewed"] or not f["observation"].strip()]
    review = evidence["independent_review"]
    independent = bool(evidence["attempt_identity"].strip() and review["reviewer_identity"].strip() and review["reviewer_identity"] != evidence["attempt_identity"] and
                       review["reviewer_is_independent"] and review["method"].strip() and review["source_support_findings"] and
                       review["result"] == "supported" and not review["missing_or_distorted_content"])
    validation = evidence["held_out_validation"]
    validated = bool(validation) and all(v.get("unseen_before_answer") is True and v.get("answer_before_feedback") and
                                        v.get("source_citations") and v.get("review_result") == "supported" for v in validation)
    structured_evidence_complete = not (not_supported or missing_fields or missing_figures) and independent and validated
    return {"structure_valid":True,"unit_id":evidence["unit_id"],"segment_count":len(rows),
            "segments_pending":not_supported,"reconstruction_fields_pending":missing_fields,"figures_pending":missing_figures,
            "independent_review_declared":independent,"held_out_validation_declared":validated,
            "structured_evidence_complete":structured_evidence_complete,
            "semantic_truth_certified":False,
            "boundary":"This checks declarations and evidence structure. An independent reviewer must actually verify content and held-out responses; the script cannot certify author intent or mastery."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    sub.add_parser("rebuild");sub.add_parser("verify");route=sub.add_parser("path");route.add_argument("--prior-transcription",action="store_true")
    reading=sub.add_parser("packet");reading.add_argument("unit")
    reading.add_argument("--json",action="store_true")
    reading.add_argument("--include-annotations",action="store_true")
    reading.add_argument("--with-prior-definitions",action="store_true")
    form=sub.add_parser("template");form.add_argument("unit");form.add_argument("--output",type=Path,required=True)
    evidence=sub.add_parser("check-evidence");evidence.add_argument("file",type=Path)
    for command in (reading,form,evidence):command.add_argument("--prior-transcription",action="store_true")
    args=parser.parse_args()
    try:
        if args.command=="rebuild":result=rebuild()
        elif args.command=="verify":result=verify_plan()
        elif args.command=="path":result=reading_plan(args.prior_transcription)["units"]
        elif args.command=="template":
            if args.output.exists():raise ValueError("Refusing to overwrite an existing evidence file")
            args.output.parent.mkdir(parents=True,exist_ok=True)
            with args.output.open("x",encoding="utf-8") as stream:json.dump(template(args.unit,args.prior_transcription),stream,ensure_ascii=False,indent=2);stream.write("\n")
            result={"status":"created-pending-template","path":str(args.output.resolve()),"mastery_claim":False}
        elif args.command=="check-evidence":result=check_evidence(args.file,args.prior_transcription)
        else:
            result=packet(args.unit,args.include_annotations,args.with_prior_definitions,args.prior_transcription)
            if not args.json:
                print(f"# {result['route']['title']} · 完整原文\n\n{result['complete_original_text']}")
                print("\n--- 以下是本次增量理解任务与完整资源定位，独立于作者原文 ---\n")
                print(json.dumps({k:v for k,v in result.items() if k not in ("complete_original_text","source_blocks","previous_editor_annotation")},ensure_ascii=False,indent=2))
                for block in result["source_blocks"]:
                    s=block["source"];print(f"{s['id']} / PDF {s['pdf_page']}–{s['pdf_end']} / {s['title']}: {block['understanding_task']}")
                if "previous_editor_annotation" in result:
                    print("\n--- 以下是前阶段编者批注，独立于作者原文及本次任务 ---\n"+result["previous_editor_annotation"]["text"])
                return
        if args.command == "packet" and args.json:
            # Source blocks concatenate exactly to the complete body; emit it once.
            result.pop("complete_original_text")
            result["source_text_rule"] = "Concatenate source_blocks.complete_original_text in their given order to recover the exact complete unit text."
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (OSError,ValueError,KeyError,TypeError) as exc:
        parser.exit(1,f"Understanding organization failed: {exc}\n")


if __name__=="__main__":main()
