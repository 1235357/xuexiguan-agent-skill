"""Persist hand-written reading evidence atomically; never declares independent review."""
import json, os, pathlib, subprocess
ROOT=pathlib.Path(__file__).resolve().parent
SKILL=ROOT.parents[3]/'skills/read-xuexiguan'
def atomic(p, text):
    t=p.with_name(p.name+'.tmp');t.write_text(text,encoding='utf-8');os.replace(t,p)
def save(unit, explanations, reconstruction, scans, figures, questions, keys, notes, prior):
    packet=json.loads((ROOT/f'chapter-{unit}-packet.json').read_text())
    p=ROOT/f'chapter-{unit}-evidence.json';d=json.loads(p.read_text())
    assert len(explanations)==len(packet['source_blocks'])
    assert len(scans)==len(packet['scan_pages'])
    assert len(figures)==len(packet['original_figures'])
    d['attempt_identity']='2026-10-10 /root/book_read_2 actual reading'
    d['source_reconstruction']=reconstruction
    for row,block,ex in zip(d['segment_checks'],packet['source_blocks'],explanations):
        row.update(explanation='【本轮带读】'+ex,source_citations=[row['segment_id']],status='supported')
        row['source_location']={k:block['source'][k] for k in ['pdf_page','pdf_end','unit_text_path','start_char','end_char']}
        row['support_status_scope']='self source comparison; independent review pending'
    for row,fig,ex in zip(d['visual_checks'],packet['original_figures'],figures):
        row.update(actually_viewed=True,observation=ex,uncertainties=[])
        row['source_pdf_page']=fig['pdf_page'];row['source_labels']=fig['labels'];row['source_sha256']=fig['sha256']
    d['scan_checks']=[{'pdf_page':r['pdf_page'],'printed_page':r['pdf_page']-6,'actually_viewed':True,'observation':ex,'source_path':r['absolute_path']} for r,ex in zip(packet['scan_pages'],scans)]
    d['prior_definitions_actually_read']=prior
    d['held_out_validation_status']='pending; blind prompts drafted, no learner answer submitted'
    d['independent_review']['result']='pending'
    d['semantic_truth_certified']=False
    atomic(p,json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    lines=[f"# {packet['route']['title']}：逐段带读",'', '【本轮带读】原书逐段转写、扫描与图像已分别读取。下列为新增解释；前阶段编者材料单独比较，未取得本章作者官网右栏。独立复核与未见作答待执行。','']
    for b,ex in zip(packet['source_blocks'],explanations):
        s=b['source'];lines += [f"## {s['id']} {s['title']}（PDF {s['pdf_page']}–{s['pdf_end']}／书页 {s['pdf_page']-6}–{s['pdf_end']-6}）",'', '【本轮带读】'+ex,'']
    lines += ['## 九项整章重构','']
    for k,v in reconstruction.items():lines += [f'### {k}','', '【本轮带读】'+v,'']
    lines += ['## 扫描与原图核对','']
    for r,ex in zip(packet['scan_pages'],scans):lines += [f"- PDF {r['pdf_page']}／书页 {r['pdf_page']-6}：{ex}"]
    lines += ['']
    for fig,ex in zip(packet['original_figures'],figures):lines += [f"- 原图 {'、'.join(fig['labels'])}，PDF {fig['pdf_page']}：{ex}"]
    atomic(ROOT/f'chapter-{unit}-study.md','\n'.join(lines)+'\n')
    for name,added in [('blind-questions.json',questions),('blind-key.json',keys)]:
        pp=ROOT/name;old=json.loads(pp.read_text()) if pp.exists() else {'schema':'xuexiguan-blind-'+('questions' if 'questions' in name else 'key')+'/1','items':[]}
        old['items']=[r for r in old['items'] if r['unit_id']!=unit]+added
        atomic(pp,json.dumps(old,ensure_ascii=False,indent=2)+'\n')
    pp=ROOT/'review-notes.md';old=pp.read_text() if pp.exists() else '# 本轮扫描、原文疑点与待复核事项\n\n所有说明均为新增核对层，不改原件；领域科学事实未另作外部核验。\n\n'
    marker=f'## 第{unit}章';before=old.split(marker)[0] if marker in old else old
    atomic(pp,before+marker+'\n\n'+notes+'\n\n')
    pp=ROOT/'reading-ledger.json';tt=pp.with_name(pp.name+'.tmp');tt.write_bytes(pp.read_bytes())
    pages=packet['route']['pdf_pages'];subprocess.run(['python','scripts/reading_ledger.py','mark','--file',str(tt),'--pages',f'{min(pages)}-{max(pages)}','--text-read','--scan-viewed','--note',f'第{unit}章全部原段与旧编者批注全文读取；逐一扫描及原图实际view_image打开；本轮派生解释见对应evidence/study。'],cwd=SKILL,check=True,stdout=subprocess.DEVNULL)
    os.replace(tt,pp)
