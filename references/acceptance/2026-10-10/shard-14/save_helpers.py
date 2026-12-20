import hashlib, json, os, subprocess
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3]
SKILL = ROOT / 'skills/read-xuexiguan'

def atomic(path, value):
    temp = path.with_name(path.name + '.tmp')
    temp.write_text(value, encoding='utf-8')
    os.replace(temp, path)

def dump(path, value):
    atomic(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def save(unit, explanations, reconstruction, scans, visuals, questions, keys, notes, extra_citations=None):
    packet = json.loads((OUT / f'packet-{unit}.json').read_text())
    dest = OUT / f'chapter-{unit}-evidence.json'
    if not dest.exists():
        subprocess.run(['python', str(SKILL/'scripts/understanding.py'), 'template', unit, '--output', str(dest)], check=True)
    evidence = json.loads(dest.read_text())
    blocks = packet['source_blocks']
    assert len(explanations) == len(blocks), (unit,len(explanations),len(blocks))
    assert len(scans) == len(packet['scan_pages'])
    assert len(visuals) == len(packet['original_figures'])
    evidence['attempt_identity'] = 'read_finish_c / shard-14 / 2026-10-10'
    evidence['segment_checks'] = []
    lines = [f"# 第{unit}单元：本轮逐段带读", '', '本轮解释与作者原文、前阶段编者批注明确分层；尚待独立语义复核和未见作答。', '']
    for block, explanation in zip(blocks, explanations):
        source = block['source']; sid = source['id']
        cites = [sid] + (extra_citations or {}).get(sid, [])
        text = '【本轮带读】' + explanation
        evidence['segment_checks'].append({'segment_id':sid,'explanation':text,'source_citations':cites,'status':'supported','review_scope':'本轮完整原段对照，独立语义复核仍待完成'})
        pp = source['pdf_page']; end = source['pdf_end']
        lines += [f"## {sid} {source['title']}（PDF {pp}–{end}／书页 {pp-6}–{end-6}）", '',text, '', '来源：'+ '、'.join(cites), '']
    evidence['source_reconstruction'] = reconstruction
    evidence['scan_checks'] = []
    for source, obs in zip(packet['scan_pages'], scans):
        pp=source['pdf_page']; path=Path(source['absolute_path'])
        evidence['scan_checks'].append({'pdf_page':pp,'print_page':pp-6,'actually_viewed':True,'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'observation':obs,'uncertainties':[]})
    evidence['visual_checks'] = []
    for source, obs in zip(packet['original_figures'], visuals):
        path=Path(source['absolute_path'])
        evidence['visual_checks'].append({'figure_id':source['id'],'actually_viewed':True,'path':str(path),'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'observation':obs,'uncertainties':[]})
    evidence['annotation_read'] = {'content_layer':'前阶段编者批注','path':f'references/annotations/{unit}.md','sha256':hashlib.sha256((SKILL/f'references/annotations/{unit}.md').read_bytes()).hexdigest(),'complete_text_actually_read':True,'status':'read_not_author_right_column'}
    evidence['held_out_validation'] = [{'question_id':q['id'],'status':'pending','unseen_before_answer':None,'answer_before_feedback':'','review_result':'pending'} for q in questions]
    evidence['independent_review'] = {'reviewer_identity':'','reviewer_is_independent':False,'method':'待不同 Agent 独立对照完整原段、扫描和原图','source_support_findings':[],'missing_or_distorted_content':[],'result':'pending'}
    evidence['semantic_truth_certified']=False
    evidence['unread_original_segments']=[]; evidence['unviewed_scan_pages']=[]; evidence['unviewed_original_figures']=[]
    evidence['source_text_sha256']=packet['route']['text_sha256']
    lines += ['# 九项整章重构','']
    for field,value in reconstruction.items(): lines += [f'## {field}','',value,'']
    dump(dest,evidence);atomic(OUT/f'chapter-{unit}-study.md','\n'.join(lines))
    for name, entries in [('blind-questions.json',questions),('blind-key.json',keys)]:
        path=OUT/name
        old=json.loads(path.read_text()) if path.exists() else {'schema':'xuexiguan-'+name.removesuffix('.json')+'/1','questions':[]}
        old['questions']=[q for q in old['questions'] if q['unit_id']!=unit]+entries
        dump(path,old)
    note=OUT/'review-notes.md'
    current=note.read_text() if note.exists() else '# 本轮真实阅读的差异与未解事项\n\n'
    atomic(note,current+f'## 单元 {unit}\n\n'+notes+'\n\n')
    ledger=OUT/'reading-ledger.json'
    if not ledger.exists(): subprocess.run(['python',str(SKILL/'scripts/reading_ledger.py'),'init','--file',str(ledger)],check=True,capture_output=True)
    pages=packet['route']['pdf_pages']
    subprocess.run(['python',str(SKILL/'scripts/reading_ledger.py'),'mark','--file',str(ledger),'--pages',f'{pages[0]}-{pages[-1]}','--text-read','--scan-viewed','--note',f'{unit}全文逐段、完整编者批注、全部扫描和原图已实际读取；详见对应evidence扫描逐页观察，语义验收待独立复核。'],check=True,capture_output=True)
    r=subprocess.run(['python',str(SKILL/'scripts/understanding.py'),'check-evidence',str(dest)],check=True,capture_output=True,text=True)
    atomic(OUT/f'chapter-{unit}-structure-check.json',r.stdout)
    print(unit, len(blocks),'segments',len(scans),'scans',len(visuals),'figures saved atomically; semantic_truth_certified=false')
