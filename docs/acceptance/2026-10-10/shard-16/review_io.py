import json, pathlib, hashlib, os, subprocess, shutil
ROOT=pathlib.Path('/workspace/scratch/c233b54e0430/output/xuexiguan-agent-skill')
OUT=ROOT/'docs/acceptance/2026-10-10/shard-16'
def sha(path): return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
def atomic(path,obj):
 p=pathlib.Path(path);p.parent.mkdir(parents=True,exist_ok=True);t=p.with_suffix(p.suffix+'.tmp-e');t.write_text(obj if isinstance(obj,str) else json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf8');os.replace(t,p)
def answer(uid,shard,rows):
 p=json.load(open(f'/workspace/scratch/c233b54e0430/read-finish-e-packet{uid}.json'));f=OUT/'answers/by-e.json'; x=json.load(open(f))
 qfile=ROOT/f'docs/acceptance/2026-10-10/{shard}/blind-questions.json'
 existing={a['id'] for a in x['answers']}
 for qid,body,cites in rows:
  assert qid not in existing
  x['answers'].append(dict(id=qid,unit_id=uid,answer=body,source_citations=cites,unseen_before_answer=True,answer_sha256=hashlib.sha256(body.encode()).hexdigest(),question_file=str(qfile.relative_to(ROOT)),question_file_sha256=sha(qfile),source_unit_sha256=p['route']['text_sha256'],answered_before_peer_evidence_read=True))
 atomic(f,x);print('saved answers',uid,len(rows),sha(f))
def review(uid,shard,findings,reconstruction,scanobs,figobs,issues=None,extra=None):
 p=json.load(open(f'/workspace/scratch/c233b54e0430/read-finish-e-packet{uid}.json')); peer=ROOT/f'docs/acceptance/2026-10-10/{shard}/chapter-{uid}-evidence.json';e=json.load(open(peer))
 assert len(findings)==len(p['source_blocks'])
 assert len(scanobs)==len(p['scan_pages'])
 assert len(figobs)==len(p['original_figures'])
 assert len(reconstruction)==9
 checks=[]
 for b,f in zip(p['source_blocks'],findings):
  sid=b['source']['id']; body,cites,support=(f,[sid],True) if isinstance(f,str) else f
  checks.append(dict(segment_id=sid,source_citations=cites,finding=body,supported=support))
 scans=[dict(pdf_page=s['pdf_page'],absolute_path=s['absolute_path'],source_sha256=sha(s['absolute_path']),actually_viewed=True,observation=o) for s,o in zip(p['scan_pages'],scanobs)]
 figs=[dict(figure_id=f['id'],absolute_path=f['absolute_path'],source_sha256=sha(f['absolute_path']),actually_viewed=True,observation=o) for f,o in zip(p['original_figures'],figobs)]
 r=dict(unit_id=uid,reviewer_identity='read_finish_e',reviewer_is_independent=True,reviewed_evidence_path=str(peer.relative_to(ROOT)),reviewed_evidence_sha256=sha(peer),source_sha256=p['route']['text_sha256'],method='使用$read-xuexiguan：仅先读取指定blind-questions与完整作者源文字，禁读其他Agent的blind-key及答案；答卷先原子保存于answers/by-e.json，之后按原段顺序逐一对照源文、全部旧编者批注、实际打开的全扫描/原图与被审解说，逐段检查条件/例子/术语/归属，并逐项核对九项重构。不自己评分盲答。',source_support_findings=checks,chapter_reconstruction_findings=[dict(field=k,finding=f,source_citations=c,supported=s) for k,(f,c,s) in zip(e['source_reconstruction'],reconstruction)],scan_checks=scans,visual_checks=figs,missing_or_distorted_content=issues or [],result='changes_required' if issues or any(not x['supported'] for x in checks) or any(not x['supported'] for x in [dict(supported=t[2]) for t in reconstruction]) else 'supported',semantic_truth_certified=False,complete_original_text_read=True,complete_previous_editor_annotation_read=True)
 if extra:r.update(extra)
 atomic(OUT/f'reviews/{uid}.json',r)
 ledger=OUT/'reading-ledger.json';tmp=OUT/'reading-ledger.json.tmp-e';shutil.copy2(ledger,tmp)
 pages=p['route']['pdf_pages'];subprocess.run(['python',str(ROOT/'skills/read-xuexiguan/scripts/reading_ledger.py'),'mark','--file',str(tmp),'--pages',f'{min(pages)}-{max(pages)}','--text-read','--scan-viewed','--note',f'read_finish_e independent source review {uid}; all scans and original figures viewed; detailed observations and SHA in reviews/{uid}.json'],check=True,stdout=subprocess.DEVNULL);os.replace(tmp,ledger)
 print('saved review',uid,r['result'],'segments',len(checks),'scans',len(scans),'figures',len(figs),sha(OUT/f'reviews/{uid}.json'))
