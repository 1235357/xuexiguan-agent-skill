"""Persist actual, manually authored independent findings; no automatic semantic approval."""
import json
import hashlib
import os
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[4]
LOCAL = Path(__file__).resolve().parent
REF = ROOT / 'skills/read-xuexiguan/references'
IDENTITY = '/root/complete_e'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def atomic_json(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + '.complete_e.tmp')
    temp.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    os.replace(temp, path)

def save_review(uid, segment_findings, reconstruction_findings, scan_observations, figure_observations, extra_sources=(), issues=()):
    shard = 'shard-2' if uid == '07' else 'shard-12'
    ep = ROOT / f'docs/acceptance/2026-10-10/{shard}/chapter-{uid}-evidence.json'
    sp = REF / f'study-data/{uid}.json'
    op = REF / f'units/{uid}.md'
    ap = REF / f'annotations/{uid}.md'
    evidence = json.loads(ep.read_text())
    study = json.loads(sp.read_text())
    catalog = json.loads((REF / 'catalog.json').read_text())
    ids = [s['segment_id'] for s in study['segments']]
    assert len(segment_findings) == len(ids)
    assert ''.join(s['original_text'] for s in study['segments']).encode() == op.read_bytes()
    assert sha(op) == study['original_unit_sha256'] == evidence['source_sha256']
    assert [s['segment_id'] for s in evidence['segment_checks']] == ids
    assert all(s['explanation'] == t['explanation'] for s,t in zip(study['segments'], evidence['segment_checks']))
    assert set(reconstruction_findings) == set(evidence['source_reconstruction'])
    source_support = []
    for sid, finding in zip(ids, segment_findings):
        # Every finding is supplied manually after reading its complete source.
        source_support.append({'segment_id':sid, 'source_citations':[sid], 'finding':finding, 'supported':not any(i.get('segment_id') == sid for i in issues)})
    chapter_support = []
    for field, (finding, citations) in reconstruction_findings.items():
        chapter_support.append({'field':field, 'finding':finding, 'source_citations':citations, 'supported':not any(i.get('field') == field for i in issues)})
    scans = []
    for n, observation in scan_observations.items():
        p = next(x for x in catalog['pages'] if x['pdf_page'] == n)
        path = ROOT/'skills/read-xuexiguan'/p['scan_path']
        assert sha(path)==p['scan_sha256']
        scans.append({'pdf_page':n, 'absolute_path':str(path), 'source_sha256':sha(path), 'actually_viewed':True, 'observation':observation})
    figures = []
    for fid, observation in figure_observations.items():
        f = next(x for x in catalog['figures'] if x['id']==fid)
        path = ROOT/'skills/read-xuexiguan'/f['path']
        assert sha(path)==f['sha256']
        figures.append({'figure_id':fid, 'absolute_path':str(path), 'source_sha256':sha(path), 'actually_viewed':True, 'observation':observation})
    original_figs = {x['id'] for x in catalog['figures'] if x.get('unit_id')==uid}
    assert set(figure_observations)==original_figs
    report = {
        'schema':'independent-source-review/1', 'unit_id':uid,
        'reviewer_identity':IDENTITY, 'reviewer_is_independent':True,
        'reviewed_evidence_path':str(ep.relative_to(ROOT)), 'reviewed_evidence_sha256':sha(ep),
        'reviewed_study_path':str(sp.relative_to(ROOT)), 'reviewed_study_sha256':sha(sp),
        'source_sha256':sha(op), 'annotation_path':str(ap.relative_to(ROOT)), 'annotation_sha256':sha(ap),
        'complete_original_text_read':True, 'complete_previous_editor_annotation_read':True,
        'exact_original_segment_reconstruction_checked':True,
        'additional_complete_segments_read':list(extra_sources),
        'method':'独立读取完整原章、完整前阶段编者批注和本轮逐段study，实际打开本章全部扫描与全部原图，按原段顺序逐一判断条件、例子、范围、图文和来源身份，并逐项核对九项重构。解释和审查为新增派生层，不修改原件；结构/哈希核验只证明记录定位，不能代替语义判断。',
        'source_support_findings':source_support,
        'chapter_reconstruction_findings':chapter_support,
        'scan_checks':scans, 'visual_checks':figures,
        'missing_or_distorted_content':list(issues),
        'result':'changes_required' if issues else 'supported',
        'semantic_truth_certified':False,
        'reviewed_at_utc':datetime.now(timezone.utc).isoformat(),
        'boundary':'仅支持这些完整来源与本次解释的有限忠实性；不宣称已吸收全书全部可能作者意图。',
    }
    dest=LOCAL/'reviews'/f'{uid}.json'
    atomic_json(dest,report)
    return dest

def save_prekey(uid, judgments):
    """Source-based judgments recorded before opening the corresponding key."""
    atomic_json(LOCAL/'source-judgments'/f'{uid}.json', {
        'unit_id':uid, 'grader_identity':IDENTITY,
        'source_based_before_blind_key':True,
        'recorded_at_utc':datetime.now(timezone.utc).isoformat(),
        'cases':judgments, 'semantic_truth_certified':False,
    })

def save_grades(uid, key_comparisons, figures_by_case):
    """Use manually recorded source judgments, then add independently read key comparison."""
    acceptance = ROOT/'docs/acceptance/2026-10-10'
    prepath = LOCAL/'source-judgments'/f'{uid}.json'
    pre = json.loads(prepath.read_text())
    shard = 'shard-2' if uid=='07' else 'shard-12'
    keypath = acceptance/shard/'blind-key.json'
    questionpath = acceptance/shard/'blind-questions.json'
    cases=[]
    for judgment in pre['cases']:
        cid=judgment['id']
        frozenpath=acceptance/'answers/frozen'/f'{cid}.json'
        frozen=json.loads(frozenpath.read_text())
        answerpath=ROOT/frozen['answer_file']
        assert sha(answerpath)==frozen['answer_file_sha256']
        response=json.loads(answerpath.read_text())
        for token in frozen['answer_pointer'].lstrip('/').split('/'):
            token=token.replace('~1','/').replace('~0','~')
            response=response[int(token)] if isinstance(response,list) else response[token]
        assert response==frozen['answer']
        assert response['id']==cid and response['unit_id']==uid
        author=response.get('reviewer_identity',response.get('answerer_identity'))
        assert author not in (IDENTITY,'complete_e','/root/complete_e')
        case={
            'id':cid, 'unit_id':uid,
            'unseen_before_answer':response['unseen_before_answer'],
            'answer_before_feedback':response.get('answer',response.get('fullanswer')),
            'answer_response':response,
            'answer_file':frozen['answer_file'],
            'answer_file_sha256':frozen['answer_file_sha256'],
            'answer_pointer':frozen['answer_pointer'],
            'answer_skill_path':'references/acceptance/2026-10-10/answer-snapshots/'+frozen['answer_file_sha256']+'.json',
            'frozen_answer_record':str(frozenpath.relative_to(ROOT)),
            'source_submission_file':frozen['source_submission_file'],
            'source_citations':judgment['source_citations'],
            'grader_identity':IDENTITY,
            'grader_is_independent_of_answerer':True,
            'review_result':judgment['review_result'],
            'feedback':judgment['feedback'],
            'figures_actually_checked':figures_by_case[cid],
            'source_based_judgment_file':str(prepath.relative_to(ROOT)),
            'source_based_judgment_sha256':sha(prepath),
            'source_based_judgment_recorded_at_utc':pre['recorded_at_utc'],
            'blind_key_path':str(keypath.relative_to(ROOT)),
            'blind_key_sha256':sha(keypath),
            'blind_key_comparison_after_source_judgment':key_comparisons[cid],
            'question_file':str(questionpath.relative_to(ROOT)),
            'question_file_sha256':sha(questionpath),
            'graded_at_utc':datetime.now(timezone.utc).isoformat(),
            'method':'先实际核读冻结前反馈答案与其完整快照、SHA及JSON pointer，再独立阅读完整作者章、有关前定义和所有原图，保存基于来源的逐案判断，最后读本章对应blind-key作比较。原答卷作者与评分者不同；评分来自具体内容核对，不由键或题数自动通过。',
            'semantic_truth_certified':False,
        }
        cases.append(case)
    out={'schema':'held-out-answers-graded/1','unit_id':uid,'grader_identity':IDENTITY,'cases':cases,'semantic_truth_certified':False}
    dest=acceptance/'graded-answers'/f'{uid}.json'
    assert not dest.exists(), f'Do not overwrite another grader: {dest}'
    atomic_json(dest,out)
    return dest

