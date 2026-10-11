#!/usr/bin/env python3
"""Collect independent review records and freeze actual answers before feedback."""
from pathlib import Path
import hashlib,json
ROOT=Path(__file__).resolve().parents[1];AUDIT=ROOT/'docs/acceptance/2026-10-10'
def save(p,data):
 p.parent.mkdir(parents=True,exist_ok=True);temp=p.with_suffix(p.suffix+'.tmp');temp.write_bytes(data);temp.replace(p)
def sync():
 reviews=answers=0
 for src in sorted(AUDIT.glob('shard-*/reviews/*.json')):
  d=json.loads(src.read_bytes());d['source_review_path']=str(src.relative_to(ROOT));d['source_review_sha256']=hashlib.sha256(src.read_bytes()).hexdigest()
  dst=AUDIT/'reviews'/src.name
  save(dst,(json.dumps(d,ensure_ascii=False,indent=2)+'\n').encode());reviews+=1
 candidates=list(AUDIT.glob('shard-*/answers/by-*.json'))+list((AUDIT/'answers').glob('by-*.json'))
 for src in sorted(candidates):
  raw=src.read_bytes();sha=hashlib.sha256(raw).hexdigest();d=json.loads(raw);rows=d if isinstance(d,list) else d.get('answers',[])
  if not rows:continue
  snapshot=AUDIT/'answer-snapshots'/f'{sha}.json'
  if not snapshot.exists():save(snapshot,raw)
  for i,answer in enumerate(rows):
   aid=answer.get('id') or answer.get('question_id');uid=answer.get('unit_id')
   if not aid or not uid or not answer.get('answer'):continue
   if not all(ch.isalnum() or ch in '-_' for ch in aid):raise ValueError('Unsafe answer identity')
   dst=AUDIT/'answers/frozen'/f'{aid}.json'
   frozen={'schema':'actual-answer-before-feedback/1','id':aid,'unit_id':uid,'answer':answer,'answer_file':str(snapshot.relative_to(ROOT)),'answer_file_sha256':sha,'answer_pointer':f'/answers/{i}' if isinstance(d,dict) else f'/{i}','source_submission_file':str(src.relative_to(ROOT))}
   if dst.exists():
    old=json.loads(dst.read_bytes())
    if old['answer']!=answer:raise ValueError('A frozen pre-feedback answer changed: '+aid)
   else:save(dst,(json.dumps(frozen,ensure_ascii=False,indent=2)+'\n').encode());answers+=1
 return {'independent_review_files_collected':reviews,'new_answers_frozen':answers}
if __name__=='__main__':print(json.dumps(sync(),ensure_ascii=False))
