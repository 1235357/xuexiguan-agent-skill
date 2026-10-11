from review_io import ROOT,atomic,IDENTITY
import json,hashlib,datetime

def save_grade(uid,decisions,keyfile,source_figures=(),scan_pages=()):
 cases=[]
 for cid,result,feedback,citations in decisions:
  fp=ROOT/'docs/acceptance/2026-10-10/answers/frozen'/f'{cid}.json'; frozen=json.loads(fp.read_text())
  ap=ROOT/frozen['answer_file'];raw=ap.read_bytes(); sha=hashlib.sha256(raw).hexdigest();assert sha==frozen['answer_file_sha256']
  response=json.loads(raw)
  for key in frozen['answer_pointer'].strip('/').split('/'):
   k=key.replace('~1','/').replace('~0','~'); response=response[int(k)] if isinstance(response,list) else response[k]
  assert response['id']==cid and response['unit_id']==uid
  answer=response.get('answer',response.get('fullanswer'));assert isinstance(answer,str)
  assert response.get('unseen_before_answer') is True
  assert answer==frozen['answer'].get('answer',frozen['answer'].get('fullanswer'))
  case={'id':cid,'unit_id':uid,'unseen_before_answer':True,'answer_before_feedback':answer,'answer_response':response,'answer_file':frozen['answer_file'],'answer_file_sha256':sha,'answer_pointer':frozen['answer_pointer'],'answer_skill_path':'references/acceptance/2026-10-10/answer-snapshots/'+sha+'.json','frozen_answer_record':str(fp.relative_to(ROOT)),'source_submission_file':frozen['source_submission_file'],'source_citations':citations,'answer_source_citations_preserved':response['source_citations'],'figures_actually_checked':list(source_figures),'scan_pages_actually_checked':list(scan_pages),'review_result':result,'grader_identity':IDENTITY,'grader_is_independent_of_answerer':True,'graded_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'feedback':feedback,'method':'先从frozen指定快照读取真实原回答，核SHA-256并解析JSON pointer；随后实际读完整相关作者原章并查看列示原图/扫描，再读对应blind-key独立逐案判断。保留原答案与失败结果；所验是该新情境中的有限来源一致应用，不代表全部作者本意。','blind_key_file':keyfile,'blind_key_file_sha256':hashlib.sha256((ROOT/keyfile).read_bytes()).hexdigest(),'source_unit_sha256':hashlib.sha256((ROOT/'skills/read-xuexiguan/references/units'/f'{uid}.md').read_bytes()).hexdigest(),'semantic_truth_certified':False}
  cases.append(case)
 obj={'schema':'held-out-answers-graded/1','unit_id':uid,'grader_identity':IDENTITY,'cases':cases,'semantic_truth_certified':False}
 p=ROOT/'docs/acceptance/2026-10-10/graded-answers'/f'{uid}.json';assert not p.exists(),f'already exists: {p}'
 atomic(p,obj);print(str(p.relative_to(ROOT)),len(cases),[c['review_result'] for c in cases])
