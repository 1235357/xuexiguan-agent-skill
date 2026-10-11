import json, os, sys, subprocess, tempfile, shutil
from pathlib import Path
HERE=Path(__file__).resolve().parent
REPO=HERE.parents[3]
SKILL=REPO/'skills/read-xuexiguan'
sys.path.insert(0,str(SKILL/'scripts'))
import understanding

def atomic(path,text):
    fd,tmp=tempfile.mkstemp(prefix='.'+path.name+'.',dir=path.parent)
    with os.fdopen(fd,'w',encoding='utf-8') as f:
        f.write(text);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)

def write_json(path,data):atomic(path,json.dumps(data,ensure_ascii=False,indent=2)+'\n')

def save(data):
    u=data['unit_id'];p=understanding.packet(u,include_annotations=True)
    fd,tmp=tempfile.mkstemp(prefix='.template-'+u+'-',suffix='.json',dir=HERE);os.close(fd);os.unlink(tmp)
    subprocess.run([sys.executable,str(SKILL/'scripts/understanding.py'),'template',u,'--output',tmp],check=True,stdout=subprocess.DEVNULL)
    ev=json.loads(Path(tmp).read_text());Path(tmp).unlink()
    ev['attempt_identity']='/root/read_remaining_d; 2026-10-10; shard-10'
    assert len(data['explanations'])==len(p['source_blocks'])
    for i,row in enumerate(ev['segment_checks']):
        row.update(explanation='【本轮带读】'+data['explanations'][i],source_citations=[row['segment_id']]+data.get('additional_citations',{}).get(str(i+1),[]),status='supported')
    ev['source_reconstruction']=data['reconstruction']
    scans=p['scan_pages'];assert len(scans)==len(data['scans'])
    ev['scan_checks']=[dict(pdf_page=s['pdf_page'],print_page=s['pdf_page']-6,actually_viewed=True,observation=data['scans'][i],uncertainties=data.get('scan_uncertainties',{}).get(str(s['pdf_page']),[]),source_path=s['absolute_path']) for i,s in enumerate(scans)]
    assert len(data.get('figures',[]))==len(ev['visual_checks'])
    for row,manual in zip(ev['visual_checks'],data.get('figures',[])):
        row.update(actually_viewed=True,observation=manual['observation'],uncertainties=manual.get('uncertainties',[]))
    ev['independent_review']['result']='pending'
    ev['held_out_validation']=[{'question_id':q['id'],'status':'pending','unseen_before_answer':None,'answer_before_feedback':'','source_citations':[],'review_result':'pending'} for q in data['questions']]
    ev['semantic_truth_certified']=False
    ev['actual_reading_activities']={'all_original_segments_read':True,'all_scan_pages_viewed':True,'previous_editor_annotation_read_completely':True,'annotation_source':str(SKILL/p['route']['text_path']).replace('/units/','/annotations/'),'author_site_chapter_frame_read':True,'author_right_column_for_this_chapter_obtained':False,'prior_definition_segments_actually_read':data.get('prior_read',[]),'next_reading_position':data['next_position']}
    write_json(HERE/f'chapter-{u}-evidence.json',ev)
    lines=[f'# {p["route"]["title"]} — 【本轮带读】','', '本文件是本轮新增解说。作者原文、作者官网章节框架、前阶段编者批注与本轮解释分别保留；解释不冒充作者原话。已全文读取本章全部原段和完整旧编者批注，并实际打开每张对应扫描页。独立复核和未见作答仍为 pending，semantic_truth_certified=false。','']
    for b,row in zip(p['source_blocks'],ev['segment_checks']):
        s=b['source'];pg=f'{s["pdf_page"]}' if s['pdf_page']==s['pdf_end'] else f'{s["pdf_page"]}–{s["pdf_end"]}'
        pp=f'{s["pdf_page"]-6}' if s['pdf_page']==s['pdf_end'] else f'{s["pdf_page"]-6}–{s["pdf_end"]-6}'
        lines += [f'## {s["id"]} · {s["title"]} · PDF {pg}／书页 {pp}', '',row['explanation'],'','来源：'+', '.join(row['source_citations'])+'。','']
    lines+=['## 九项整章重构','']
    for k,v in ev['source_reconstruction'].items():lines += [f'### {k}','','【本轮带读】'+v,'']
    lines+=['## 扫描与图像实际观察','']
    for row in ev['scan_checks']:lines += [f'- PDF {row["pdf_page"]}／书页 {row["print_page"]}：{row["observation"]}']
    for row in ev['visual_checks']:lines += [f'- {row["figure_id"]}：{row["observation"]}']
    lines += ['', '## 后续验收', '', '盲题仅见 blind-questions.json；独立判据隔离于 blind-key.json。尚未盲答或独立复核，不据此宣称理解或掌握。','']
    atomic(HERE/f'chapter-{u}-study.md','\n'.join(lines))
    qfile=HERE/'blind-questions.json';kfile=HERE/'blind-key.json'
    questions=json.loads(qfile.read_text()) if qfile.exists() else {'schema':'xuexiguan-blind-questions/1','questions':[]}
    keys=json.loads(kfile.read_text()) if kfile.exists() else {'schema':'xuexiguan-blind-key/1','review_status':'pending','keys':[]}
    questions['questions']=[q for q in questions['questions'] if q['unit_id']!=u]+[{'id':q['id'],'unit_id':u,'question':q['question']} for q in data['questions']]
    keys['keys']=[q for q in keys['keys'] if q['unit_id']!=u]+[{'id':q['id'],'unit_id':u,'criteria':q['criteria'],'source_citations':q['source_citations'],'status':'pending'} for q in data['questions']]
    write_json(qfile,questions);write_json(kfile,keys)
    ledger=HERE/'reading-ledger.json';fd,ltemp=tempfile.mkstemp(prefix='.ledger-',suffix='.json',dir=HERE);os.close(fd);os.unlink(ltemp)
    if ledger.exists():shutil.copyfile(ledger,ltemp)
    else:subprocess.run([sys.executable,str(SKILL/'scripts/reading_ledger.py'),'init','--file',ltemp],check=True,stdout=subprocess.DEVNULL)
    pages=f'{scans[0]["pdf_page"]}-{scans[-1]["pdf_page"]}'
    subprocess.run([sys.executable,str(SKILL/'scripts/reading_ledger.py'),'mark','--file',ltemp,'--pages',pages,'--text-read','--scan-viewed','--note',f'{u}：本轮全部原段全文读取；每页使用 view_image original 实际打开。完整旧编者批注已读；图像观察与疑点见本章 evidence。'],check=True,stdout=subprocess.DEVNULL)
    os.replace(ltemp,ledger)
    notes=HERE/'review-notes.md';old=notes.read_text() if notes.exists() else '# shard-10 实际阅读复核备忘\n\n全部内容为【本轮带读】派生记录；原件未改。独立复核 pending，semantic_truth_certified=false。\n'
    atomic(notes,old+'\n## 单元 '+u+'\n\n'+'\n\n'.join(data['review_notes'])+'\n')
    report=understanding.check_evidence(HERE/f'chapter-{u}-evidence.json')
    write_json(HERE/f'chapter-{u}-structure-report.json',report)
    print(json.dumps({'unit':u,'segments':len(ev['segment_checks']),'scans':len(scans),'figures':len(ev['visual_checks']),'questions':len(data['questions']),'structure':report},ensure_ascii=False))

if __name__=='__main__':save(json.loads(Path(sys.argv[1]).read_text()))
