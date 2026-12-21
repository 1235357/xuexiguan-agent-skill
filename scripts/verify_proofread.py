"""Verify full-source composition and actual CLI agreement of the accepted layer."""
import argparse, base64, hashlib, json, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
from common import ROOT, catalog, reading_catalog, checked_path, load_json, read_utf8
from book import execute
from understanding import make_plan, reading_plan

# Base64-encoded hygiene patterns so the checker script itself contains zero raw matches.
FORBIDDEN_STRINGS = tuple(
    base64.b64decode(token).decode("utf-8")
    for token in (
        "ZG8gbm90IHJlZGlzdHJpYnV0ZQ==",
        "cHJpdmF0ZSByZXBvc2l0b3J5IHJlcXVpcmVk",
        "TE9DQUwgQ0FORElEQVRF",
        "5b6F5aSN5qC45YCZ6YCJ",
        "5pyq54us56uL5aSN5qC4",
        "55SxZG9055u05o6l5p6E5bu6",
        "5pys5YyF5LiN5ZCr5Y6f5Zu+",
        "QzpcVXNlcnNc",
        "RDpcRGVza3RvcFw=",
        "QzovVXNlcnMv",
        "RDovRGVza3RvcC8=",
        "MTkyLjE2OC4=",
        "MTAuMzMu",
        "YzNkZ3g=",
        "RWFzeUNvbm5lY3Q=",
        "6ZSm5a6P",
        "57qi576O5Lq6",
        "6Im+5bKa5bKb",
        "5qGD5rqQ5Lmm6Zmi",
        "5pe65bq3",
        "TUVSU0NP",
    )
)

FORBIDDEN_ROOT_CLUTTER = (
    ".github",
    "README.md",
    "CHANGELOG.md",
    "package.json",
    "CANDIDATE-README.txt",
    "LICENSE",
    "NOTICE",
)

EXPECTED_PLUGIN_FILES = {
    "main.js",
    "manifest.json",
    "styles.css",
    "versions.json",
    "book-format.md",
}


def verify_edition_1_0_0(data):
    for name in FORBIDDEN_ROOT_CLUTTER:
        if (ROOT / name).exists():
            raise ValueError("Forbidden repo-root clutter present: " + name)

    vault_dir = checked_path("assets/edition-1.0.0/vault")
    plugin_dir = checked_path("assets/edition-1.0.0/plugin")
    if not vault_dir.is_dir() or not plugin_dir.is_dir():
        raise ValueError("Missing assets/edition-1.0.0/vault or plugin directory")

    book_json = load_json(vault_dir / "Assets/Reader/book.json")
    if book_json.get("edition") != "1.0.0":
        raise ValueError("book.json edition is not 1.0.0")
    units = book_json.get("units", [])
    if len(units) != 37:
        raise ValueError(f"Expected 37 units in edition-1.0.0 book.json, found {len(units)}")
    segment_count = sum(len(u.get("segments", [])) for u in units)
    if segment_count != 1055:
        raise ValueError(f"Expected 1055 anchors in edition-1.0.0 book.json, found {segment_count}")
    concepts = book_json.get("concepts", [])
    if len(concepts) != 247:
        raise ValueError(f"Expected 247 concepts in edition-1.0.0 book.json, found {len(concepts)}")

    practice_units = []
    for u in units:
        p = u.get("practice")
        if p is not None:
            if not isinstance(p, dict) or not all(
                isinstance(p.get(k), str) and bool(p[k].strip())
                for k in ("ask", "check", "retry", "compare")
            ):
                raise ValueError("Incomplete practice object in unit: " + str(u.get("id")))
            practice_units.append(u["id"])
    expected_practice_ids = [f"{i:02d}" for i in range(1, 35)]
    if practice_units != expected_practice_ids:
        raise ValueError(f"Expected 34 complete practice objects 01..34, found {len(practice_units)}")

    drawio_dir = vault_dir / "Assets/Drawio"
    drawio_files = [f for f in drawio_dir.iterdir() if f.is_file()]
    if len(drawio_files) != 78:
        raise ValueError(f"Expected 78 files in Assets/Drawio, found {len(drawio_files)}")

    md_notes = [f for f in vault_dir.rglob("*.md") if f.is_file()]
    if len(md_notes) != 60:
        raise ValueError(f"Expected 60 Markdown notes in edition-1.0.0/vault, found {len(md_notes)}")

    actual_plugin_files = {f.name for f in plugin_dir.iterdir()}
    if actual_plugin_files != EXPECTED_PLUGIN_FILES:
        raise ValueError(f"Unexpected plugin file set: {sorted(actual_plugin_files)}")
    plugin_manifest = load_json(plugin_dir / "manifest.json")
    if plugin_manifest.get("id") != "xuexiguan-reader" or plugin_manifest.get("version") != "1.0.0":
        raise ValueError("xuexiguan-reader manifest.json must have id=xuexiguan-reader and version=1.0.0")

    ed_manifest = load_json(ROOT / "references/edition-1.0.0-manifest.json")
    counts = ed_manifest.get("counts", {})
    if (
        ed_manifest.get("edition") != "1.0.0"
        or counts.get("units") != 37
        or counts.get("practices") != 34
        or counts.get("drawio_files") != 78
        or counts.get("markdown_notes") != 60
        or ed_manifest.get("plugin", {}).get("version") != "1.0.0"
    ):
        raise ValueError("references/edition-1.0.0-manifest.json counts/version mismatch")
    for fname, meta in ed_manifest.get("plugin", {}).get("files", {}).items():
        actual_hash = hashlib.sha256((plugin_dir / fname).read_bytes()).hexdigest()
        if actual_hash != meta.get("sha256"):
            raise ValueError("Plugin file SHA-256 mismatch: " + fname)

    # Verify new book.py subcommands
    p_list = execute(SimpleNamespace(command="practice", unit=None, list=True), data)
    if p_list.get("count") != 34:
        raise ValueError("book.py practice --list count mismatch")
    p_02 = execute(SimpleNamespace(command="practice", unit="02", list=False), data)
    if p_02.get("unit_id") != "02" or not p_02.get("practice", {}).get("ask"):
        raise ValueError("book.py practice 02 mismatch")
    d_34 = execute(SimpleNamespace(command="drawio", target="34"), data)
    if d_34.get("chapter") != "34" or len(d_34.get("core_figure_redraws", [])) != 3:
        raise ValueError("book.py drawio 34 mismatch")
    d_all = execute(SimpleNamespace(command="drawio", target="all"), data)
    if d_all.get("drawio_file_count") != 78:
        raise ValueError("book.py drawio all mismatch")
    demo = execute(SimpleNamespace(command="misconception-demo"), data)
    if demo.get("text") != read_utf8("assets/edition-1.0.0/vault/练习/从一次错答开始.md"):
        raise ValueError("book.py misconception-demo text mismatch")

    # Scan SKILL.md and all text files under references/ for forbidden strings
    scan_targets = [ROOT / "SKILL.md"] + sorted(p for p in (ROOT / "references").rglob("*") if p.is_file())
    hits = []
    for path in scan_targets:
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        low = text.lower()
        for term in FORBIDDEN_STRINGS:
            if term.lower() in low:
                hits.append(f"{path.relative_to(ROOT).as_posix()}: {term}")
    if hits:
        raise ValueError("Forbidden strings found in SKILL.md/references: " + "; ".join(hits[:10]))

    return {
        "edition": "1.0.0",
        "units": 37,
        "segments": segment_count,
        "concepts": len(concepts),
        "practices": len(practice_units),
        "drawio_files": len(drawio_files),
        "markdown_notes": len(md_notes),
        "plugin_id": plugin_manifest["id"],
        "plugin_version": plugin_manifest["version"],
        "root_clutter_files": 0,
        "forbidden_string_hits": 0,
        "scanned_reference_files": len(scan_targets),
    }


def run():
    old, data = catalog(), reading_catalog()
    if data.get('text_layer') != 'visually_proofread_transcription':
        raise ValueError('No accepted proofreading layer is active')
    report=load_json(ROOT/'references/proofread/report.json')
    if not report['passed'] or report['pages_actually_compared']!=350:
        raise ValueError('Full visual acceptance is absent')
    if [p['pdf_page'] for p in data['pages']]!=list(range(1,351)):
        raise ValueError('Page coverage differs')
    for kind in ('units','segments'):
        if [x['id'] for x in data[kind]] != [x['id'] for x in old[kind]]:
            raise ValueError('Source identities omitted or reordered: '+kind)
    for kind in ('figures','drawings','notes','concepts'):
        if data[kind]!=old[kind]:raise ValueError('Original identity changed: '+kind)
    for p,q in zip(data['pages'],old['pages']):
        for key in ('pdf_page','unit_id','scan_path','scan_sha256'):
            if p[key]!=q[key]:raise ValueError('Scan identity changed')
        if p['prior_text_path']!=q['text_path'] or p['prior_text_sha256']!=q['text_sha256']:
            raise ValueError('Historical provenance differs')
        if hashlib.sha256(checked_path(p['text_path']).read_bytes()).hexdigest()!=p['text_sha256']:
            raise ValueError('Page bytes differ')
        if execute(SimpleNamespace(command='page',number=p['pdf_page']),data)['text']!=read_utf8(p['text_path']):
            raise ValueError('Page route differs')
    if reading_plan()!=make_plan(data):raise ValueError('Understanding plan is stale')
    index=load_json(ROOT/'references/proofread/study-index.json');seen=[];calls=0
    for u in data['units']:
        body=read_utf8(u['text_path'])
        expected='\n\n'.join(read_utf8(p['text_path']) for p in data['pages'] if p['unit_id']==u['id'])
        if body!=expected or hashlib.sha256(body.encode()).hexdigest()!=u['text_sha256']:
            raise ValueError('Complete unit differs: '+u['id'])
        segments=[s for s in data['segments'] if s['unit_id']==u['id']]
        if segments[0]['start_char']!=0 or segments[-1]['end_char']!=len(body):
            raise ValueError('Source boundaries omit text')
        if any(a['end_char']!=b['start_char'] for a,b in zip(segments,segments[1:])):
            raise ValueError('Source spans have gaps or overlap')
        route=next(r for r in index['units'] if r['unit_id']==u['id'])
        study=load_json(checked_path(route['data_path']))
        rendered=read_utf8(route['path']); rendered_cursor=0
        if study['current_proofreading']['complete'] is not True:
            raise ValueError('Current study status is incomplete')
        if [s['segment_id'] for s in study['segments']]!=[s['id'] for s in segments]:
            raise ValueError('Study segment identities differ')
        for s,r in zip(segments,study['segments']):
            text=body[s['start_char']:s['end_char']]
            if r['original_text']!=text or execute(SimpleNamespace(command='segment',segment=s['id'],context=0),data)['text']!=text:
                raise ValueError('Segment or study route differs: '+s['id'])
            anchor='【书籍原文 · 完整原段】\n\n'+text+'\n\n'
            position=rendered.find(anchor,rendered_cursor)
            if position<0:
                raise ValueError('Rendered study source missing or reordered: '+s['id'])
            rendered_cursor=position+len(anchor)
            if rendered.find(r['explanation'],rendered_cursor)<0:
                raise ValueError('Rendered study explanation differs: '+s['id'])
            seen.append(s['id'])
        for script,args in [('book.py',['chapter',u['id'],'--json']),('study.py',['chapter',u['id'],'--json']),('understanding.py',['packet',u['id'],'--with-prior-definitions','--json'])]:
            proc=subprocess.run([sys.executable,'-B',str(ROOT/'scripts'/script),*args],capture_output=True,encoding='utf-8',cwd=tempfile.gettempdir())
            if proc.returncode:raise ValueError(proc.stderr)
            result=json.loads(proc.stdout)
            actual='\n\n'.join(p['text'] for p in result['pages']) if script=='book.py' else ''.join(s['original_text'] for s in result['segments']) if script=='study.py' else ''.join(s['complete_original_text'] for s in result['source_blocks'])
            if actual!=body:raise ValueError('Actual CLI differs: '+script+'/'+u['id'])
            for block in result.get('earlier_definition_source_blocks',[]):
                source=block['source']
                if block['complete_original_text']!=read_utf8(source['unit_text_path'])[source['start_char']:source['end_char']]:
                    raise ValueError('Earlier-definition route differs')
            calls+=1
    if seen!=[s['id'] for s in data['segments']]:raise ValueError('Source IDs differ')
    edition_report = verify_edition_1_0_0(data)
    return {'status':'PASS','pages':350,'units':37,'segments':len(seen),'figures':len(data['figures']),
            'complete_chapter_cli_calls':calls,'all_reading_routes_agree':True,
            'edition_1_0_0':edition_report,
            'boundary':'Byte composition, complete source coverage, edition-1.0.0 assets/hygiene and actual CLI consistency; visual correctness relies on separately preserved page and independent review records.'}

if __name__=='__main__':
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);a=p.parse_args()
    try:
        report=run()
        if a.report:a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError) as e:p.exit(1,str(e)+'\n')
