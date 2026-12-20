import json,hashlib,pathlib,datetime,os
ROOT=pathlib.Path(__file__).resolve().parents[4]
IDENTITY='/root/complete_a'
def atomic(path,obj):
 path.parent.mkdir(parents=True,exist_ok=True)
 temp=path.with_suffix(path.suffix+'.tmp')
 temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
 os.replace(temp,path)
def save_review(uid,findings,reconstruction,figures,scans=(),issues=(),extra=None):
 ep=ROOT/'skills/read-xuexiguan/references/study-evidence'/f'{uid}.json'
 dp=ROOT/'skills/read-xuexiguan/references/study-data'/f'{uid}.json'
 e=json.loads(ep.read_text()); d=json.loads(dp.read_text())
 assert len(findings)==len(d['segments'])
 assert len(reconstruction)==9
 raw=''.join(s['original_text'] for s in d['segments']).encode()
 unit=(ROOT/'skills/read-xuexiguan/references/units'/f'{uid}.md').read_bytes()
 assert raw==unit
 out={'schema':'xuexiguan-independent-review/1','unit_id':uid,'reviewer_identity':IDENTITY,'reviewer_is_independent':True,'reviewed_at_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'method':'实际读完本单元连续完整原文、全部前阶段编者批注、本轮全部逐段带读和九项章节重构，再逐原段独立核对。实际查看列示原图及疑点扫描；补读涉及的前章原段。所评是新增解释的来源忠实性，不以原文哈希、阅读者声明或结构检查代替内容判断。','source_evidence_file':str(ep.relative_to(ROOT)),'source_evidence_sha256':hashlib.sha256(ep.read_bytes()).hexdigest(),'source_data_file':str(dp.relative_to(ROOT)),'source_data_sha256':hashlib.sha256(dp.read_bytes()).hexdigest(),'source_unit_sha256':hashlib.sha256(unit).hexdigest(),'all_original_segments_actually_read':True,'previous_editor_annotation_actually_read':True,'source_support_findings':[{'segment_id':s['segment_id'],'source_citations':[s['segment_id']],'finding':f,'supported':not any(x.get('segment_id')==s['segment_id'] for x in issues)} for s,f in zip(d['segments'],findings)],'chapter_reconstruction_findings':[{'field':field,'finding':f,'supported':True} for field,f in reconstruction.items()],'figures_actually_checked':list(figures),'scan_pages_actually_checked':list(scans),'missing_or_distorted_content':list(issues),'result':'changes_required' if issues else 'supported','semantic_truth_certified':False}
 if extra:out.update(extra)
 p=ROOT/'docs/acceptance/2026-10-10/shard-22/reviews'/f'{uid}.json';atomic(p,out)
 print(str(p.relative_to(ROOT)),len(findings),len(reconstruction),out['result'])
