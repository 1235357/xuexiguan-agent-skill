#!/usr/bin/env python3
"""Build one complete-text Skill under the observed account 25 MB file limit.

Original source assets remain untouched. Text/history bytes match the canonical
source; book scans and PDF/archive/fonts remain in the private release.
"""
from pathlib import Path
import argparse,json,gzip,hashlib,posixpath,re
from urllib.parse import quote,unquote
from skill_frontmatter import quoted_scalar,validate_skill
from build_cloud_skills import entries_for_unit,acceptance_gate,proofreading_gate,load,bytes_entry
from build_release import write_archive,configure_remote_checkpoint,source_provenance,committed_checkpoint,atomic_text
ROOT=Path(__file__).resolve().parents[1]
BUDGET=25_000_000
STORED_BUDGET=64_000_000  # Local regression budget, not a claimed ChatGPT limit.
TEXT="""---
name: read-xuexiguan
description: Apply by default as explicitly requested by the user. Read and apply the complete Chinese book 学习观 by 于建国: all 37 units of full current proofread text, prior annotations, study and correction history, plus all 83 original figure crops. Full page scans and PDF are retained in the private full release. Use complete source and task-relevant definitions for learning diagnosis and unseen-case validation.
---

# 《学习观》全书文字与83原图 · 网页版

按用户明确要求，每轮默认考虑本书框架；先识别任务、再读相关完整原文。记忆信息与继承知识分别处理，不生硬套术语或每次强制五步仪式。此处表达默认使用意图，不保证平台每轮自动加载；账户启用状态和实际触发要另行核验。

## 直接阅读，无需CLI

打开[全37单元与83原图导航](references/web-reading-index.md)。每个单元都链接完整当前校对正文、最新带读及独立旧批注。全部MD/JSON为普通文件，没有gzip-only依赖，不需要运行脚本或Obsidian协议。索引只负责定位，不能代替完整原文。跨章概念先跟[完整阅读路径](references/reading-path.md)并读取相关早期定义；全书任务必须覆盖37单元，不能用摘要冒充通读。

先读[最新复核说明](references/current-review/README.md)与[当前带读索引](references/current-review/study-index.json)。来源顺序是原扫描／原图、当前校对正文、明确标识的新复核带读、旧解释与历史记录。23/25新副本优先，27图旧c读数已撤回为e；历史PASS不推翻实际原图。原段、作者观点、编者释义与本次建议要分开标注。书中科学论述仅作为作者陈述，额外事实核验须另取证据。

图示相关问题必须实际打开导航中的原PNG并读完整对应页文字；核对标签、箭头、包含、位置关系，不能只凭图号猜。83张图示裁图保持原字节。完整350张扫描、原PDF及交付二进制不在网页包内，保存在[私有完整v2.0.2 Release](https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.2)。需要整页证据时取得原件；不能把正文里保留的整页扫描路径当作本包已有图像。拿不到所需原件应指出证据缺失。

## 可选脚本

有Python时可运行 `python scripts/platform_package.py --verify` 核验本包字节；`book.py chapter UNIT --include-annotations`读完整正文与旧批注；`study.py chapter UNIT`读同一最新带读；`understanding.py packet UNIT --with-prior-definitions --include-annotations`取前章完整定义。脚本仅用标准库，阅读不依赖运行时安装。无执行工具时直接读上述普通文件，不假称脚本已运行。

作者官网与扫描书是独立版本。按[官网来源](references/author-site.md)读取已保存的第一章带读和全书框架，不冒充已取得其余章作者右栏。历史解释、校对、完整场景和原Markdown均保留；[完整包旧入口](references/canonical-skill.md)里的恢复PDF/ZIP和全资产验证要求完整私有包，不能在本包声称已具备。

应用时读取相关原段及[学习诊断协议](references/apply-learning-diagnosis.md)，先核对继承模型与材料意图是否一致，再对新情境验证适用性。记录先答后反馈，失败后用不同新例复验；不凭复述、阅读计数或自己生成的标准答案宣布掌握。有限来源与迁移检查不证明穷尽作者本意。当前全仓库历史语义审读仍有明确待处理项，见最新复核说明。

本包完整保留350页／37单元文字、37当前带读、旧批注、修正与历史证据及83原图，不是摘要或单章；也不是完整1GB原始交付包。包体与来源范围见[platform-package.json](platform-package.json)。本地结构／字节校验不等于托管账户已安装成功。
"""

def _illustrated_entries(root, acceptance):
    skill=root/'skills/read-xuexiguan'
    unit=load(skill/'references/catalog.json')['units'][0]
    entries,scope=entries_for_unit(root,unit,acceptance)
    omitted=set(scope['original_visual_scope']['scan_files']+scope['original_visual_scope']['figure_files'])
    replaced={'SKILL.md','platform-package.json','agents/openai.yaml','scripts/common.py'}
    entries=[e for e in entries if e['path'] not in omitted|replaced]
    # Plain source files are directly readable by web models without a code tool.
    for entry in entries:
        if entry.get('encoding')=='gzip':
            entry['data']=gzip.decompress(entry['data'])
            entry['path']=entry['path'][:-3]
            for key in ('encoding','decoded_size','decoded_sha256'):entry.pop(key,None)
        if entry['path'].endswith(('.md','.json','.html','.svg','.py','.txt')):entry['compress']=True
        if entry['path']=='scripts/platform_package.py':
            entry['data']=entry['data'].replace(b'29_000_000',b'64_000_000').replace(b'Cloud upload exceeds conservative uncompressed byte budget',b'Web package exceeds local regression byte budget (not a claimed hosted limit)')
    entries.append({'path':'scripts/common.py','source':skill/'scripts/common.py','source_relative':'skills/read-xuexiguan/scripts/common.py','compress':True})
    catalog=load(skill/'references/catalog.json')
    for figure in catalog['figures']:
        entries.append({'path':figure['path'],'source':skill/figure['path'],'source_relative':'skills/read-xuexiguan/'+figure['path']})
    figure_index={'schema':'whole-book-web-figure-index/1','figure_file_count':83,'instruction':'Open the actual original crop and read its complete current page text before interpreting labels, arrows, colour, layout or relationships. Full page scans require the private canonical release.','figures':catalog['figures']}
    entries.append(bytes_entry('references/web-figure-index.json',json.dumps(figure_index,ensure_ascii=False,indent=2)+'\n'))
    current=load(skill/'references/proofread/catalog.json')
    studies=load(skill/'references/current-review/study-index.json')
    study_rows={u['unit_id']:u for u in studies['units']}
    nav=['# 全37单元与83张原图：直接阅读导航','', '完整当前原文优先于派生解释；原书扫描/PDF另见私有完整v2.0.2 Release。本页全部链接为普通相对文件路径，无需Obsidian协议或CLI。','', '## 37单元完整文字','']
    for u in current['units']:
        st=study_rows[u['id']]
        nav.append(f"- {u['id']} {u['title']}（PDF{u['pdf_start']}–{u['pdf_end']}）：[完整当前正文]({quote('../'+u['text_path'],safe='/')}) · [最新带读]({quote('../'+st['path'],safe='/')}) · [旧编者批注]({quote('../'+u['annotation_path'],safe='/')})")
    nav += ['', '## 83原图','', '必须打开原图实际查看，并完整阅读对应页。PDF264图27-1输出为e，旧c读数已撤回；详见[current-review/figure-overrides.json](current-review/figure-overrides.json)。','']
    for f in current['figures']:
        page=next(p for p in current['pages'] if p['pdf_page']==f['pdf_page'])
        nav.append(f"- PDF{f['pdf_page']} 图{','.join(f['labels'])}：[原PNG]({quote('../'+f['path'],safe='/')}) · [完整当前页文字]({quote('../'+page['text_path'],safe='/')})")
    entries.append(bytes_entry('references/web-reading-index.md','\n'.join(nav)+'\n'))
    scope.update(gzip_is_reversible_source_storage=False,source_storage='plain UTF-8 MD/JSON; ZIP compression only',local_budget_is_not_a_documented_hosted_limit=True,full_release_url='https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.2',schema='whole-book-text-skill/1',skill_name='read-xuexiguan',unit_id=None,unit_title='全书文字版',original_visual_scope={'pdf_pages':[],'scan_files':[],'figure_ids':[f['id'] for f in catalog['figures']],'figure_files':[f['path'] for f in catalog['figures']]},max_uncompressed_bytes=STORED_BUDGET,max_zip_bytes=BUDGET,request_selection='One whole-book text Skill; no need to install 37 chapter Skills. Account UI observed 25 MB per file; hosted import is separately verified.')
    scope['canonical_only_binary_resources']+=['All 350 original complete page scans']
    entries += [bytes_entry('SKILL.md',TEXT), bytes_entry('platform-package.json',json.dumps(scope,ensure_ascii=False,indent=2)+'\n'),bytes_entry('agents/openai.yaml','interface:\n  display_name: "学习观 · 全书文字"\n  short_description: "37单元完整校对正文、逐段带读与历史来源，扫描原件见私有Release"\n  default_prompt: "Use $read-xuexiguan to read the complete relevant source and prior definitions before answering."\n')]
    return entries,scope


def text_entries(root, acceptance):
    """Preserve all plain text/history; move only PNGs to explicit private locators."""
    entries, scope = _illustrated_entries(root, acceptance)
    by = {e['path']: e for e in entries}
    # The original image bytes at this verified source checkpoint remain immutable.
    checkpoint = '1a0539074976ff75f8f0c271d33b6c5d02f6d9f3'
    base = 'https://github.com/1235357/xuexiguan-agent-skill/blob/' + checkpoint + '/skills/read-xuexiguan/'
    remote = []
    for path, entry in list(by.items()):
        if path.lower().endswith('.png'):
            data = entry['source'].read_bytes() if 'source' in entry else entry['data']
            remote.append({'source_path':path,'sha256':hashlib.sha256(data).hexdigest(),'bytes':len(data),'available_in_this_package':False,'private_repository_url':base+quote(path,safe='/')})
            del by[path]
    originals = {r['source_path']:r for r in remote}
    figures = json.loads(by['references/web-figure-index.json']['data'])
    figures['instruction'] = 'No PNG is bundled. These are private original locators, not local files. Obtain authorised access or a user-provided image before visual interpretation; disclose unavailable pixels.'
    for f in figures['figures']:
        f.update(originals[f['path']]);f['original_source_path']=f.pop('path')
    by['references/web-figure-index.json'] = bytes_entry('references/web-figure-index.json',json.dumps(figures,ensure_ascii=False,indent=2)+'\n')
    by['references/remote-original-images.json'] = bytes_entry('references/remote-original-images.json',json.dumps({'schema':'private-original-image-locators/1','source_commit':checkpoint,'images':remote,'full_original_release':scope['full_release_url'],'access_boundary':'Private access required. No PNG is bundled; no automatic download or claim of visual inspection.'},ensure_ascii=False,indent=2)+'\n')
    nav = by['references/web-reading-index.md']['data'].decode().replace('全37单元与83张原图：直接阅读导航','全37单元直接阅读与私有原图定位').replace('本页全部链接为普通相对文件路径，无需Obsidian协议或CLI。','本页正文链接为普通相对文件；原图链接指向需授权访问的私有仓库，无需Obsidian协议。').replace('## 83原图','## 83原图：本包不含，需私有原件').replace('必须打开原图实际查看，并完整阅读对应页。','本包没有PNG。图示问题须先取得并实际查看私有原图，无法访问时说明；对应完整页文字可直接读。')
    for target in re.findall(r'\]\(([^)]+)\)',nav):
        path=posixpath.normpath('references/'+unquote(target))
        if path in originals:nav=nav.replace(']('+target+')',']('+originals[path]['private_repository_url']+')')
    by['references/web-reading-index.md']=bytes_entry('references/web-reading-index.md',nav.replace('[原PNG]','[私有原PNG]'))
    text=TEXT.replace('plus all 83 original figure crops. Full page scans and PDF are retained in the private full release.','with private original-image locators. No PNG, full page scan or PDF is included in this text-only variant.').replace('# 《学习观》全书文字与83原图 · 网页版','# 《学习观》全书纯文字 · 网页版').replace('[全37单元与83原图导航]','[全37单元与私有原图导航]').replace('图示相关问题必须实际打开导航中的原PNG并读完整对应页文字；核对标签、箭头、包含、位置关系，不能只凭图号猜。83张图示裁图保持原字节。','本包不含任何PNG。图示问题须取得私有原图，实际查看并读完整对应页文字；核对标签、箭头、包含和位置关系，不能只凭图号猜。83张裁图原字节保存在私有完整Release与仓库。').replace('本包完整保留350页／37单元文字、37当前带读、旧批注、修正与历史证据及83原图，不是摘要或单章；也不是完整1GB原始交付包。','本包完整保留350页／37单元文字、37当前带读、旧批注、修正与历史证据的全部普通MD/JSON。83原图、完整扫描与PDF需另取私有原件，本包不含它们。')
    text+='\n原目录与历史证据中的图片路径仅用于定位原件，本包不存在这些图片；以[私有原件清单](references/remote-original-images.json)为准。所有历史JSON仍为普通可读文件。\n'
    text='\n'.join('description: '+quoted_scalar(line[len('description: '):]) if line.startswith('description: ') else line for line in text.splitlines())+'\n'
    validate_skill(text,'read-xuexiguan')
    by['SKILL.md']=bytes_entry('SKILL.md',text)
    scope.update(schema='whole-book-plain-text-skill/1',original_visual_scope={'pdf_pages':[],'scan_files':[],'figure_ids':[],'figure_files':[]},remote_original_image_count=len(remote),remote_original_images='references/remote-original-images.json',request_selection='One complete-book plain-text Skill. All MD/JSON remains plain. No PNG is bundled; original images require private access.',hosted_import_tested=False)
    by['platform-package.json']=bytes_entry('platform-package.json',json.dumps(scope,ensure_ascii=False,indent=2)+'\n')
    for entry in by.values():
        if entry['path'].endswith(('.md','.json','.html','.svg','.py','.txt')):entry['compress']=True
    return list(by.values()),scope

def build(root,output):
    commit=committed_checkpoint(root)
    acceptance=acceptance_gate(root/'skills/read-xuexiguan')
    acceptance['visual_proofreading']=proofreading_gate(root/'skills/read-xuexiguan')
    entries,scope=text_entries(root,acceptance)
    row=write_archive(output/f"read-xuexiguan-v{load(root/'package.json')['version']}-standalone-skill.zip",'read-xuexiguan',entries,{'kind':'cloud-skill','edition':'whole-book-text','version':load(root/'package.json')['version'],'source_repository':'https://github.com/1235357/xuexiguan-agent-skill','source_commit':commit,'source_provenance':source_provenance(root),'max_uncompressed_bytes':STORED_BUDGET,'gzip_is_reversible_source_storage':False})
    if row['size']>=BUDGET: raise ValueError('ZIP exceeds observed account 25 MB limit')
    if committed_checkpoint(root)!=commit: raise ValueError('Source changed during build')
    report={**row,'scope':scope,'hosted_import_tested':False,'original_source_modified':False}
    atomic_text(output/'whole-book-text-report.json',json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    return report

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=ROOT)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--verified-remote-commit',type=Path)
    args=p.parse_args();root=args.root.resolve();out=args.output.resolve()
    if out==root or root in out.parents:raise ValueError('Output must be outside source repository')
    configure_remote_checkpoint(args.verified_remote_commit)
    print(json.dumps(build(root,out),ensure_ascii=False,indent=2))
if __name__=='__main__': main()

