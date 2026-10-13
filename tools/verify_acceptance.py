#!/usr/bin/env python3
"""Verify full-source coverage and recorded independent acceptance; not semantic proof."""
from pathlib import Path
import argparse,hashlib,json,re
ROOT=Path(__file__).resolve().parents[1];SKILL=ROOT/'skills/read-xuexiguan';AUDIT=ROOT/'docs/acceptance/2026-10-10'
def load(p):return json.loads(p.read_bytes())
def digest(b):return hashlib.sha256(b).hexdigest()
FIELDS=['chapter_question','definitions_and_distinctions','argument_in_source_order','examples_and_analogies','figures_and_tables','conditions_and_limits','links_to_previous_and_next','author_editor_new_separation','unresolved_questions']
def repository_file(reference):
 if not isinstance(reference,str) or not reference:raise ValueError('Repository source reference missing')
 path=(ROOT/reference).resolve()
 if ROOT not in path.parents or not path.is_file():raise ValueError('Source reference missing or outside repository')
 return path
def identity(value):
 """Compare declared labels only; labels cannot prove real-world independence."""
 if not isinstance(value,str):return ''
 value=value.split(';',1)[0].strip()
 match=re.search(r'/root/([^\s;,]+)',value)
 return match[1].rsplit('/',1)[-1] if match else value
def citations(values,sources,own=None):
 """Accept the actual legacy ID, located-ID and supplemental PDF schemas."""
 if not isinstance(values,list) or not values:raise ValueError('Source citations missing')
 found=set()
 for value in values:
  if isinstance(value,dict):
   sid=value.get('segment_id');source=sources.get(sid)
   if not source:raise ValueError('Unknown located source citation')
   if (value.get('source_path')!='skills/read-xuexiguan/'+source['unit_text_path'] or
       value.get('pdf_pages')!=list(range(source['pdf_page'],source['pdf_end']+1))):
    raise ValueError('Located source citation differs from catalog')
   found.add(sid)
  elif isinstance(value,str) and value in sources:found.add(value)
  elif isinstance(value,str) and re.fullmatch(r'PDF[1-9][0-9]*',value) and 1<=int(value[3:])<=350:
   continue
  else:raise ValueError('Unknown source citation')
 if own is not None and own not in found:raise ValueError('Segment explanation must cite its own source')
 return found
def reading_evidence(e,u,rows,source_rows,c,source_sha):
 """Validate persisted declarations and source identity, never actual perception."""
 uid=u['id'];sources={s['id']:s for s in c['segments']};expected=[s['id'] for s in source_rows]
 if e.get('unit_id')!=uid or e.get('source_sha256')!=source_sha:raise ValueError('Reading evidence source identity differs')
 evidence_rows=e.get('segment_checks',[])
 if [r.get('segment_id') for r in evidence_rows]!=expected:raise ValueError('Reading segment checks missing or reordered')
 if any(not e.get('source_reconstruction',{}).get(k,'').strip() for k in FIELDS):raise ValueError('Reading reconstruction incomplete')
 for checked,rendered in zip(evidence_rows,rows):
  if checked.get('status')!='supported' or not checked.get('explanation','').strip():raise ValueError('Reading segment is not supported')
  citations(checked.get('source_citations'),sources,checked['segment_id'])
  if checked['explanation']!=rendered['explanation'] or checked['source_citations']!=rendered['source_citations']:
   raise ValueError('Study explanation differs from recorded evidence')
 snapshots=[p for p in AUDIT.glob(f'shard-*/chapter-{uid}-evidence.json')
            if digest(p.read_bytes())==e.get('source_reading_evidence_sha256')]
 if len(snapshots)!=1:raise ValueError('Original reading evidence snapshot identity missing or ambiguous')
 original=load(snapshots[0])
 if original.get('unit_id')!=uid or original.get('source_sha256')!=source_sha:raise ValueError('Original reading snapshot source differs')
 if not identity(e.get('attempt_identity')) or identity(e['attempt_identity'])!=identity(original.get('attempt_identity')):
  raise ValueError('Declared reader differs from original reading snapshot')
 pages=[p for p in c['pages'] if p['unit_id']==uid];scans=e.get('scan_checks',[])
 figures=[f for f in c['figures'] if f['unit_id']==uid];visual=e.get('visual_checks',[])
 if [r.get('pdf_page') for r in scans]!=[p['pdf_page'] for p in pages]:raise ValueError('Scan declarations missing, duplicated or reordered')
 if [r.get('figure_id') for r in visual]!=[f['id'] for f in figures]:raise ValueError('Figure declarations missing, duplicated or reordered')
 for record,page in zip(scans,pages):
  if record.get('actually_viewed') is not True or not record.get('observation','').strip():raise ValueError('Actual scan declaration missing')
  for key in ('sha256','source_sha256','scan_sha256'):
   if key in record and record[key]!=page['scan_sha256']:raise ValueError('Scan declaration source SHA differs')
  if 'text_sha256' in record and record['text_sha256']!=page['text_sha256']:raise ValueError('Scan declaration text SHA differs')
  if digest(repository_file('skills/read-xuexiguan/'+page['scan_path']).read_bytes())!=page['scan_sha256']:
   raise ValueError('Preserved scan bytes differ')
 for record,figure in zip(visual,figures):
  if record.get('actually_viewed') is not True or not record.get('observation','').strip():raise ValueError('Actual figure declaration missing')
  for key in ('sha256','source_sha256'):
   if key in record and record[key]!=figure['sha256']:raise ValueError('Figure declaration source SHA differs')
  if digest(repository_file('skills/read-xuexiguan/'+figure['path']).read_bytes())!=figure['sha256']:
   raise ValueError('Preserved figure bytes differ')
 return {p['pdf_page'] for p in pages},{f['id'] for f in figures}
def review_binding(review,e,uid,source_sha,sources):
 """Bind the review to its preserved source record without rebasing history.

 Legacy reviews refer to earlier compiled evidence with several hash schemas.
 Those hashes remain historical. The original review bytes and original reading
 bytes are verified separately; a later compiled file must not replace either.
 """
 if review.get('unit_id')!=uid or review.get('reviewer_is_independent') is not True:raise ValueError('Independent review unit or declaration differs')
 reader,reviewer=identity(e.get('attempt_identity')),identity(review.get('reviewer_identity'))
 if not reader or not reviewer or reader==reviewer:raise ValueError('Declared reviewer missing or is the reader')
 if not review.get('method','').strip():raise ValueError('Review method missing')
 source=repository_file(review.get('source_review_path'))
 if digest(source.read_bytes())!=review.get('source_review_sha256'):raise ValueError('Preserved review SHA differs')
 expected=load(source)
 expected.update(source_review_path=review['source_review_path'],source_review_sha256=review['source_review_sha256'])
 if review!=expected:raise ValueError('Compiled review differs from preserved review snapshot')
 if review!=load(AUDIT/'reviews'/f'{uid}.json'):raise ValueError('Compiled review differs from selected independent review')
 for key in ('source_sha256','source_unit_sha256'):
  if key in review and review[key]!=source_sha:raise ValueError('Review source unit SHA differs')
 for item in review.get('reviewed_files',[]):
  if isinstance(item,dict) and item.get('path')==f'skills/read-xuexiguan/references/units/{uid}.md' and item.get('sha256')!=source_sha:
   raise ValueError('Located review source unit SHA differs')
 for finding in review.get('source_support_findings',[]):
  citations(finding.get('source_citations'),sources,finding.get('segment_id'))
def pointer(data,path):
 if not path.startswith('/'):raise ValueError('Answer pointer must be explicit')
 for part in path[1:].split('/'):
  key=part.replace('~1','/').replace('~0','~')
  data=data[int(key)] if isinstance(data,list) else data[key]
 return data
def accepted_answer(case,uid):
 """Check the preserved actual response, not a grader's copied assertion."""
 ref=case.get('answer_file');path=(ROOT/ref).resolve() if ref else None
 if not path or ROOT not in path.parents or not path.is_file():raise ValueError('Answer file missing or outside repository')
 if case.get('answer_file_sha256')!=digest(path.read_bytes()):raise ValueError('Answer snapshot SHA differs')
 original=load(path);answer=pointer(original,case.get('answer_pointer',''))
 if not isinstance(answer,dict) or answer.get('unit_id')!=uid:raise ValueError('Answer pointer points to another source unit')
 if answer.get('answer',answer.get('fullanswer'))!=case['answer_before_feedback']:raise ValueError('Graded response differs from frozen original')
 if answer.get('unseen_before_answer') is not True:raise ValueError('Original response was not recorded as unseen before feedback')
 grader=case.get('grader_identity','');answerer=original.get('answerer_identity',original.get('respondent_identity','')) if isinstance(original,dict) else ''
 if not grader or (answerer and grader.rsplit('/',1)[-1]==answerer.rsplit('/',1)[-1]):raise ValueError('Independent grader identity missing or self grading')
 skill_ref=case.get('answer_skill_path');skill_path=(SKILL/skill_ref).resolve() if skill_ref else None
 if not skill_path or SKILL not in skill_path.parents or not skill_path.is_file() or skill_path.read_bytes()!=path.read_bytes():raise ValueError('Skill does not preserve the exact answer snapshot')
 if not case.get('feedback','').strip():raise ValueError('Actual case feedback missing')
 return answer.get('source_question_id') or case.get('source_question_id') or answer.get('id') or case.get('id')
def verify(require_complete=False):
 c=load(SKILL/'references/catalog.json');index=load(SKILL/'references/study-index.json');errors=[];units=0;segments=0;reviewed=0;cases=0;reviewed_segments=0;verified_scans=set();verified_figures=set();review_snapshots=0
 sources={s['id']:s for s in c['segments']}
 for u in c['units']:
  uid=u['id'];file=SKILL/f'references/study-data/{uid}.json'
  if not file.exists():
   if require_complete:errors.append('Missing actual study '+uid)
   continue
  data=load(file);e=load(SKILL/f'references/study-evidence/{uid}.json');original=(SKILL/u['text_path']).read_bytes();rows=data['segments'];source_rows=[s for s in c['segments'] if s['unit_id']==uid]
  if [r['segment_id'] for r in rows]!=[r['id'] for r in source_rows]:errors.append('Source order/coverage changed '+uid)
  if ''.join(r['original_text'] for r in rows).encode('utf8')!=original:errors.append('Original bytes changed '+uid)
  if data['original_unit_sha256']!=digest(original):errors.append('Original unit SHA mismatch '+uid)
  try:
   scans,figures=reading_evidence(e,u,rows,source_rows,c,digest(original))
   verified_scans.update(scans);verified_figures.update(figures)
  except (ValueError,KeyError,TypeError,AttributeError,OSError) as exc:errors.append('Reading evidence '+uid+': '+str(exc))
  rendered=(SKILL/f'references/study/{uid}.md').read_bytes().decode('utf8');cursor=0
  for row in rows:
   if row['source_sha256']!=digest(row['original_text'].encode('utf8')):errors.append('Original segment SHA mismatch '+row['segment_id'])
   pos=rendered.find('【书籍原文 · 完整原段】\n\n'+row['original_text'],cursor)
   if pos<0:errors.append('Rendered source missing/order changed '+row['segment_id']);continue
   end=pos+len('【书籍原文 · 完整原段】\n\n'+row['original_text']);ann=rendered.find('【本轮带读 · 新增解释】\n\n'+row['explanation'],end)
   if ann<0:errors.append('Labeled interpretation missing '+row['segment_id'])
   cursor=end
  old=(SKILL/u['annotation_path']).read_bytes().decode('utf8')
  if old not in rendered:errors.append('Prior editor annotation missing '+uid)
  review=e.get('independent_review',{});findings=review.get('source_support_findings',[])
  if review.get('result')=='supported':
   try:review_binding(review,e,uid,digest(original),sources);review_snapshots+=1
   except (ValueError,KeyError,TypeError,AttributeError,OSError) as exc:errors.append('Review provenance '+uid+': '+str(exc))
   if review.get('reviewer_is_independent') is not True or not review.get('reviewer_identity'):errors.append('Reviewer identity missing '+uid)
   ids={f.get('segment_id') for f in findings if isinstance(f,dict)}
   if ids!=set(s['id'] for s in source_rows):errors.append('Independent segment review coverage incomplete '+uid)
   if len(findings)!=len(source_rows) or any(f.get('supported') is not True or not f.get('finding','').strip() or not f.get('source_citations') for f in findings):errors.append('Independent source findings unsupported or missing '+uid)
   recon=review.get('chapter_reconstruction_findings',[])
   if {f.get('field') for f in recon}!=set(FIELDS) or any(f.get('supported') is not True or not f.get('finding','').strip() for f in recon):errors.append('Nine independent chapter findings incomplete '+uid)
   if review.get('missing_or_distorted_content'):errors.append('Unresolved review findings '+uid)
   reviewed+=1;reviewed_segments+=len(ids)
  elif require_complete:errors.append('Independent review incomplete '+uid)
  held=e.get('held_out_validation',[])
  accepted=[];seen=set()
  for case in held:
   if case.get('unseen_before_answer') is not True or not case.get('answer_before_feedback') or not case.get('source_citations') or case.get('review_result')!='supported':
    continue
   try:
    citations(case.get('source_citations'),sources)
    case_identity=accepted_answer(case,uid)
   except (ValueError,KeyError,TypeError,IndexError,OSError) as exc:errors.append('Held-out provenance '+uid+': '+str(exc));continue
   if not case_identity:errors.append('Held-out question identity missing '+uid);continue
   if case_identity in seen:continue
   seen.add(case_identity);accepted.append(case)
  if require_complete and len(accepted)<2:errors.append('Fewer than two accepted fresh cases '+uid)
  cases+=len(accepted);units+=1;segments+=len(rows)
 if index.get('scan_pages_actually_viewed')!=len(verified_scans) or index.get('original_figures_actually_viewed')!=len(verified_figures):errors.append('Study index visual totals differ from source-bound declarations')
 if require_complete and (units!=37 or segments!=1055 or reviewed_segments!=1055 or len(verified_scans)!=350 or len(verified_figures)!=83 or review_snapshots!=37):errors.append('Full-book coverage incomplete')
 result={'schema':'actual-book-acceptance/1','complete_required':require_complete,'source_units':units,'source_paragraphs':segments,'independently_reviewed_units':reviewed,'independently_reviewed_paragraphs':reviewed_segments,'verified_review_snapshots':review_snapshots,'accepted_unseen_cases':cases,'scan_pages_actually_viewed':len(verified_scans),'original_figures_actually_viewed':len(verified_figures),'visual_counts_recomputed_from_evidence':True,'errors':errors,'passed':not errors,'semantic_truth_certified':False,'boundary':'Finite source-bound reading declarations, preserved independent review snapshots and held-out applications. Hashes and declared identities cannot prove actual visual inspection, real-world independence, semantic truth or future performance. Legacy reviewed-file hashes retain their historical snapshot identity.'}
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--require-complete',action='store_true');p.add_argument('--report');a=p.parse_args();r=verify(a.require_complete)
 if a.report:Path(a.report).write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(0 if r['passed'] else 1)
