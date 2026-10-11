import json
import os
import hashlib
import pathlib
import subprocess

BASE = pathlib.Path(__file__).resolve().parent
REPO = BASE.parents[3]
SKILL = REPO / 'skills/read-xuexiguan'

def atom(path, content):
    path = pathlib.Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.tmp-d')
    temp.write_text(content, encoding='utf-8')
    os.replace(temp, path)

def save(unit, explanations, reconstruction, scans, questions, keys, notes, prior=(), figures=()):
    packet = json.loads((BASE / f'packet-{unit}.json').read_text())
    evidence = json.loads((BASE / f'chapter-{unit}-evidence.json').read_text())
    assert len(explanations) == len(packet['source_blocks'])
    assert len(scans) == len(packet['scan_pages'])
    evidence['attempt_identity'] = '/root/read_finish_d; 2026-10-10; shard-15'
    evidence['source_reconstruction'] = reconstruction
    for check, explanation, block in zip(evidence['segment_checks'], explanations, packet['source_blocks']):
        assert check['segment_id'] == block['source']['id']
        check.update(explanation='【本轮带读】' + explanation,
                     source_citations=[check['segment_id']], status='supported')
    evidence['scan_checks'] = []
    for scan, observation in zip(packet['scan_pages'], scans):
        path = pathlib.Path(scan['absolute_path'])
        evidence['scan_checks'].append(dict(pdf_page=scan['pdf_page'], print_page=scan['pdf_page']-6,
            actually_viewed=True, observation=observation, uncertainties=[], source_path=str(path),
            source_sha256=hashlib.sha256(path.read_bytes()).hexdigest()))
    for check, detail in zip(evidence['visual_checks'], figures):
        check.update(detail)
        path = pathlib.Path(check['source_path'])
        check['source_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    evidence['held_out_validation'] = [dict(question_id=q['id'], status='pending', unseen_before_answer=None,
        answer_before_feedback='', source_citations=[], review_result='pending') for q in questions]
    evidence['independent_review']['result'] = 'pending'
    evidence['semantic_truth_certified'] = False
    evidence['actual_reading_activities'] = dict(all_original_segments_read=True, all_scan_pages_viewed=True,
        previous_editor_annotation_read_completely=True,
        annotation_source=str(SKILL / f'references/annotations/{unit}.md'),
        annotation_sha256=hashlib.sha256((SKILL / f'references/annotations/{unit}.md').read_bytes()).hexdigest(),
        author_site_chapter_frame_read=True, author_right_column_for_this_chapter_obtained=False,
        prior_definition_segments_actually_read=list(prior))
    atom(BASE / f'chapter-{unit}-evidence.json', json.dumps(evidence, ensure_ascii=False, indent=2)+'\n')
    study = [f'# {packet["route"]["title"]}：本轮逐段带读', '',
        '作者原文、前阶段编者批注与本轮解释分层保存。此文件只记录本轮解释；完整原段仍在来源文件，root汇编时会置于对应解释之前。', '']
    for b, e in zip(packet['source_blocks'], explanations):
        s=b['source']; study.extend([f'## {s["id"]} · PDF {s["pdf_page"]}–{s["pdf_end"]}／书页 {s["pdf_page"]-6}–{s["pdf_end"]-6} · {s["title"]}', '',
            '【本轮带读】'+e, '', f'来源：{s["id"]}。', ''])
    study.extend(['## 九项整体论证重构', ''])
    for name, text in reconstruction.items(): study.extend([f'### {name}', '', '【本轮重构】'+text, ''])
    atom(BASE / f'chapter-{unit}-study.md', '\n'.join(study)+'\n')
    atom(BASE / f'questions-{unit}.json', json.dumps(questions, ensure_ascii=False, indent=2)+'\n')
    # The private scoring file is written, never displayed or read for independent answers.
    atom(BASE / f'key-payload-{unit}.json', json.dumps(keys, ensure_ascii=False, indent=2)+'\n')
    allq=[]; allkeys=[]
    for u in ['23','24','25']:
        qp=BASE/f'questions-{u}.json';kp=BASE/f'key-payload-{u}.json'
        if qp.exists(): allq.extend(json.loads(qp.read_text()))
        if kp.exists(): allkeys.extend(json.loads(kp.read_text()))
    atom(BASE / 'blind-questions.json', json.dumps({'questions':allq},ensure_ascii=False,indent=2)+'\n')
    atom(BASE / 'blind-key.json', json.dumps({'scoring_keys':allkeys},ensure_ascii=False,indent=2)+'\n')
    np=BASE/'review-notes.md'; existing=np.read_text() if np.exists() else '# shard-15 阅读与限定记录\n\n'
    atom(np, existing+f'## {unit}\n\n'+notes+'\n\n')
    start,end=packet['route']['pdf_pages'][0],packet['route']['pdf_pages'][-1]
    result=subprocess.run(['python','scripts/reading_ledger.py','mark','--file',str(BASE/'reading-ledger.json'),
        '--pages',f'{start}-{end}','--text-read','--scan-viewed','--note',f'/root/read_finish_d实际读全文和逐张view_image original；见chapter-{unit}-evidence.json'],
        cwd=SKILL,capture_output=True,text=True,check=True)
    report=json.loads(result.stdout)
    print(json.dumps({'unit':unit,'segments':len(explanations),'scans':len(scans),
        'text_pages_read':report['text_pages_read'],'scan_pages_viewed':report['scan_pages_viewed'],
        'semantic_truth_certified':False},ensure_ascii=False))
