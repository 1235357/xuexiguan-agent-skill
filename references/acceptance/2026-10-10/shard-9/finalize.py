"""Atomically save the actual reading declarations supplied by this shard's reader."""
import json
import os
import subprocess
import tempfile
from pathlib import Path

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[3]
SKILL = REPO / 'skills/read-xuexiguan'
CAT = json.loads((SKILL / 'references/catalog.json').read_text())

def atomic(path, text):
    path = Path(path)
    fd, name = tempfile.mkstemp(prefix=path.name + '.', suffix='.tmp', dir=path.parent)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(name, path)

def dump(path, value):
    atomic(path, json.dumps(value, ensure_ascii=False, indent=2) + '\n')

def append_rows(filename, rows, schema):
    path = OUT / filename
    value = json.loads(path.read_text()) if path.exists() else {'schema': schema, 'items': []}
    units = {r['unit_id'] for r in rows}
    value['items'] = [r for r in value['items'] if r['unit_id'] not in units] + rows
    dump(path, value)

def finish(unit, explanations, reconstruction, scans, visuals, questions, keys, notes, extra_citations=None):
    fd, tmp = tempfile.mkstemp(prefix=f'chapter-{unit}-template.', suffix='.tmp', dir=OUT)
    os.close(fd)
    Path(tmp).unlink()
    subprocess.run(['python', 'scripts/understanding.py', 'template', unit, '--output', tmp], cwd=SKILL, check=True, capture_output=True)
    evidence = json.loads(Path(tmp).read_text())
    Path(tmp).unlink()
    segments = [s for s in CAT['segments'] if s['unit_id'] == unit]
    assert len(explanations) == len(segments), (unit, len(explanations), len(segments))
    assert set(reconstruction) == set(evidence['source_reconstruction'])
    unit_meta = next(u for u in CAT['units'] if u['id'] == unit)
    assert list(scans) == list(range(unit_meta['pdf_start'], unit_meta['pdf_end'] + 1))
    evidence['attempt_identity'] = 'read_remaining_c / shard-9 / 2026-10-10'
    evidence['source_reconstruction'] = reconstruction
    for row, segment, explanation in zip(evidence['segment_checks'], segments, explanations):
        assert explanation.strip()
        row['explanation'] = '【本轮带读】' + explanation
        row['source_citations'] = [segment['id']] + (extra_citations or {}).get(segment['id'], [])
        row['status'] = 'supported'
        row['review_scope'] = '本轮作者原段对照；独立语义复核仍待完成'
    assert len(visuals) == len(evidence['visual_checks'])
    for row, observation in zip(evidence['visual_checks'], visuals):
        row.update(actually_viewed=True, observation=observation, uncertainties=[])
    pages = {p['pdf_page']: p for p in CAT['pages']}
    evidence['scan_checks'] = [{'pdf_page': p, 'print_page': p - 6, 'actually_viewed': True,
                              'observation': text, 'uncertainties': []} for p, text in scans.items()]
    evidence['annotation_read'] = {'content_layer': '前阶段编者批注', 'path': unit_meta['annotation_path'],
                                   'complete_text_actually_read': True, 'status': 'read_not_author_right_column'}
    evidence['held_out_validation'] = [{'question_id': q['id'], 'status': 'pending', 'unseen_before_answer': None,
                                         'answer_before_feedback': '', 'review_result': 'pending'} for q in questions]
    evidence['independent_review']['result'] = 'pending'
    evidence['independent_review']['method'] = '待另一分片独立对照作者原段、扫描和原图；未执行'
    evidence['semantic_truth_certified'] = False
    evidence['unread_original_segments'] = []
    evidence['unviewed_scan_pages'] = []
    evidence['unviewed_original_figures'] = []
    dump(OUT / f'chapter-{unit}-evidence.json', evidence)
    study = [f'# {unit_meta["title"]}｜本轮逐段带读', '',
             '以下全部解说标为【本轮带读】，属于新增派生解释；作者原文与前阶段编者批注各有独立来源。未取得本章作者官网右栏解说。独立复核、盲答仍待完成，semantic_truth_certified=false。', '']
    for row, s in zip(evidence['segment_checks'], segments):
        p1, p2 = s['pdf_page'], s.get('pdf_end', s['pdf_page'])
        label = str(p1) if p1 == p2 else f'{p1}–{p2}'
        print_label = str(p1-6) if p1 == p2 else f'{p1-6}–{p2-6}'
        study.extend([f'## {s["id"]}｜PDF {label}／书页 {print_label}｜{s["title"]}', '', row['explanation'], '',
                      '来源：' + '、'.join(row['source_citations']) + '。', ''])
    study.extend(['## 【本轮带读】九项整章重构', ''])
    for name, content in reconstruction.items():
        study.extend([f'### {name}', '', '【本轮带读】' + content, ''])
    study.extend(['## 【本轮带读】扫描与原图观察', ''])
    for p, text in scans.items():
        study.extend([f'- PDF {p}／书页 {p-6}：{text}'])
    for fig in evidence['visual_checks']:
        study.append(f'- {fig["figure_id"]}：{fig["observation"]}')
    atomic(OUT / f'chapter-{unit}-study.md', '\n'.join(study) + '\n')
    for q in questions:
        q['unit_id'] = unit
        assert set(q) <= {'id', 'unit_id', 'question'}
    for k in keys:
        k['unit_id'] = unit
    append_rows('blind-questions.json', questions, 'xuexiguan-blind-questions/1')
    append_rows('blind-key.json', keys, 'xuexiguan-blind-key/1')
    notes_path = OUT / 'review-notes.json'
    n = json.loads(notes_path.read_text()) if notes_path.exists() else {}
    n[unit] = notes
    dump(notes_path, n)
    note_lines = ['# 本轮来源疑点与复核事项', '', '【本轮记录】这些事项保留在派生层，不修改原件。未完成的独立事实核验不能写成作者错误；未发现差异也不证明逐字校勘无误。', '']
    for u, values in n.items():
        note_lines.extend([f'## 单元 {u}', ''])
        note_lines.extend('- ' + v for v in values)
        note_lines.append('')
    atomic(OUT / 'review-notes.md', '\n'.join(note_lines) + '\n')
    ledger = OUT / 'reading-ledger.json'
    fd, tmp = tempfile.mkstemp(prefix='reading-ledger.', suffix='.tmp', dir=OUT)
    os.close(fd)
    if ledger.exists():
        Path(tmp).write_bytes(ledger.read_bytes())
    else:
        Path(tmp).unlink()
        subprocess.run(['python', 'scripts/reading_ledger.py', 'init', '--file', tmp], cwd=SKILL, check=True, capture_output=True)
    subprocess.run(['python', 'scripts/reading_ledger.py', 'mark', '--file', tmp, '--pages', f'{unit_meta["pdf_start"]}-{unit_meta["pdf_end"]}',
                    '--text-read', '--scan-viewed', '--note', f'本轮read_remaining_c已全文阅读单元{unit}全部作者原段及完整旧编者批注；每页已用view_image实际打开；具体观察见chapter-{unit}-evidence.json。'], cwd=SKILL, check=True, capture_output=True)
    os.replace(tmp, ledger)
    result = subprocess.run(['python', 'scripts/understanding.py', 'check-evidence', str(OUT / f'chapter-{unit}-evidence.json')], cwd=SKILL, check=True, capture_output=True, text=True)
    dump(OUT / f'chapter-{unit}-structure-check.json', json.loads(result.stdout))
    print(json.dumps({'unit': unit, 'segments': len(segments), 'scan_pages': len(scans), 'original_figures': len(visuals), 'blind_questions': len(questions), 'saved': True, 'semantic_truth_certified': False}, ensure_ascii=False))
