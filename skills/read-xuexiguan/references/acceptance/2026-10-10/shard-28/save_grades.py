from pathlib import Path
from datetime import datetime, timezone
import json, hashlib, os
ROOT=Path.cwd()
IDENTITY='/root/final_cases_2'
AUDIT=ROOT/'docs/acceptance/2026-10-10'
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def save_grade(uid, decisions, keyfile, figures=(), scans=(), extra_sources=()):
 cases=[]
 for cid, result, feedback, citations in decisions:
  fp=AUDIT/'answers/frozen'/f'{cid}.json'; f=json.loads(fp.read_bytes()); ap=ROOT/f['answer_file']; raw=ap.read_bytes(); actual=hashlib.sha256(raw).hexdigest(); assert actual==f['answer_file_sha256']
  snapshot=json.loads(raw); response=snapshot
  for part in f['answer_pointer'].strip('/').split('/'):
   k=part.replace('~1','/').replace('~0','~');response=response[int(k)] if isinstance(response,list) else response[k]
  assert response==f['answer'] and response['unit_id']==uid and response['id']==cid
  answer=response.get('answer',response.get('fullanswer')); assert isinstance(answer,str) and response['unseen_before_answer'] is True
  answerer=snapshot.get('answerer_identity',snapshot.get('respondent_identity','')) if isinstance(snapshot,dict) else ''
  assert not answerer or answerer.rsplit('/',1)[-1]!=IDENTITY.rsplit('/',1)[-1]
  skpath='references/acceptance/2026-10-10/answer-snapshots/'+actual+'.json'
  assert (ROOT/'skills/read-xuexiguan'/skpath).read_bytes()==raw
  cases.append({'id':cid,'unit_id':uid,'unseen_before_answer':True,'answer_before_feedback':answer,'answer_response':response,'answer_file':f['answer_file'],'answer_file_sha256':actual,'answer_pointer':f['answer_pointer'],'answer_skill_path':skpath,'frozen_answer_record':str(fp.relative_to(ROOT)),'source_submission_file':f['source_submission_file'],'answerer_identity':answerer,'source_citations':citations,'answer_source_citations_preserved':response.get('source_citations',[]),'figures_actually_checked':list(figures),'scan_pages_actually_checked':list(scans),'review_result':result,'grader_identity':IDENTITY,'grader_is_independent_of_answerer':True,'graded_at_utc':datetime.now(timezone.utc).isoformat(),'feedback':feedback,'method':'先实际打开frozen所指原回答快照，核完整文件SHA-256并解析原JSON pointer；后完整读取该单位作者原文及列明补充原段、实际查看列明原图/扫描；最后才打开对应blind-key，并按具体问题逐案独立判断。冻结答案原封保留，失败不覆盖；有限情境验收不证明全部作者本意或今后一切应用。','blind_key_file':keyfile,'blind_key_file_sha256':sha(ROOT/keyfile),'source_unit_sha256':sha(ROOT/'skills/read-xuexiguan/references/units'/f'{uid}.md'),'additional_original_segments_actually_read':list(extra_sources),'semantic_truth_certified':False})
 out=AUDIT/'graded-answers'/f'{uid}.json';assert not out.exists(),f'already exists {out}'
 obj={'schema':'held-out-answers-graded/1','unit_id':uid,'grader_identity':IDENTITY,'cases':cases,'semantic_truth_certified':False}
 tmp=out.with_suffix('.json.tmp');tmp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n');os.replace(tmp,out)
 print(out.relative_to(ROOT),sha(out),[c['review_result'] for c in cases])
