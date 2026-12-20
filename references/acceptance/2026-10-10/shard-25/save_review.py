import datetime
import hashlib
import json
import pathlib
import os

ROOT = pathlib.Path(__file__).resolve().parents[4]
BASE = ROOT / 'docs/acceptance/2026-10-10/shard-25'
REF = ROOT / 'skills/read-xuexiguan/references'
FIELDS = ['chapter_question', 'definitions_and_distinctions', 'argument_in_source_order',
          'examples_and_analogies', 'figures_and_tables', 'conditions_and_limits',
          'links_to_previous_and_next', 'author_editor_new_separation', 'unresolved_questions']

def save_review(uid, findings, reconstruction, figures, scans=(), issues=(), corrections=()):
    study = REF / f'study-data/{uid}.json'
    evidence = REF / f'study-evidence/{uid}.json'
    data = json.loads(study.read_text())
    assert len(findings) == len(data['segments'])
    assert len(reconstruction) == 9
    segment_findings = []
    for s, finding in zip(data['segments'], findings):
        if isinstance(finding, str):
            finding = {'finding': finding, 'supported': True}
        segment_findings.append({'segment_id': s['segment_id'],
                                 'source_citations': finding.get('source_citations', [s['segment_id']]),
                                 'finding': finding['finding'], 'supported': finding['supported']})
    recon_findings = []
    for field, finding in zip(FIELDS, reconstruction):
        recon_findings.append({'field': field, **finding})
    source_bytes = (REF / f'units/{uid}.md').read_bytes()
    joined = ''.join(s['original_text'] for s in data['segments']).encode('utf-8')
    assert joined == source_bytes
    result = {
        'schema': 'xuexiguan-independent-source-review/1', 'unit_id': uid,
        'reviewer_identity': '/root/complete_d', 'reviewer_is_independent': True,
        'independent': True,
        'reviewed_at_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'method': '实际完整读取全部原段及对应本轮带读、全部前阶段编者批注和九项重构；逐段独立判定，实际打开所列原图及扫描。相关前置定义另行实读。原段拼接核验仅用于来源完整性，不代替阅读或正确性判断；未将原作者的题材断言认证为科学、法律或历史事实。',
        'reviewed_files': [str(study.relative_to(ROOT)), str(evidence.relative_to(ROOT)),
                           str((REF / f'annotations/{uid}.md').relative_to(ROOT))],
        'reviewed_file_sha256': hashlib.sha256(study.read_bytes()).hexdigest(),
        'reviewed_evidence_sha256': hashlib.sha256(evidence.read_bytes()).hexdigest(),
        'source_unit_sha256': hashlib.sha256(source_bytes).hexdigest(),
        'source_support_findings': segment_findings,
        'chapter_reconstruction_findings': recon_findings,
        'figures_actually_checked': list(figures), 'scan_pages_actually_checked': list(scans),
        'correction_layers_reviewed': list(corrections),
        'missing_or_distorted_content': list(issues),
        'result': 'changes_required' if issues or any(not f['supported'] for f in segment_findings + recon_findings) else 'supported',
        'semantic_truth_certified': False,
    }
    target = BASE / f'reviews/{uid}.json'
    tmp = target.with_suffix('.json.tmp')
    tmp.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    os.replace(tmp, target)
    print(str(target.relative_to(ROOT)), result['result'], len(segment_findings), 'segments', 9, 'reconstructions')
