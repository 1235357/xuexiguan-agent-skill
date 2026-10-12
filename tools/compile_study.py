#!/usr/bin/env python3
"""Compose complete exact originals with traceable new paragraph interpretations."""
from pathlib import Path
import argparse,hashlib,json
ROOT=Path(__file__).resolve().parents[1]
SKILL=ROOT/'skills/read-xuexiguan'
AUDIT=ROOT/'docs/acceptance/2026-10-10'
FIELDS=['chapter_question','definitions_and_distinctions','argument_in_source_order','examples_and_analogies','figures_and_tables','conditions_and_limits','links_to_previous_and_next','author_editor_new_separation','unresolved_questions']
def load(p):return json.loads(p.read_bytes().decode('utf8'))
def save(p,s):
 p.parent.mkdir(parents=True,exist_ok=True);temp=p.with_suffix(p.suffix+'.tmp');temp.write_bytes(s.encode('utf8'));temp.replace(p)
def actual(e,u,segments,figures,sha):
 scans={r['pdf_page'] for r in e.get('scan_checks',[]) if r.get('actually_viewed') is True}
 return e['source_sha256']==sha and [r['segment_id'] for r in e['segment_checks']]==[s['id'] for s in segments] and all(r.get('explanation','').strip() and r.get('source_citations') for r in e['segment_checks']) and all(e['source_reconstruction'].get(k,'').strip() for k in FIELDS) and scans==set(range(u['pdf_start'],u['pdf_end']+1)) and len(e['visual_checks'])==len(figures) and all(r.get('actually_viewed') and r.get('observation','').strip() for r in e['visual_checks'])
def derive_reviewed_segment_status(evidence,segment_ids,review_file,review_sha256):
 """Overlay the latest complete peer findings; preserve the initial raw status."""
 review=evidence.get('independent_review',{});findings=review.get('source_support_findings',[])
 rows=evidence.get('segment_checks',[])
 reader=evidence.get('attempt_identity','').split(';',1)[0].strip()
 reviewer=review.get('reviewer_identity','').split(';',1)[0].strip()
 if (review.get('result')!='supported' or review.get('reviewer_is_independent') is not True or
     not reader or not reviewer or reader==reviewer or review.get('missing_or_distorted_content')):return 0
 if (len(findings)!=len(segment_ids) or not all(isinstance(f,dict) for f in findings) or
     {f.get('segment_id') for f in findings}!=set(segment_ids) or
     [r.get('segment_id') for r in rows]!=segment_ids):return 0
 if any(f.get('supported') is not True or not f.get('finding','').strip() or
        not isinstance(f.get('source_citations'),list) or f['segment_id'] not in f['source_citations'] for f in findings):return 0
 if review.get('source_unit_sha256')!=evidence['source_sha256']:return 0
 provenance={'review_file':review_file,'review_file_sha256':review_sha256,'reviewer_identity':review['reviewer_identity']}
 for field in ('source_review_path','source_review_sha256'):
  if field in review:provenance[field]=review[field]
 changed=0
 for row in rows:
  if row.get('status')=='supported':continue
  row['initial_reading_status']=row['status'];row['status']='supported'
  row['status_derived_from_independent_review']=dict(provenance);changed+=1
 return changed
def compile(require_complete=False):
 from sync_acceptance import sync
 sync()
 c=load(SKILL/'references/catalog.json');entries=[];pending=[];pages={};paragraphs=0;figures_count=0
 for u in c['units']:
  uid=u['id'];segments=[s for s in c['segments'] if s['unit_id']==uid];figures=[f for f in c['figures'] if f['unit_id']==uid];original=(SKILL/u['text_path']).read_bytes().decode('utf8');sha=hashlib.sha256(original.encode()).hexdigest();candidates=[]
  for p in AUDIT.glob(f'shard-*/chapter-{uid}-evidence.json'):
   e=load(p)
   if actual(e,u,segments,figures,sha):candidates.append((p,e))
  if not candidates:pending.append(uid);continue
  if len(candidates)!=1:raise ValueError(f'Duplicate complete evidence for {uid}')
  p,e=candidates[0];source_evidence_sha=hashlib.sha256(p.read_bytes()).hexdigest()
  review=AUDIT/'reviews'/f'{uid}.json'
  if review.exists():e['independent_review']=load(review)
  graded=AUDIT/'graded-answers'/f'{uid}.json'
  if graded.exists():e['held_out_validation']=load(graded)['cases']
  corrections=AUDIT/'corrections'/f'{uid}.json'
  if corrections.exists():
   fixes=load(corrections)
   for r in e['segment_checks']:
    if r['segment_id'] in fixes.get('segments',{}):r.update(fixes['segments'][r['segment_id']])
   e['source_reconstruction'].update(fixes.get('source_reconstruction',{}))
   scan_fixes=fixes.get('scan_checks',{})
   if set(scan_fixes)-{str(s['pdf_page']) for s in e.get('scan_checks',[])}:raise ValueError('Scan correction has no actual source page: '+uid)
   for scan in e.get('scan_checks',[]):
    patch=scan_fixes.get(str(scan['pdf_page']),{})
    if set(patch)-{'observation','uncertainties'}:raise ValueError('Scan correction cannot alter viewing or source identity: '+uid)
    scan.update(patch)
   e['correction_layer']=str(corrections.relative_to(ROOT))
  if review.exists():
   derive_reviewed_segment_status(e,[s['id'] for s in segments],str(review.relative_to(ROOT)),hashlib.sha256(review.read_bytes()).hexdigest())
  chunks=[original[s['start_char']:s['end_char']] for s in segments]
  if ''.join(chunks)!=original:raise ValueError('Source span gap: '+uid)
  note=f'# {u["title"]}：完整原文与逐段带读\n\n来源：《学习观》，PDF {u["pdf_start"]}–{u["pdf_end"]}。以下原段文字及顺序完整保留；本轮解释明确标识，扫描优先，疑点不改原件。\n\n';data=[]
  for s,r,chunk in zip(segments,e['segment_checks'],chunks):
   loc=f'PDF {s["pdf_page"]}–{s["pdf_end"]}';note+=f'## {s["id"]} · {loc}\n\n【书籍原文 · 完整原段】\n\n'+chunk+'\n\n【本轮带读 · 新增解释】\n\n'+r['explanation']+'\n\n来源：'+', '.join(r['source_citations'])+'。\n\n'
   data.append({'segment_id':s['id'],'original_text':chunk,'source_sha256':hashlib.sha256(chunk.encode()).hexdigest(),'explanation':r['explanation'],'source_citations':r['source_citations']})
  note+='## 整章脉络、前后联系与限定\n\n'
  for k in FIELDS:note+=f'### {k}\n\n【本轮重构】{e["source_reconstruction"][k]}\n\n'
  note+='## 前阶段编者批注（完整保留）\n\n【前阶段编者原创 · 非作者原注】\n\n'+(SKILL/u['annotation_path']).read_bytes().decode('utf8')+'\n'
  save(SKILL/f'references/study/{uid}.md',note);save(SKILL/f'references/study-data/{uid}.json',json.dumps({'schema':'exact-source-study/1','unit_id':uid,'original_unit_sha256':sha,'segments':data},ensure_ascii=False,indent=2)+'\n')
  e['semantic_truth_certified']=False;e['source_reading_evidence_sha256']=source_evidence_sha;save(SKILL/f'references/study-evidence/{uid}.json',json.dumps(e,ensure_ascii=False,indent=2)+'\n')
  accepted=[v for v in e['held_out_validation'] if v.get('unseen_before_answer') is True and v.get('answer_before_feedback') and v.get('source_citations') and v.get('review_result')=='supported']
  entries.append({'unit_id':uid,'path':f'references/study/{uid}.md','data_path':f'references/study-data/{uid}.json','evidence_path':f'references/study-evidence/{uid}.json','segments':len(data),'scans':u['pdf_end']-u['pdf_start']+1,'figures':len(figures),'independent_review':e['independent_review']['result'],'held_out_cases':len(accepted),'planned_held_out_cases':len(e['held_out_validation']),'semantic_truth_certified':False});paragraphs+=len(data);figures_count+=len(figures)
  for page in c['pages']:
   if page['unit_id']==uid:pages[str(page['pdf_page'])]={'text_read_sha256':page['text_sha256'],'scan_viewed_sha256':page['scan_sha256']}
 report={'schema':'book-study-index/1','units':entries,'completed_units':len(entries),'pending_units':pending,'paragraphs_explained':paragraphs,'scan_pages_actually_viewed':len(pages),'original_figures_actually_viewed':figures_count,'semantic_truth_certified':False,'boundary':'Actual activity and source-based interpretation. Peer reviews and held-out tests are separate finite evidence, not certification of all possible author intent.'}
 save(SKILL/'references/study-index.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n');save(SKILL/'references/actual-reading-ledger.json',json.dumps({'schema':'xuexiguan-reading-ledger/1','pages':pages,'notes':['Merged only completed actual per-unit source reading and scan viewing evidence; not a mastery certificate.']},ensure_ascii=False,indent=2)+'\n')
 if require_complete and (pending or paragraphs!=1055 or len(pages)!=350 or figures_count!=83):raise ValueError('Actual reading incomplete: '+str(pending))
 for src in AUDIT.rglob('*'):
  if not src.is_file() or '__pycache__' in src.parts or src.suffix in ['.pyc','.tmp','.partial']:continue
  destination=SKILL/'references/acceptance/2026-10-10'/src.relative_to(AUDIT)
  destination.parent.mkdir(parents=True,exist_ok=True);temp=destination.with_suffix(destination.suffix+'.tmp');temp.write_bytes(src.read_bytes());temp.replace(destination)
 return report
if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--require-complete',action='store_true');a=p.parse_args();r=compile(a.require_complete);print(json.dumps({k:v for k,v in r.items() if k!='units'},ensure_ascii=False,indent=2))
