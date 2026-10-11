import json,os,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[4]
OUT=Path(__file__).resolve().parent
S=ROOT/'skills/read-xuexiguan/scripts'
LABELS={'chapter_question':'本章问题','definitions_and_distinctions':'定义与区分','argument_in_source_order':'原序论证','examples_and_analogies':'例子与类比','figures_and_tables':'图表关系','conditions_and_limits':'条件与边界','links_to_previous_and_next':'前后章联系','author_editor_new_separation':'来源分层','unresolved_questions':'待复核事项'}
def atomic(path,text):
 tmp=path.with_name(path.name+'.tmp')
 with tmp.open('w',encoding='utf-8') as f:f.write(text);f.flush();os.fsync(f.fileno())
 os.replace(tmp,path)
def write_unit(u,explanations,reconstruction,scans,visuals,questions,keys,issues,supplemental=None):
 p=json.loads(subprocess.check_output(['python',str(S/'understanding.py'),'packet',u,'--json'],cwd=ROOT))
 target=OUT/f'chapter-{u}-evidence.json'; tmp=OUT/f'chapter-{u}-template.json.tmp'
 if tmp.exists():tmp.unlink()
 subprocess.run(['python',str(S/'understanding.py'),'template',u,'--output',str(tmp)],check=True,capture_output=True,cwd=ROOT)
 e=json.loads(tmp.read_text());tmp.unlink()
 assert len(explanations)==len(p['source_blocks'])
 e['attempt_identity']='read_remaining_e / 本轮带读 / 2026-10-10'
 for row,text in zip(e['segment_checks'],explanations):
  row.update(explanation='【本轮带读】'+text,source_citations=[row['segment_id']],status='supported')
 e['source_reconstruction']=reconstruction
 e['scan_checks']=[{'pdf_page':s['pdf_page'],'absolute_path':s['absolute_path'],'actually_viewed':True,'observation':scans[s['pdf_page']],'text_and_layout_checked':True,'uncertainties':[]} for s in p['scan_pages']]
 for row in e['visual_checks']:
  row.update(actually_viewed=True,observation=visuals[row['figure_id']],uncertainties=[])
 e['held_out_validation']=[{'question_id':q['id'],'status':'pending','unseen_before_answer':None,'answer_before_feedback':'','source_citations':[],'review_result':'pending'} for q in questions]
 e['independent_review']['result']='pending'
 e['semantic_truth_certified']=False
 e['structured_evidence_complete']=False
 e['previous_editor_annotation_read']={'path':f'skills/read-xuexiguan/references/annotations/{u}.md','complete_text_read':True,'attribution':'前阶段编者批注，不能归作作者右栏'}
 e['supplemental_sources_read']=supplemental or []
 atomic(target,json.dumps(e,ensure_ascii=False,indent=2)+'\n')
 lines=[f'# 第{u}章 {p["route"]["title"]}：逐段带读','', '以下全部解释标为【本轮带读】，由本轮阅读者新作；作者原文由各段ID定位，前阶段编者批注另列身份。完整阅读、扫描观察和结构检查不证明掌握；独立复核与盲答均待执行。','']
 for b,ex in zip(p['source_blocks'],explanations):
  s=b['source'];end=s['pdf_end'];pages=str(s['pdf_page'])+(f'–{end}' if end!=s['pdf_page'] else '');book=str(s['pdf_page']-6)+(f'–{end-6}' if end!=s['pdf_page'] else '')
  lines += [f'## {s["id"]} · {s["title"]} · PDF {pages} / 书页 {book}', '', '【本轮带读】'+ex,'',f'来源：《学习观》{p["route"]["title"]}，{s["id"]}，材料标签 {s["type"]}。','']
 lines += ['## 九项整章重构','']
 for name,value in reconstruction.items():lines += [f'### {LABELS[name]}','', '【本轮带读】'+value,'']
 lines += ['## 扫描与原图实际观察','']
 for page,note in scans.items():lines += [f'- PDF {page} / 书页 {page-6}：{note}']
 for fid,note in visuals.items():lines += [f'- {fid}：{note}']
 atomic(OUT/f'chapter-{u}-study.md','\n'.join(lines)+'\n')
 for filename,data,label in [('blind-questions.json',questions,'questions'),('blind-key.json',keys,'keys')]:
  path=OUT/filename
  d=json.loads(path.read_text()) if path.exists() else {'schema':'xuexiguan-blind-'+label+'/1',label:[]}
  d[label]=[r for r in d[label] if r.get('unit_id')!=u]+data
  atomic(path,json.dumps(d,ensure_ascii=False,indent=2)+'\n')
 review=OUT/'review-notes.md'
 old=review.read_text() if review.exists() else '# 本轮来源与疑点记录\n\n【本轮带读】原书疑误、前阶段编者解释与新增建议保持分层。没有在原件上修订。独立复核和未见作答状态为 pending，semantic_truth_certified=false。\n'
 atomic(review,old+f'\n## 第{u}章\n\n'+issues+'\n')
 ledger=OUT/'reading-ledger.json';lt=OUT/'reading-ledger.json.tmp'
 if ledger.exists():atomic(lt,ledger.read_text())
 else:subprocess.run(['python',str(S/'reading_ledger.py'),'init','--file',str(lt)],check=True,capture_output=True,cwd=ROOT)
 pages=p['route']['pdf_pages'];subprocess.run(['python',str(S/'reading_ledger.py'),'mark','--file',str(lt),'--pages',f'{pages[0]}-{pages[-1]}','--text-read','--scan-viewed','--note',f'单元{u}全部原段与完整编者批注实际读取；每扫描实际view_image打开；逐页观察见chapter-{u}-evidence.json；独立复核/盲答pending'],check=True,capture_output=True,cwd=ROOT)
 os.replace(lt,ledger)
 print(subprocess.check_output(['python',str(S/'understanding.py'),'check-evidence',str(target)],cwd=ROOT).decode())
 print('SAVED',u,len(explanations),'segments',len(scans),'scans',len(visuals),'figures',len(questions),'questions')
