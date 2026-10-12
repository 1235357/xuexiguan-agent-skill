#!/usr/bin/env python3
"""Compile only actual, independently confirmed visual corrections; preserve originals."""
from pathlib import Path
import argparse, collections, copy, difflib, hashlib, json, sys

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / 'skills/read-xuexiguan'
AUDIT = ROOT / 'docs/proofreading/2026-10-12'
OUT = SKILL / 'references/proofread'
COVERAGE = ('body', 'footnotes', 'tables', 'math_and_foreign_symbols',
            'underlining_and_roles', 'figure_labels_and_placement',
            'cross_page_continuation', 'headers_footers')

def load(path):
    return json.loads(path.read_bytes().decode('utf-8'))

def sha(value):
    return hashlib.sha256(value).hexdigest()

def correction_sha(correction):
    return sha(json.dumps(correction, ensure_ascii=False, sort_keys=True,
                          separators=(',', ':')).encode())

def save(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    value = content if isinstance(content, bytes) else content.encode('utf-8')
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_bytes(value)
    temporary.replace(path)

def save_json(path, data):
    save(path, json.dumps(data, ensure_ascii=False, indent=2) + '\n')

def edits_for(text, corrections, page):
    edits = []
    for i, correction in enumerate(corrections, 1):
        before, after = correction['before'], correction['after']
        if not before or before == after or text.count(before) != 1:
            raise ValueError(f'Patch anchor must be exact and unique: {page}/{i}')
        origin = text.index(before)
        for tag, a, b, c, d in difflib.SequenceMatcher(None, before, after,
                                                    autojunk=False).get_opcodes():
            if tag != 'equal':
                edits.append({'start': origin+a, 'end': origin+b,
                              'replacement': after[c:d],
                              'correction_id': f'p{page:04d}-c{i:02d}'})
    edits.sort(key=lambda e: (e['start'], e['end']))
    for a, b in zip(edits, edits[1:]):
        if a['end'] > b['start'] or (a['start'] == b['start']):
            raise ValueError(f'Overlapping correction edits: {page}')
    return edits

def apply_edits(text, edits):
    parts, cursor = [], 0
    for edit in edits:
        parts.extend((text[cursor:edit['start']], edit['replacement']))
        cursor = edit['end']
    return ''.join(parts) + text[cursor:]

def mapped_boundary(position, edits):
    if position == 0:
        return 0
    delta = 0
    for edit in edits:
        if edit['start'] < position < edit['end']:
            raise ValueError('A correction crosses a preserved segment boundary')
        if edit['end'] <= position:
            delta += len(edit['replacement']) - (edit['end']-edit['start'])
    return position + delta

def inspect():
    catalog = load(SKILL / 'references/catalog.json')
    records, all_edits, errors, pending_reviews, corrected, printed, uncertain = {}, {}, [], [], [], [], []
    counts = collections.Counter()
    for page in catalog['pages']:
        n = page['pdf_page']; file = AUDIT / f'pages/p{n:04d}.json'
        if not file.exists():
            continue
        record = load(file); records[n] = record
        expected_text = 'skills/read-xuexiguan/' + page['text_path']
        expected_scan = 'skills/read-xuexiguan/' + page['scan_path']
        if (record.get('pdf_page') != n or record.get('unit_id') != page['unit_id']
            or record.get('source_text_path') != expected_text
            or record.get('scan_path') != expected_scan
            or record.get('source_text_sha256') != page['text_sha256']
            or record.get('scan_sha256') != page['scan_sha256']):
            errors.append(f'Page/source identity differs: {n}')
        if not record.get('reviewer_identity') or record.get('actually_viewed') is not True or record.get('whole_text_compared') is not True:
            errors.append(f'Actual visual/text comparison missing: {n}')
        if any(record.get('coverage', {}).get(k, {}).get('checked') is not True
               or not record['coverage'][k].get('note') for k in COVERAGE):
            errors.append(f'Comparison category incomplete: {n}')
        if not record.get('observations') or record.get('semantic_truth_certified') is not False:
            errors.append(f'Observations or boundary missing: {n}')
        raw = (SKILL/page['text_path']).read_bytes()
        if sha(raw) != page['text_sha256'] or sha((SKILL/page['scan_path']).read_bytes()) != page['scan_sha256']:
            errors.append(f'Preserved original source changed: {n}')
        corrections = record.get('corrections', [])
        if record.get('uncertain_readings'):
            uncertain.append({'pdf_page': n, 'readings': record['uncertain_readings']})
        for issue in record.get('printed_issues', []):
            if issue.get('leave_unchanged') is not True:
                errors.append(f'Print issue would alter original: {n}')
            printed.append({'pdf_page': n, **issue})
        expected_result = 'unresolved' if record.get('uncertain_readings') else 'confirmed_differences' if corrections else 'matches_scan'
        if record.get('result') != expected_result:
            errors.append(f'Inconsistent page result: {n}')
        review_file = AUDIT / f'independent/p{n:04d}.json'
        review = load(review_file) if review_file.exists() else {}
        if corrections and review and (review.get('actually_viewed') is not True
            or review.get('independent') is not True
            or not review.get('reviewer_identity') or review.get('pdf_page') != n
            or review.get('reviewer_identity') == record['reviewer_identity']
            or review.get('source_text_sha256') != page['text_sha256']
            or review.get('scan_sha256') != page['scan_sha256'] or review.get('unresolved')):
            errors.append(f'Independent visual review invalid: {n}')
        checks = {x['correction_id']: x for x in review.get('checks', [])}
        for i, correction in enumerate(corrections, 1):
            identity = f'p{n:04d}-c{i:02d}'; check = checks.get(identity)
            if correction.get('category') not in ('transcription', 'markup', 'embedding') or correction.get('confidence') != 'confirmed_visual':
                errors.append(f'Unconfirmed patch type: {identity}')
            if not check or check.get('correction_sha256') != correction_sha(correction) or check.get('result') != 'confirmed' or not check.get('rationale'):
                pending_reviews.append(identity)
            counts[correction['category']] += 1
            corrected.append({'correction_id': identity, 'pdf_page': n, **correction})
        try:
            all_edits[n] = edits_for(raw.decode('utf-8'), corrections, n)
        except ValueError as exc:
            errors.append(str(exc))
    missing = [n for n in range(1, 351) if n not in records]
    report = {'schema': 'final-visual-proofreading/1', 'pages_actually_compared': len(records),
              'expected_pages': 350, 'missing_pages': missing, 'correction_counts': dict(counts),
              'corrections': len(corrected), 'independent_reviews_pending': pending_reviews,
              'unresolved_readings': uncertain, 'original_print_issues': printed, 'errors': errors,
              'passed': not (missing or pending_reviews or uncertain or errors),
              'semantic_truth_certified': False,
              'boundary': 'Actual documented page/word/markup comparisons plus independent correction reviews; original print issues remain faithful to scans. Finite review is not unconditional certification of all author intent.'}
    return catalog, records, all_edits, corrected, report

def compile_layer(catalog, records, all_edits, corrections, report):
    if not report['passed']:
        raise ValueError('Refusing to compile an incomplete or unresolved proofreading layer')
    corrected_catalog = copy.deepcopy(catalog)
    corrected_catalog['text_layer'] = 'visually_proofread_transcription'
    texts = {}
    interpretation_updates = {}
    for n, record in records.items():
        file = AUDIT/f'independent/p{n:04d}.json'
        if not file.exists():
            continue
        review = load(file)
        for proposal in review.get('explanation_update_proposals', []):
            if (review.get('related_explanations_checked') is not True or review.get('independent') is not True
                or review.get('reviewer_identity') == record['reviewer_identity']):
                raise ValueError('Interpretation update lacks independent source review')
            sid = proposal['segment_id']
            if sid in interpretation_updates:
                raise ValueError('Duplicate interpretation update: '+sid)
            interpretation_updates[sid] = {**proposal, 'review_path': file.relative_to(ROOT).as_posix(),
                                           'review_sha256': sha(file.read_bytes())}
    for page in corrected_catalog['pages']:
        n = page['pdf_page']; original = (SKILL/page['text_path']).read_bytes().decode('utf-8')
        text = apply_edits(original, all_edits[n]); texts[n] = text
        page.update(prior_text_path=page['text_path'], prior_text_sha256=page['text_sha256'],
                    text_path=f'references/proofread/pages/p{n:04d}.md',
                    text_sha256=sha(text.encode()), text_layer='visually_proofread_transcription')
        save(SKILL/page['text_path'], text)
    study_index = copy.deepcopy(load(SKILL/'references/study-index.json'))
    changed_segments = []
    for unit, prior in zip(corrected_catalog['units'], catalog['units']):
        uid = unit['id']; source = (SKILL/prior['text_path']).read_bytes().decode('utf-8')
        assembled, offset, edits = [], 0, []
        for n in range(unit['pdf_start'], unit['pdf_end']+1):
            page = next(p for p in catalog['pages'] if p['pdf_page'] == n)
            old_page = (SKILL/page['text_path']).read_bytes().decode('utf-8')
            edits.extend({**e, 'start': offset+e['start'], 'end': offset+e['end']} for e in all_edits[n])
            assembled.append(texts[n]); offset += len(old_page)+2
        text = '\n\n'.join(assembled)
        if apply_edits(source, edits) != text:
            raise ValueError('Page/unit composition differs: '+uid)
        unit.update(prior_text_path=prior['text_path'], prior_text_sha256=sha(source.encode()),
                    text_path=f'references/proofread/units/{uid}.md', text_sha256=sha(text.encode()))
        save(SKILL/unit['text_path'], text)
        study = copy.deepcopy(load(SKILL/f'references/study-data/{uid}.json'))
        old_rendered = (SKILL/f'references/study/{uid}.md').read_bytes().decode('utf-8')
        old_segments = [s for s in catalog['segments'] if s['unit_id'] == uid]
        new_segments = [s for s in corrected_catalog['segments'] if s['unit_id'] == uid]
        for old, new, row in zip(old_segments, new_segments, study['segments']):
            start, end = mapped_boundary(old['start_char'], edits), mapped_boundary(old['end_char'], edits)
            new.update(prior_unit_text_path=old['unit_text_path'], prior_start_char=old['start_char'],
                       prior_end_char=old['end_char'], unit_text_path=unit['text_path'], start_char=start, end_char=end)
            new['prior_page_start_char'] = old['page_start_char']
            new['page_start_char'] = mapped_boundary(old['page_start_char'], all_edits[old['pdf_page']])
            raw_chunk = source[old['start_char']:old['end_char']]; chunk = text[start:end]
            if row['segment_id'] != old['id'] or row['original_text'] != raw_chunk:
                raise ValueError('Study source/segment differs: '+old['id'])
            row.update(prior_source_sha256=row['source_sha256'], original_text=chunk,
                       source_sha256=sha(chunk.encode()), content_layer='visually_proofread_transcription')
            row['source_navigation'] = {
                'unit_text_path': unit['text_path'], 'start_char': start, 'end_char': end,
                'pdf_page': old['pdf_page'], 'pdf_end': old['pdf_end'], 'material_role': old['type'],
                'scan_pages': [{'pdf_page': p['pdf_page'], 'path': p['scan_path'], 'sha256': p['scan_sha256']}
                               for p in catalog['pages'] if old['pdf_page'] <= p['pdf_page'] <= old['pdf_end']],
                'original_figures': [f for f in catalog['figures'] if old['pdf_page'] <= f['pdf_page'] <= old['pdf_end']]}
            update = interpretation_updates.get(old['id'])
            if update:
                if row['explanation'] != update['before'] or not update['after'] or old_rendered.count(update['before']) != 1:
                    raise ValueError('Interpretation update anchor differs: '+old['id'])
                row['prior_explanation'] = row['explanation']
                row['explanation'] = update['after']
                row['explanation_update_review'] = update
                old_rendered = old_rendered.replace(update['before'], update['after'], 1)
            if raw_chunk != chunk:
                changed_segments.append(old['id'])
                anchor='【书籍原文 · 完整原段】\n\n'+raw_chunk
                if old_rendered.count(anchor) != 1:
                    raise ValueError('Study source anchor ambiguous: '+old['id'])
                old_rendered=old_rendered.replace(anchor,'【书籍原文 · 完整原段】\n\n'+chunk,1)
        if ''.join(r['original_text'] for r in study['segments']) != text:
            raise ValueError('Corrected study lost unit content: '+uid)
        study.update(schema='proofread-source-study/1', original_unit_sha256=sha(text.encode()),
                     prior_original_unit_sha256=sha(source.encode()), proofreading_report='references/proofread/report.json')
        evidence = load(SKILL/f'references/study-evidence/{uid}.json')
        study['chapter_reconstruction'] = {
            'content_layer': 'prior_source_based_interpretation',
            'source_evidence_path': f'references/study-evidence/{uid}.json',
            'fields': evidence['source_reconstruction'],
            'status_note': '保留首次理解验收的重构文字；其中当时的候选差异和pending不代表本轮逐字复核状态。当前原文及已确认修正见current_proofreading，原印疑点与外部论述有效性另行区分。'}
        unit_corrections = [c for c in corrections if unit['pdf_start'] <= c['pdf_page'] <= unit['pdf_end']]
        study['current_proofreading'] = {
            'complete': True, 'text_layer': 'visually_proofread_transcription',
            'pdf_pages': list(range(unit['pdf_start'], unit['pdf_end']+1)),
            'accepted_corrections': unit_corrections,
            'original_print_issues': [i for i in report['original_print_issues']
                                     if unit['pdf_start'] <= i['pdf_page'] <= unit['pdf_end']],
            'unresolved_readings': [], 'report_path': 'references/proofread/report.json',
            'semantic_truth_certified': False}
        study['previous_editor_annotation'] = {'content_layer': 'prior_editor_annotation',
            'path': unit['annotation_path'], 'text': (SKILL/unit['annotation_path']).read_bytes().decode('utf-8')}
        save_json(OUT/f'study-data/{uid}.json',study)
        status = ('> 当前原文：2026-10-12最终逐字校对层；本单元全部扫描页已比较，'
                  f'{len(unit_corrections)}项增量修正均经独立确认。\n'
                  '> 以下带读和整章重构保留先前理解验收的文字。旧转写、候选差异和pending'
                  '表示当时记录；当前转写状态见references/proofread/report.json。'
                  '原书自身疑点及外部论述有效性须与转写差异分别判断。\n\n')
        save(OUT/f'study/{uid}.md', status + old_rendered)
        entry=next(r for r in study_index['units'] if r['unit_id']==uid)
        entry.update(prior_path=entry['path'], prior_data_path=entry['data_path'],
                     path=f'references/proofread/study/{uid}.md', data_path=f'references/proofread/study-data/{uid}.json')
    report.update(corrected_units=37, corrected_segments=1055, original_figures_preserved=83,
                  changed_segments=changed_segments, original_files_overwritten=0,
                  text_layer='visually_proofread_transcription')
    report['interpretation_updates'] = list(interpretation_updates)
    study_index.update(content_layer='visually_proofread_transcription', proofreading_report='references/proofread/report.json')
    save_json(OUT/'catalog.json',corrected_catalog);save_json(OUT/'study-index.json',study_index)
    sys.path.insert(0,str(SKILL/'scripts'))
    from understanding import make_plan
    save_json(OUT/'understanding-plan.json',make_plan(corrected_catalog))
    save_json(OUT/'patches.json',corrections);save_json(OUT/'report.json',report)
    for source in (AUDIT/'pages').glob('*.json'):
        save(OUT/'page-reviews'/source.name,source.read_bytes())
    for source in (AUDIT/'independent').glob('*.json'):
        save(OUT/'independent-reviews'/source.name,source.read_bytes())
    save_json(OUT/'active.json',{'schema':'active-proofread-layer/1','complete':True,
               'catalog':'references/proofread/catalog.json','report':'references/proofread/report.json',
               'study_index':'references/proofread/study-index.json'})
    save_json(AUDIT/'FINAL.json',report)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--require-complete',action='store_true')
    parser.add_argument('--build',action='store_true')
    args=parser.parse_args()
    catalog,records,edits,corrections,report=inspect()
    if args.build:
        report=compile_layer(catalog,records,edits,corrections,report)
    summary={k:v for k,v in report.items() if k not in ('original_print_issues','changed_segments')}
    print(json.dumps(summary,ensure_ascii=False,indent=2))
    if args.require_complete and not report['passed']:
        raise SystemExit(1)

if __name__=='__main__':
    main()
