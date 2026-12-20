"""Atomic persistence of the reader's manually supplied explanations, not reading evidence by itself."""
import json, os, subprocess
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[3] / 'skills/read-xuexiguan'

def atomic(path, text):
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(text, encoding='utf-8')
    os.replace(tmp, path)

def save(unit, explanations, reconstruction, scans, figures=(), questions=(), notes='', extra=None):
    packet = json.loads(subprocess.check_output(['python', str(ROOT/'scripts/understanding.py'), 'packet', unit, '--json'], text=True))
    path = OUT/f'chapter-{unit}-evidence.json'
    ev = json.loads(path.read_text())
    assert len(explanations) == len(packet['source_blocks']), (unit,len(explanations),len(packet['source_blocks']))
    assert len(reconstruction) == 9
    assert set(scans) == set(packet['route']['pdf_pages'])
    assert len(figures) == len(ev['visual_checks'])
    ev['attempt_identity'] = '2026-10-10 /root/book_read_1 actual-reading round'
    ev['semantic_truth_certified'] = False
    ev['source_reconstruction'] = dict(zip(ev['source_reconstruction'],reconstruction))
    parts=[f'# {packet["route"]["title"]} — 本轮带读', '', '【本轮带读】下文是本轮逐段解释；扫描书、官网作者带读和前阶段编者批注分别标识。原文由总编后续完整置于各解释之前。独立复核和未见作答尚待执行。', '']
    for row, block, explanation in zip(ev['segment_checks'],packet['source_blocks'],explanations):
        src=block['source']; row.update(explanation=explanation,source_citations=[src['id']],status='supported')
        row['source_location']={'pdf_page':src['pdf_page'],'pdf_end':src['pdf_end'],'source_path':src['unit_text_path'],'layer':'prior_page_transcription_checked_against_scan'}
        pg=str(src['pdf_page']) if src['pdf_page']==src['pdf_end'] else f'{src["pdf_page"]}–{src["pdf_end"]}'
        book='前置页' if src['pdf_page']<=6 else f'书页 {src["pdf_page"]-6}'+('' if src['pdf_page']==src['pdf_end'] else f'–{src["pdf_end"]-6}')
        parts.extend([f'## {src["id"]} · {src["title"]} · PDF {pg} / {book}', '', '【本轮带读】'+explanation, ''])
    for row,observation in zip(ev['visual_checks'],figures):
        row.update(actually_viewed=True,observation=observation,uncertainties=[])
    ev['scan_checks']=[{'pdf_page':p,'actually_viewed':True,'method':'tools.view_image opened original page PNG during this round','observation':scans[p],'source_path':next(s['absolute_path'] for s in packet['scan_pages'] if s['pdf_page']==p)} for p in packet['route']['pdf_pages']]
    ev['reading_activity']={'complete_author_text_read':True,'complete_previous_editor_annotation_read':True,'independent_review_status':'pending','held_out_answer_status':'pending'}
    if extra: ev.update(extra)
    parts.extend(['## 九项整章重构',''])
    for k,v in ev['source_reconstruction'].items(): parts.extend([f'### {k}', '', '【本轮带读】'+v, ''])
    if extra and extra.get('author_site_reading_notes'): parts.extend(['## 作者官网两版本带读观察','',extra['author_site_reading_notes'],''])
    atomic(path,json.dumps(ev,ensure_ascii=False,indent=2)+'\n')
    atomic(OUT/f'chapter-{unit}-study.md','\n'.join(parts))
    ledger=OUT/'reading-ledger.json'; temp=OUT/'.reading-ledger.mark.tmp.json'
    temp.write_bytes(ledger.read_bytes())
    page_range=','.join(map(str,packet['route']['pdf_pages']))
    subprocess.run(['python',str(ROOT/'scripts/reading_ledger.py'),'mark','--file',str(temp),'--pages',page_range,'--text-read','--scan-viewed','--note',f'实际全文读过 {unit}；逐页 view_image 已完成。具体观察见 chapter-{unit}-evidence.json scan_checks；编者全文已读。'],check=True,capture_output=True)
    os.replace(temp,ledger)
    for filename,field in [('blind-questions.json','questions'),('blind-key.json','keys')]:
        qpath=OUT/filename
        data=json.loads(qpath.read_text()) if qpath.exists() else {field:[]}
        data[field]=[q for q in data[field] if q['unit_id']!=unit]
        for n,(q,key,citations) in enumerate(questions,1):
            qid=f'shard1-{unit}-q{n}'
            obj={'id':qid,'unit_id':unit}
            obj.update({'question':q} if field=='questions' else {'criterion':key,'source_citations':citations,'answer_status':'pending'})
            data[field].append(obj)
        atomic(qpath,json.dumps(data,ensure_ascii=False,indent=2)+'\n')
    if notes:
        npath=OUT/'review-notes.md'; old=npath.read_text() if npath.exists() else '# 本轮疑点记录（/root/book_read_1）\n\n原件保持不变；以下为来源比对与范围疑点，未作外部事实认证。\n'
        atomic(npath,old+f'\n## {unit}\n\n'+notes+'\n')
    print(f'Saved {unit}: {len(explanations)} segments, {len(scans)} viewed scans, {len(figures)} viewed figure crops; review and blind answers pending.')
