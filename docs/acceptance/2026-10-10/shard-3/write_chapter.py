"""本轮已实际阅读后的记录器；不从模板生成理解内容。"""
from pathlib import Path
import json, os, sys, subprocess, shutil

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[3]
SKILL = REPO / 'skills/read-xuexiguan'

def atomic(path, text):
    tmp = path.with_name('.' + path.name + '.tmp')
    tmp.write_text(text, encoding='utf-8')
    os.replace(tmp, path)

def write_json(path, obj):
    atomic(path, json.dumps(obj, ensure_ascii=False, indent=2) + '\n')

data = json.load(sys.stdin)
u = data['unit_id']
p = json.loads((OUT / f'packet-{u}.json').read_text())
ev = json.loads((OUT / f'chapter-{u}-evidence.json').read_text())
assert len(data['explanations']) == len(p['source_blocks'])
assert [x['pdf_page'] for x in data['scan_checks']] == p['route']['pdf_pages']
ev['attempt_identity'] = '2026-10-10 / root/book_read_3 / 实际完整阅读与逐页视觉核对'
ev['source_reconstruction'] = data['reconstruction']
ev['semantic_truth_certified'] = False
ev['assessment_scope'] = '本轮来源对照自检；独立复核与盲题作答尚待执行。'
ev['independent_review']['result'] = 'pending'
ev['held_out_validation_status'] = 'pending'
ev['scan_checks'] = data['scan_checks']
ev['prerequisite_reading'] = data.get('prerequisite_reading', [])
ev['author_site_layer'] = {'status':'frame_read_only', 'frame':p['route'].get('author_site_chapter_frame'), 'full_chapter_author_guide_available':False}
ev['previous_editor_annotation'] = {'actually_read_full_text':True,'path':f'references/annotations/{u}.md','identity':'前阶段编者原创解说，不是作者右栏','comparison':data['editor_comparison']}
for row, block, explanation in zip(ev['segment_checks'], p['source_blocks'], data['explanations']):
    s = block['source']
    row.update(explanation=explanation, source_citations=[s['id']], status='supported',
               source_location={'pdf_start':s['pdf_page'],'pdf_end':s['pdf_end'],'print_start':s['pdf_page']-6,'print_end':s['pdf_end']-6,'type':s['type'],'title':s['title']},
               review_scope='自检：完整原段及对应扫描；独立复核pending')
assert len(data.get('visual_checks', [])) == len(ev['visual_checks'])
ev['visual_checks'] = data.get('visual_checks', [])
write_json(OUT / f'chapter-{u}-evidence.json', ev)
md = [f"# {p['route']['title']}：本轮逐段带读", '', '【本轮带读】以下释义属于2026-10-10新增层，按全部原段顺序解释。作者原书、官网框架与前阶段编者批注分开。独立复核和未见作答仍为pending，semantic_truth_certified=false。', '']
for b,e in zip(p['source_blocks'], data['explanations']):
    s=b['source']; a=s['pdf_page']; z=s['pdf_end']
    md += [f"## {s['id']} · {s['title']} · PDF {a}–{z}／书页 {a-6}–{z-6}", '', '【本轮带读】' + e, '']
md += ['## 九项整章论证重构', '']
for k,v in data['reconstruction'].items():
    md += [f'### {k}', '', '【本轮带读】' + v, '']
md += ['## 来源层对照', '', data['editor_comparison'], '', '## 逐页视觉观察', '']
for scan in data['scan_checks']:
    md += [f"- PDF {scan['pdf_page']}／书页 {scan['pdf_page']-6}：{scan['observation']}"]
atomic(OUT / f'chapter-{u}-study.md', '\n'.join(md) + '\n')
for fname,field in [('blind-questions.json','questions'),('blind-key.json','keys')]:
    path=OUT/fname
    obj=json.loads(path.read_text()) if path.exists() else {'schema':'xuexiguan-blind-questions/1' if field=='questions' else 'xuexiguan-blind-key/1','questions' if field=='questions' else 'keys':[]}
    obj[field]=[q for q in obj[field] if q['unit_id']!=u]+data.get(field,[])
    write_json(path,obj)
notes=OUT/'review-notes.md'
old=notes.read_text() if notes.exists() else '# 本轮复核疑点（shard-3）\n\n原书保留不改；扫描差异、内在措辞疑点、本轮解释边界分列。未独立事实核验的书内科学论述不宣称已证实。\n'
marker=f'\n## 单元 {u}\n'
if marker in old:
    before,tail=old.split(marker,1)
    old=before+ ('\n## 单元 '+tail.split('\n## 单元 ',1)[1] if '\n## 单元 ' in tail else '')
atomic(notes,old+marker+'\n'+'\n\n'.join(data['review_notes'])+'\n')
tmp=OUT/'.reading-ledger-mark.tmp'
shutil.copyfile(OUT/'reading-ledger.json',tmp)
pages=p['route']['pdf_pages']; pagearg=','.join(map(str,pages))
subprocess.run(['python','scripts/reading_ledger.py','mark','--file',str(tmp),'--pages',pagearg,'--text-read','--scan-viewed','--note',f'2026-10-10 shard-3：单元{u}全部原段全文与旧编者全文实际阅读；逐页view_image观察详见chapter-{u}-evidence.json scan_checks；原图独立观察见visual_checks。'],cwd=SKILL,check=True,stdout=subprocess.DEVNULL)
os.replace(tmp,OUT/'reading-ledger.json')
print(json.dumps({'unit':u,'segments':len(ev['segment_checks']),'scan_pages':len(ev['scan_checks']),'figures':len(ev['visual_checks']),'saved':True,'independent_review':'pending','semantic_truth_certified':False},ensure_ascii=False))
