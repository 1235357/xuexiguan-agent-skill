from pathlib import Path
import json,subprocess,os
ROOT=Path('/workspace/scratch/c233b54e0430/output/xuexiguan-agent-skill')
OUT=ROOT/'docs/acceptance/2026-10-10/shard-7'
SKILL=ROOT/'skills/read-xuexiguan'
def atomic(path,data):
    tmp=path.with_name(path.name+'.tmp')
    tmp.write_text(data,encoding='utf-8')
    os.replace(tmp,path)
def save_unit(unit, explanations, reconstruction, scans, figures, questions, keys, review):
    target=OUT/f'chapter-{unit}-evidence.json'
    pending=target.with_name(target.name+'.tmp')
    if not pending.exists():
        subprocess.run(['python',str(SKILL/'scripts/understanding.py'),'template',unit,'--output',str(pending)],check=True,capture_output=True)
    evidence=json.loads(pending.read_text())
    packet=json.loads(subprocess.check_output(['python',str(SKILL/'scripts/understanding.py'),'packet',unit,'--json'],text=True))
    assert len(explanations)==len(packet['source_blocks'])
    assert len(scans)==len(packet['scan_pages'])
    assert len(figures)==len(packet['original_figures'])
    evidence['attempt_identity']='2026-10-10 / read_remaining_a / shard-7'
    evidence['source_reconstruction']=reconstruction
    for row,b,ex in zip(evidence['segment_checks'],packet['source_blocks'],explanations):
        row.update(explanation='【本轮带读】'+ex,source_citations=[b['source']['id']],status='supported')
        row['pdf_pages']=list(range(b['source']['pdf_page'],b['source']['pdf_end']+1))
    for row,ob in zip(evidence['visual_checks'],figures):
        row.update(actually_viewed=True,observation=ob,uncertainties=[])
    evidence['scan_checks']=[dict(pdf_page=p['pdf_page'],book_page=p['pdf_page']-6,actually_viewed=True,observation=ob,uncertainties=[]) for p,ob in zip(packet['scan_pages'],scans)]
    evidence['held_out_validation']=[dict(question_id=q['id'],result='pending',review_result='pending',answer_before_feedback=None) for q in questions]
    evidence['independent_review'].update(result='pending',method='尚待另一复核者实际对照原文、图与逐段解释；未虚填复核活动。')
    evidence['semantic_truth_certified']=False
    evidence['mastery_claim']=False
    evidence['annotation_read']={'source':f'references/annotations/{unit}.md','actually_read_complete':True,'identity':'前阶段编者原创解说，非作者右栏'}
    atomic(target,json.dumps(evidence,ensure_ascii=False,indent=2)+'\n')
    labels={'chapter_question':'本章问题','definitions_and_distinctions':'定义与区别','argument_in_source_order':'按来源顺序重构论证','examples_and_analogies':'例子与类比','figures_and_tables':'图表对应','conditions_and_limits':'条件与边界','links_to_previous_and_next':'前后章联系','author_editor_new_separation':'来源分离','unresolved_questions':'未解事项'}
    md=[f"# {packet['route']['title']}逐段带读",'','全部解释标【本轮带读】，为本次新增派生层，不冒作作者原文。来源为完整逐页转写及本轮实际打开的扫描、原图；前阶段批注独立读取。独立复核和盲答待执行，semantic_truth_certified=false。','']
    for b,ex in zip(packet['source_blocks'],explanations):
        s=b['source']; end=s['pdf_end']; page=str(s['pdf_page']) if end==s['pdf_page'] else f"{s['pdf_page']}–{end}"; book=str(s['pdf_page']-6) if end==s['pdf_page'] else f"{s['pdf_page']-6}–{end-6}"
        md.extend([f"## {s['id']} · {s['title']} · PDF {page}／书页 {book}",'','【本轮带读】'+ex,'',f"来源：《学习观》{packet['route']['title']}，{s['id']}，references/pages/p{s['pdf_page']:04d}.md（跨页段连读至 PDF {end}）。",''])
    md.extend(['# 九项整章重构',''])
    for k,v in reconstruction.items(): md.extend(['## '+labels[k],'','【本轮带读】'+v,''])
    md.extend(['# 实际视觉观察',''])
    for p,ob in zip(packet['scan_pages'],scans): md.extend([f"- PDF {p['pdf_page']}／书页 {p['pdf_page']-6}：【本轮带读】{ob}"])
    md.extend([''])
    for f,ob in zip(packet['original_figures'],figures): md.extend([f"- {','.join(f['labels'])}（{f['id']}）：【本轮带读】{ob}"])
    atomic(OUT/f'chapter-{unit}-study.md','\n'.join(md)+'\n')
    for name,new in [('blind-questions.json',questions),('blind-key.json',keys)]:
        path=OUT/name
        arr=json.loads(path.read_text()) if path.exists() else []
        arr=[r for r in arr if r.get('unit_id')!=unit]+new
        atomic(path,json.dumps(arr,ensure_ascii=False,indent=2)+'\n')
    notes=OUT/'review-notes.md'
    existing=notes.read_text() if notes.exists() else '# 本轮对照与待查事项\n\n作者科学或哲学断言以书中陈述记录，不据本次解释宣称已独立证实。\n'
    atomic(notes,existing+f'\n## 单元 {unit}\n\n'+review+'\n')
    ledger=OUT/'reading-ledger.json'; ledger_tmp=OUT/'reading-ledger.json.tmp'
    if ledger.exists(): ledger_tmp.write_bytes(ledger.read_bytes())
    else: subprocess.run(['python',str(SKILL/'scripts/reading_ledger.py'),'init','--file',str(ledger_tmp)],check=True,capture_output=True)
    pages=','.join(str(p['pdf_page']) for p in packet['scan_pages'])
    subprocess.run(['python',str(SKILL/'scripts/reading_ledger.py'),'mark','--file',str(ledger_tmp),'--pages',pages,'--text-read','--scan-viewed','--note',f'本轮单元 {unit} 全部原段完整读取，逐张 view_image 实际打开扫描与全部原图；具体观察见 chapter-{unit}-evidence.json。'],check=True,capture_output=True)
    os.replace(ledger_tmp,ledger)
    result=json.loads(subprocess.check_output(['python',str(SKILL/'scripts/understanding.py'),'check-evidence',str(target)],text=True))
    print(json.dumps({'unit':unit,'segments':len(explanations),'scans':len(scans),'figures':len(figures),'questions':len(questions),'check':result},ensure_ascii=False))
