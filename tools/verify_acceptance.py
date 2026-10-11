#!/usr/bin/env python3
"""Verify full-source coverage and recorded independent acceptance; not semantic proof."""
from pathlib import Path
import argparse,hashlib,json
ROOT=Path(__file__).resolve().parents[1];SKILL=ROOT/'skills/read-xuexiguan';AUDIT=ROOT/'docs/acceptance/2026-10-10'
def load(p):return json.loads(p.read_bytes())
def digest(b):return hashlib.sha256(b).hexdigest()
FIELDS=['chapter_question','definitions_and_distinctions','argument_in_source_order','examples_and_analogies','figures_and_tables','conditions_and_limits','links_to_previous_and_next','author_editor_new_separation','unresolved_questions']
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
 c=load(SKILL/'references/catalog.json');index=load(SKILL/'references/study-index.json');errors=[];units=0;segments=0;reviewed=0;cases=0;reviewed_segments=0
 for u in c['units']:
  uid=u['id'];file=SKILL/f'references/study-data/{uid}.json'
  if not file.exists():
   if require_complete:errors.append('Missing actual study '+uid)
   continue
  data=load(file);e=load(SKILL/f'references/study-evidence/{uid}.json');original=(SKILL/u['text_path']).read_bytes();rows=data['segments'];source_rows=[s for s in c['segments'] if s['unit_id']==uid]
  if [r['segment_id'] for r in rows]!=[r['id'] for r in source_rows]:errors.append('Source order/coverage changed '+uid)
  if ''.join(r['original_text'] for r in rows).encode('utf8')!=original:errors.append('Original bytes changed '+uid)
  if data['original_unit_sha256']!=digest(original):errors.append('Original unit SHA mismatch '+uid)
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
   try:identity=accepted_answer(case,uid)
   except (ValueError,KeyError,TypeError,IndexError,OSError) as exc:errors.append('Held-out provenance '+uid+': '+str(exc));continue
   if not identity:errors.append('Held-out question identity missing '+uid);continue
   if identity in seen:continue
   seen.add(identity);accepted.append(case)
  if require_complete and len(accepted)<2:errors.append('Fewer than two accepted fresh cases '+uid)
  cases+=len(accepted);units+=1;segments+=len(rows)
 if require_complete and (units!=37 or segments!=1055 or reviewed_segments!=1055 or index['scan_pages_actually_viewed']!=350 or index['original_figures_actually_viewed']!=83):errors.append('Full-book coverage incomplete')
 result={'schema':'actual-book-acceptance/1','complete_required':require_complete,'source_units':units,'source_paragraphs':segments,'independently_reviewed_units':reviewed,'independently_reviewed_paragraphs':reviewed_segments,'accepted_unseen_cases':cases,'scan_pages_actually_viewed':index['scan_pages_actually_viewed'],'original_figures_actually_viewed':index['original_figures_actually_viewed'],'errors':errors,'passed':not errors,'semantic_truth_certified':False,'boundary':'Finite documented reading, independent review and held-out applications. No unconditional author-intent or future-performance guarantee.'}
 return result
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--require-complete',action='store_true');p.add_argument('--report');a=p.parse_args();r=verify(a.require_complete)
 if a.report:Path(a.report).write_text(json.dumps(r,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
 print(json.dumps(r,ensure_ascii=False,indent=2));raise SystemExit(0 if r['passed'] else 1)
