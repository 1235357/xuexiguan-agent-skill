#!/usr/bin/env python3
"""本轮派生文件写入器：材料内容由实际阅读后的 authored JSON 提供；只写本目录。"""
import json, os, sys, subprocess
from pathlib import Path
DEST=Path(__file__).resolve().parent
SKILL=DEST.parents[3]/"skills"/"read-xuexiguan"
def atomic(path,text):
    tmp=path.with_name(path.name+".tmp")
    tmp.write_text(text,encoding="utf-8")
    os.replace(tmp,path)
def dump(path,obj):
    atomic(path,json.dumps(obj,ensure_ascii=False,indent=2)+"\n")
def cli(*args):
    run=subprocess.run(["python",*args],cwd=SKILL,check=True,capture_output=True,text=True)
    return json.loads(run.stdout)
data=json.loads((DEST/sys.argv[1]).read_text(encoding="utf-8"))
unit=data["unit_id"]
packet=cli("scripts/understanding.py","packet",unit,"--json")
target=DEST/f"chapter-{unit}-evidence.json"
if not target.exists():
    tmp=target.with_name(target.name+".tmp")
    subprocess.run(["python","scripts/understanding.py","template",unit,"--output",str(tmp)],cwd=SKILL,check=True,capture_output=True)
    os.replace(tmp,target)
ev=json.loads(target.read_text(encoding="utf-8"))
ev["attempt_identity"]="/root/book_read_4"
ev["source_reconstruction"]=data["reconstruction"]
assert len(ev["segment_checks"])==len(data["explanations"])
for row,block,explanation in zip(ev["segment_checks"],packet["source_blocks"],data["explanations"]):
    src=block["source"]
    row.update(explanation=explanation,source_citations=[src["id"]],status="supported",
        assessment_scope="本轮解释与原段自查；独立复核待执行",
        source_location={"pdf_start":src["pdf_page"],"pdf_end":src["pdf_end"],
                         "book_start":src["pdf_page"]-6,"book_end":src["pdf_end"]-6,
                         "text_path":src["unit_text_path"],"content_layer":"prior_page_transcription"})
assert len(ev["visual_checks"])==len(data["figures"])
for row,observ in zip(ev["visual_checks"],data["figures"]):
    row.update(actually_viewed=True,observation=observ["observation"],uncertainties=observ.get("uncertainties",[]))
assert len(packet["scan_pages"])==len(data["scans"])
ev["scan_checks"]=[dict(pdf_page=p["pdf_page"],book_page=p["pdf_page"]-6,actually_viewed=True,
                        absolute_path=p["absolute_path"],observation=observation)
                   for p,observation in zip(packet["scan_pages"],data["scans"])]
ev["prerequisites_actually_read"]=data.get("prerequisites",[])
ev["annotation_read"]={"complete_text_read":True,"source_path":f"references/annotations/{unit}.md",
                       "source_layer":"previous_editor_annotation","note":data["annotation_note"]}
ev["held_out_validation_status"]="pending"
ev["independent_review"]["result"]="pending"
ev["semantic_truth_certified"]=False
dump(target,ev)
lines=[f"# 第{unit}章 {packet['route']['title'][3:]}：逐段带读",
       "", "本文件全部解释均标【本轮带读】；作者原文、前阶段编者批注和官网框架是不同来源。逐段作者原文由总编随后完整嵌入。本轮已逐页读文本、逐张打开扫描与本章全部原图；独立复核及未见作答仍 pending，semantic_truth_certified=false。",""]
for block,explanation in zip(packet["source_blocks"],data["explanations"]):
    s=block["source"];p=s["pdf_page"];e=s["pdf_end"]
    loc=f"PDF {p}"+(f"–{e}" if e!=p else "")+f"／书页 {p-6}"+(f"–{e-6}" if e!=p else "")
    lines += [f"## {s['id']}｜{s['title']}｜{loc}","",f"【本轮带读】{explanation}","",f"来源：{s['id']}，{s['unit_text_path']}。",""]
lines += ["## 九项整章重构",""]
for field,text in data["reconstruction"].items():
    lines += [f"### {field}","",f"【本轮带读】{text}",""]
lines += ["## 前阶段编者全文阅读记录","",data["annotation_note"],""]
for fig,observ in zip(packet["original_figures"],data["figures"]):
    lines += [f"## 实看原图 {fig['id']}（PDF {fig['pdf_page']}）","",observ["observation"],""]
if data.get("notes"):
    lines += ["## 疑点和限定","",*data["notes"],""]
atomic(DEST/f"chapter-{unit}-study.md","\n".join(lines))
qpath=DEST/"blind-questions.json"
questions=json.loads(qpath.read_text()) if qpath.exists() else {"schema":"xuexiguan-blind-questions/1","questions":[]}
questions["questions"]=[q for q in questions["questions"] if q["unit_id"]!=unit]+data["questions"]
dump(qpath,questions)
kpath=DEST/"blind-key.json"
keys=json.loads(kpath.read_text()) if kpath.exists() else {"schema":"xuexiguan-blind-key/1","answer_access":"仅答题者先原子保存独立作答之后开放","keys":[]}
keys["keys"]=[k for k in keys["keys"] if k["unit_id"]!=unit]+data["keys"]
dump(kpath,keys)
npath=DEST/"review-notes.md"
notes=npath.read_text() if npath.exists() else "# 第20–25章本轮疑点与来源限定\n\n本层不改作者原件；独立科学核验未完成，不将原书断言当成外部已验证结论。\n"
notes+=f"\n## 第{unit}章\n\n"+"\n\n".join(data.get("notes",["本轮没有发现须改动转写的明确字词差异。"]))+"\n"
atomic(npath,notes)
ledger=DEST/"reading-ledger.json"
tmp=ledger.with_name(ledger.name+".tmp")
if ledger.exists():tmp.write_bytes(ledger.read_bytes())
else:subprocess.run(["python","scripts/reading_ledger.py","init","--file",str(tmp)],cwd=SKILL,check=True,capture_output=True)
pages=packet["route"]["pdf_pages"]
subprocess.run(["python","scripts/reading_ledger.py","mark","--file",str(tmp),"--pages",f"{pages[0]}-{pages[-1]}","--text-read","--scan-viewed","--note",f"本轮 /root/book_read_4 实际全文读取第{unit}章与完整编者批注，view_image逐张看扫描与全部原图；具体观察见chapter-{unit}-evidence.json。"],cwd=SKILL,check=True,capture_output=True)
os.replace(tmp,ledger)
check=cli("scripts/understanding.py","check-evidence",str(target))
dump(DEST/f"chapter-{unit}-structure-check.json",check)
print(json.dumps({"unit":unit,"segments":len(ev["segment_checks"]),"scans":len(ev["scan_checks"]),"figures":len(ev["visual_checks"]),"semantic_truth_certified":False,"independent_review":"pending","held_out_validation":"pending","structure_valid":check["structure_valid"]},ensure_ascii=False))

