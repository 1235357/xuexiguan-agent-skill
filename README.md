# 《学习观》完整原书 Agent Skill

将用户提供的《学习观》Obsidian交付包**无损、增量**组织为Agent可使用的skill。全部原材料继续保存；新增层提供作者顺序的完整阅读路径、上下文、来源身份和理解验收。

技能入口：[skills/read-xuexiguan/SKILL.md](skills/read-xuexiguan/SKILL.md)。严格目标与后续验收：[docs/GOALS.md](docs/GOALS.md)。研究依据：[research-basis.md](skills/read-xuexiguan/references/research-basis.md)。

**当前最终校对通过（2026-10-12）：**350页实际逐字比较完成，153项修正全部独立确认；37单元、1055段、83原图完整保留，111次完整章节读取一致。默认Skill入口已使用新增校对层，原件与历史记录保留。查看[最终报告](docs/proofreading/2026-10-12/FINAL.md)及[当前来源层](skills/read-xuexiguan/references/proofread/README.md)。当前校对版发行入口为[v2.0.1](https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.1)；历史v2.0.0附件保持原版。

**2.0.1正式发行验证完成（2026-10-13 UTC）：**42个附件已重新实际下载并核对SHA-256；37个Cloud包各运行全书37单元，4份完整安装各2724文件逐字节一致。main中的Skill与正式发行包保持相同内容，新增最终证据见[发行验证报告](docs/RELEASE-VERIFICATION-2.0.1.md)。

## 完整内容与增量组织

| 内容 | 保存与Agent入口 |
| --- | --- |
| 原交付包679个文件 | 全条目与原ZIP字节保留，包括Obsidian设置、插件、字体和历史记录 |
| 原扫描PDF，224858829字节 | 字节分片保存，SHA-256验证后还原；未压缩或重排PDF |
| 全350页转写与350页扫描 | 原转写UTF-8字节不变；按页、按章读取，扫描可实际查看 |
| 34章、前置资料与两部分扉页 | 37个完整单元，顺序覆盖PDF 1–350 |
| 83张原图、4个Excalidraw场景 | 原PNG不变；237个场景元素及所有原属性完整解码 |
| 原包编者批注 | 全文件保留，另有37个完整章节节选；明确与作者区分 |
| 段落与概念 | 1055段、247项旧概念索引；每段连续完整，不以摘要替代 |
| 官网作者带读 | 当前／用户上传两版第一章：每版21段原文、12节解说、3段读前说明 |
| 官网全书框架 | 34章、296概念的全部atlas数据；独立版本，未覆盖原书索引 |
| 新增理解机制 | 全37单元阅读路径、逐段材料任务、原图定位、前章定义候选、9项整章重构和独立复核 |

完整源资料在 `assets/`，可读原文与索引在 `references/`，标准库工具在 `scripts/`。所有路径相对于技能根目录。最大的单个文件为32 MiB；不依赖Git LFS或外部下载才能恢复原件。`.gitattributes`禁用Git文本转换，保持原字节。

## 使用

克隆此私有仓库，将 `skills/read-xuexiguan` 整个目录放入所使用Agent的技能目录。Codex常规技能目录为 `~/.codex/skills/`；必须保留scripts、references和assets，不能只复制SKILL.md。

建议任务：

> 使用 $read-xuexiguan，按作者顺序完整阅读第19章。逐段解释定义、例子和论证，跟进前章原定义与原图；区分作者、官网版本、编者和本次解释。提出未见验证情境，记录待核对的理解，不凭自评宣布掌握。

从技能根目录执行：

```bash
python scripts/book.py page 9
python scripts/book.py chapter 19 --include-annotations
python scripts/understanding.py packet 19 --with-prior-definitions
python scripts/author_site.py guide g1 --include-original
python scripts/understanding.py template 19 --output /ABS/PATH/evidence-19.json
python scripts/understanding.py check-evidence /ABS/PATH/evidence-19.json
python scripts/verify.py
python scripts/test_contract.py
```

Python 3.9+标准库即可运行。文本输出不会主动删减页、章和原段；如果调用工具截断输出，Agent必须换较小单元继续读。全书通读按完整阅读路径覆盖全部350页，不能只跟搜索命中的页。

## 无损恢复与检查

```bash
python scripts/restore.py pdf --output /ABS/PATH/original.pdf
python scripts/restore.py archive --output /ABS/PATH/original.zip
python scripts/restore.py vault --output /ABS/PATH/restored-vault
```

原PDF SHA-256：`73083f595130d60c8b22ad19ea71641be587e89d6bdd7f9e199b3e516c6a69b2`。

原ZIP SHA-256：`50a1847691e0e420cd423cc87d58bd6f481336a2d76d90c1483805eaf8357042`。

[verification-report.json](skills/read-xuexiguan/references/verification-report.json) 包含与输入ZIP全部679文件的逐项新核验；[contract-test-report.json](skills/read-xuexiguan/references/contract-test-report.json) 为实际CLI／恢复／遗漏拒绝测试；[独立Agent试用](docs/evaluations/) 保存两项真实任务的读取范围和结果。

[remote-verification.json](docs/remote-verification.json) 记录完整核心提交的远端逐文件核验。使用 `tools/verify_remote.py` 可再次比较当前提交的全部原始文件字节、Git对象、大小和远端模式；凭证从仓库外读取，报告写明其验证的确切提交，不把文件数当作完整性证据。

## 初建阶段的核验边界（历史记录）

以下为初建时的检查范围；当前逐字校对状态以页首最终报告为准。

本次核验完整保存和读取组织；没有重新视觉校对350页，也没有证据表明某个Agent已吸收作者全部本意。原包39项校对疑点、旧索引差异和历史记录继续保存，新增说明另列。官网取得HTTP源码和数据，内置浏览器视觉检查未成功；只取得第一章作者带读与全书框架，未声称取得其他33章作者右栏。

理解验收要实际逐段解释、整章重构、核对图表、独立复核与未见验证。证据模板的字段齐全只表示结构齐全；不自动证明解释正确或掌握。详见 [understanding-protocol.md](skills/read-xuexiguan/references/understanding-protocol.md)。

此仓库包含用户提供的整部书籍和原交付资料，设为私有。原书和第三方代码的作者与许可身份保留；新增组织不改变其权属。凭证不在仓库中。


## 2.0.0：Skill／插件发布与完整安装

原有内容完整保留。本次新增[安装和平台兼容说明](docs/INSTALLATION.md)、[正式发布附件](https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.0)、标准Skill ZIP、Agent Plugins／Claude插件清单、社区npx与离线字节校验安装器。发布层版本与旧正文里的历史版本号分别记录。


## 2026-10-11：全书实际验收已执行

本轮全37单元、1055原段已完成带读与独立复核，350扫描页和83原图已实际查看，93个不同新情境完成先作答后反馈的独立评分；[严格验收](docs/acceptance-final.json)实际通过。早期“未执行／未成功”的说明保留历史身份；本轮[官网浏览器观察](docs/author-site-visual-study.md)和[完整验收过程](docs/acceptance/2026-10-10/FINAL.md)给出当前范围。

`python scripts/study.py chapter 01`按“完整原段 → 明确标签 → 新增带读”读取。37章/前置单元的完整解释、旧批注、真实答案与初次复核缺陷均可追溯，有限验收不承诺所有可能作者意图。正式发布提供完整Skill、完整插件和37份Cloud包；平台入口与实际容量见[安装说明](docs/INSTALLATION.md)。


## 正式发行验收（历史 v2.0.0，2026-10-12 UTC）

[v2.0.0 Release](https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.0)已正式发布，42个明确附件全部实际下载校验通过；37个Cloud包已逐包完整实跑，4次最终完整安装均逐字节通过。当前27个自有仓库完整核对，只有本书和论文指南两个Skill，均已升级并发布。查看[最终证据](docs/RELEASE-VERIFICATION-2.0.0.md)与[下载/安装选择](docs/INSTALLATION.md)。

完整原文件、初次未通过复核、冻结回答、旧构建及中途进度全部保留；早期“待执行”和draft状态有历史身份，当前状态见正式发布证明。发行tag固定9eb6ea3，main后续添加验收报告。


## 2.0.2 分发审计修复

npm 现提供仅含离线安装器的构建目标，完整书籍仍由源仓库及完整 Release 保存。安装须使用 `--source` 指向已授权的完整 clone；不再建议让 npm 打包整部书。详情见 [安装说明](docs/INSTALLATION.md)。安装器在写入前验证源 package.json，避免错误源产生无回执的半成品安装。平台保存或上传错误另行验证，不归因于未证实的容量阈值。

2026-10-13 所有者最新要求：完整书籍仓库及 Release 保持私有，继续个人阅读用途的校对与升级；npm 构建仅含安装器。


## 2.0.3：单一网页全书技能与来源复核

本版新增`read-xuexiguan-v2.0.3-web.zip`构建：全37单元完整校对文字、37份带读、旧批注／校对历史及83张原图，内部MD/JSON可直接读取，不依赖gzip解码或Obsidian协议。ZIP必须实际小于账户界面所示25MB；普通聊天附件不等于技能安装，本地通过不等于托管导入成功。完整约1GB原PDF、350扫描及交付二进制继续保存在私有[v2.0.2 Release](https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.2)，旧80附件不替换。

新增[当前派生复核层](skills/read-xuexiguan/references/current-review/README.md)：23章作者推论的适用边界、25章旧扫描误读撤回、27图e/c误读撤回。全部作者／原件／旧校对历史原字节保留。37单元当前正文和带读、350页、83图已实际复读；其余独特历史内容审读仍有待处理项，不声称全仓库语义已审完。版本更新不证明平台每轮自动调用。

构建要求干净已提交的当前源：`python tools/build_text_skill.py --output /absolute/path/outside-repository`；有经认证的同树远端提交元数据时同样支持`--verified-remote-commit`。单网页发行使用单独ZIP/清单/审计报告，不向旧37章节包组装索引混入新资产。根npm包继续private，书籍内容不发布到公共npm。

## 2.0.4：已实测通过的纯文字打包策略

2.0.3含图网页ZIP（22,391,595字节）实际上传返回“exceeds the 25 MB limit”；另经真正YAML解析发现生成description含未引用冒号，已独立修复。二者不是同一根因的证明。旧制品保持不变，不建议安装2.0.3。

2.0.4采用单一`read-xuexiguan-v2.0.4-web.zip`：37完整正文、当前带读、旧批注、校对与历史MD/JSON全部明文，移出85张PNG（83原图及2历史截图），提供带SHA-256的私有原件定位。相同策略候选10,132,203字节ZIP、43,557,855字节解压内容已于2026-10-13实际显示“Skill uploaded”；这也说明不能宣称总解压25MB上限。最终版本制品仍须单独上传核验，候选成功不等同最终制品成功。

所有生成/打包Skill入口使用真实YAML解析，包含冒号、引号、多行中文回归；这是构建时依赖PyYAML，阅读脚本仍仅需标准库。原图、完整350扫描与PDF保存在私有v2.0.2完整发行，网页包不会声称已读取未取得的像素。历史34-B-Q3答案正分支漏“箱子”条件的限定见当前复核层；原答卷及旧评分保留。
