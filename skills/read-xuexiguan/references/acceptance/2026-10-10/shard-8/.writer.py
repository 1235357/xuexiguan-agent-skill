import json, os, subprocess, sys
from pathlib import Path
BASE=Path('/workspace/scratch/c233b54e0430/output/xuexiguan-agent-skill')
SK=BASE/'skills/read-xuexiguan'
OUT=BASE/'docs/acceptance/2026-10-10/shard-8'
def atomic(path,text):
 temp=path.with_name('.'+path.name+'.tmp')
 with temp.open('w',encoding='utf-8') as f:
  f.write(text); f.flush(); os.fsync(f.fileno())
 os.replace(temp,path)
def jwrite(path,x): atomic(path,json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def call(*args): return subprocess.check_output(['python',*args],cwd=SK,text=True)
def save(d):
 u=d['unit_id']; p=json.loads(call('scripts/understanding.py','packet',u,'--json'))
 tmp=OUT/f'.chapter-{u}-template.tmp'
 if tmp.exists(): tmp.unlink()
 call('scripts/understanding.py','template',u,'--output',str(tmp))
 e=json.loads(tmp.read_text()); tmp.unlink()
 assert len(d['explanations'])==len(e['segment_checks'])
 e['attempt_identity']='read_remaining_b / 2026-10-10 / 实际原文及扫描阅读后本轮带读'
 e['source_reconstruction']=d['reconstruction']
 for row,b,ex in zip(e['segment_checks'],p['source_blocks'],d['explanations']):
  row['explanation']='【本轮带读】'+ex
  row['source_citations']=[b['source']['id']]
  row['source_location']={'pdf_start':b['source']['pdf_page'],'pdf_end':b['source']['pdf_end'],'book_start':b['source']['pdf_page']-6,'book_end':b['source']['pdf_end']-6,'path':b['source']['unit_text_path']}
  row['status']='supported'
 for row,f,obs in zip(e['visual_checks'],p['original_figures'],d['figures']):
  row.update(actually_viewed=True,observation=obs,source_path=f['path'],pdf_page=f['pdf_page'])
 assert len(d['figures'])==len(p['original_figures'])
 assert len(d['scans'])==len(p['scan_pages'])
 e['scan_checks']=[{'pdf_page':s['pdf_page'],'book_page':s['pdf_page']-6,'actually_viewed':True,'source_path':s['absolute_path'],'observation':obs,'uncertainties':[]} for s,obs in zip(p['scan_pages'],d['scans'])]
 e['held_out_validation']=[{'question_id':q['question_id'],'status':'pending','answer_before_feedback':None,'result':'pending'} for q in d['questions']]
 e['independent_review'].update(result='pending',method='待跨组复核；本文件只有本轮读取者的来源支持判断，不构成独立评审。')
 e['semantic_truth_certified']=False
 e['annotation_read']={'source':'references/annotations/'+u+'.md','full_text_read':True,'note':d['annotation_note']}
 e['prior_definition_reads']=d.get('prior_reads',[])
 jwrite(OUT/f'chapter-{u}-evidence.json',e)
 lines=[f'# 第{u}章：{p["route"]["title"]} — 本轮带读','', '【本轮带读】以下均为本轮新增解释；作者原文、前阶段编者批注、官网框架分别保留来源身份。独立复核与盲答仍为 pending，semantic_truth_certified=false。','']
 for b,ex in zip(p['source_blocks'],d['explanations']):
  s=b['source']; ps=str(s['pdf_page']) if s['pdf_page']==s['pdf_end'] else f'{s["pdf_page"]}–{s["pdf_end"]}'; bs=str(s['pdf_page']-6) if s['pdf_page']==s['pdf_end'] else f'{s["pdf_page"]-6}–{s["pdf_end"]-6}'
  lines += [f'## {s["id"]} · {s["title"]} · PDF {ps} / 书页 {bs}', '', '【本轮带读】'+ex,'',f'来源：作者正文 {s["id"]}，`{s["unit_text_path"]}`。','']
 lines += ['## 九项章节重构','']
 for k,v in d['reconstruction'].items(): lines += [f'### {k}','', '【本轮带读】'+v,'']
 lines+=['## 旧编者批注已读','', d['annotation_note'],'','## 扫描与原图观察','']
 for s,obs in zip(p['scan_pages'],d['scans']): lines += [f'- PDF {s["pdf_page"]} / 书页 {s["pdf_page"]-6}：{obs}']
 lines+=['']
 for f,obs in zip(p['original_figures'],d['figures']): lines += [f'- 原图 {", ".join(f["labels"])}（PDF {f["pdf_page"]}）：{obs}']
 atomic(OUT/f'chapter-{u}-study.md','\n'.join(lines)+'\n')
 for fn,key,rows in [('blind-questions.json','questions',d['questions']),('blind-key.json','criteria',d['keys'])]:
  path=OUT/fn; content=json.loads(path.read_text()) if path.exists() else {'schema':'xuexiguan-'+fn[:-5]+'/1',key:[],'status':'pending'}
  content[key]=[r for r in content[key] if r['unit_id']!=u]+rows
  jwrite(path,content)
 path=OUT/'reading-ledger.json'; tmp=OUT/'.reading-ledger.tmp'
 if path.exists(): atomic(tmp,path.read_text())
 else: call('scripts/reading_ledger.py','init','--file',str(tmp))
 pages=p['route']['pdf_pages']; note=f'单元{u}全部原段及完整旧编者批注已读；{len(pages)}张扫描页、{len(p["original_figures"])}张原图均通过view_image实际打开；具体观察见chapter-{u}-evidence.json。'
 call('scripts/reading_ledger.py','mark','--file',str(tmp),'--pages',f'{pages[0]}-{pages[-1]}','--text-read','--scan-viewed','--note',note)
 os.replace(tmp,path)
 notes=OUT/'review-notes.md'; old=notes.read_text() if notes.exists() else '# 本轮实际发现与待复核事项\n\n所有条目为本轮派生记录，不修改作者原件；未独立核验的学科或历史陈述仍归作者。\n'
 atomic(notes,old+'\n## 单元'+u+'\n\n'+d['review_notes']+'\n')
 result=json.loads(call('scripts/understanding.py','check-evidence',str(OUT/f'chapter-{u}-evidence.json')))
 print(json.dumps({'unit_id':u,'segments':len(p['source_blocks']),'scans':len(p['scan_pages']),'figures':len(p['original_figures']),'questions':len(d['questions']),'check':result},ensure_ascii=False))
if __name__=='__main__': save(json.load(sys.stdin))
