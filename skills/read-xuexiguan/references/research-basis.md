# 研究依据与设计取舍

## 内容

- 用户参考仓库
- Agent Skills规范
- GitHub限制与无损保存
- 作者网站与本次访问边界
- 可复用设计结论
- 长上下文与理解验收

核查日期：2026-10-10 UTC。以下是对已读取一手资料的分析；不是原书正文。

## 用户参考仓库

读取了用户指定的 [research-english-academic-paper-writing-guide](https://github.com/1235357/research-english-academic-paper-writing-guide) 的仓库目录、递归tree、README和实际 `skills/research-english-academic-paper-writing-guide/SKILL.md`。tree快照SHA：`036777d921b528f922df5fb74a6bdb07ec8aafbd`；实际SKILL版本写为4.6.2。README有较早合并说明，设计判断以实际文件为准。

| 已有skill的结构 | 本次具体采用 |
| --- | --- |
| 完整课程重构与按讲材料 | 完整逐页原文＋37个阅读单元；不把完整资料换成概述 |
| 源材料优先级、provenance、核验记录 | 原PDF／扫描、转写、编者解说和新应用的明确身份与哈希链 |
| 任务路由与playbooks | 原文查证、读图、整章解说、学习诊断及全书通读入口 |
| 可运行的辅助脚本与验证契约 | 无第三方依赖的检索、原文读取、链接解析、阅读记录、校验与无损还原 |
| 同一课程多个完整版本并存 | 原连续笔记、逐页转写、全部解说、历史记录都保留；新增层不覆盖来源 |

已有仓库并不把不随包发布的原始课件视为公开资料。本次保留整部用户书籍、字体及原设置，选择私有仓库作为完整上传目标；未对原书或第三方插件更改许可声明。

## Agent Skills规范

一手来源：[Agent Skills格式规范](https://agentskills.io/specification)；[官方技能编写实践](https://platform.claude.com/docs/en/agents-and-tools/agent-skills/best-practices)。

规范要求以带name和description的SKILL.md为入口，允许scripts、references和assets等目录。建议渐进加载：先发现技能，再读取操作说明，按任务读取资料；主入口控制在500行以内，完整资源不必塞入一次上下文。

本次因此保留短入口、清晰任务路由、独立索引和完整资料文件。逐页与按章两个入口都能返回全量文本；检索摘要只定位。保持章节论证、例子、标签、图和脚注，避免将“减少上下文开销”错误理解成“从仓库删去内容”。

## GitHub限制与无损保存

一手来源：[大文件规则](https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github)；[仓库限制](https://docs.github.com/en/repositories/creating-and-managing-repositories/repository-limits)。

普通Git文件超过100 MiB会被阻止，超过50 MiB会警告；浏览器文件上传为25 MiB。仓库并非完全没有平台约束：单次push有2GB上限，目录宽度、深度及仓库健康也有指导限制。

本次每片32 MiB，采用Git推送。保留整份225 MB PDF的字节、完整输入ZIP以及所有解压条目。无需重压缩或只存低清图，也不依赖Git LFS配额；还原后检查整文件SHA-256。完整仓库约1GB，单次push低于2GB；实际远端结果另行核验。

## 作者网站与本次访问边界

用户指定来源：[modevol主站](https://www.modevol.com/)、[学习观框架](https://www.modevol.com/p/xxg)、[第一章交互解说](https://www.modevol.com/p/c1e)。最初网页工具失败、内置浏览器尝试超时；随后HTTP直接读取三个页面成功，均返回200。完整HTML、SHA-256、精确解说块和机器索引见 [官网来源](author-site.md)。这构成源码与数据结构分析；浏览器视觉检查仍未成功，不能声称已观察实际布局与交互效果。

| 来源的实际结构 | 对Agent层的具体启发 |
| --- | --- |
| 主站将课程、学习、创作、世界模型等入口组织在共同导航中 | 一个短skill入口按任务调度原文、解说、图、学习诊断和核验；不另造一份只含摘要的书 |
| 第一章左侧21个原文段落与右侧12节作者带读，data-targets/data-ref联动 | 精确保留每节解说及关联段落；Agent先读原文、再读带读、再生成明确标识的新解释 |
| 读前3段交代书的用途、第一部分任务和材料排版 | 不跳过前言与任务背景；先明确材料类型、所解决的问题和可检验的阅读目标 |
| 段落名、章节脉络、主干／概念提要与点击原文的设计 | 完整页与段落索引相互连接；提要用于回想和定位，不取代原文 |
| 框架页完整嵌入atlas：34章、296概念、定义、章节关联与阶段数据 | 标准库解包gzip/base64资料并保存全部JSON；按章或概念读取，不只抓取页面加载提示 |

第一章使用颜色区分知识、例子、类比对比和说明。作者实际解说反复要求读者先预判、让例子归到知识点、以段落名回想结构、自己判断是否读懂。这些是从完整解说读取出的操作特点，不是对所有章节写作风格的无依据概括。

官网与扫描版本有差别，例如官网把“触摸烫伤”归为e，原页标签为d；官网提要标成c，旧manifest为h。官网流程用语也与原书不同。保留两版本和来源身份，禁止默默统一或倒写到原书。当前取得第一章作者带读与全书框架，不代表其他33章作者解说已取得。

原包的 `Assets/Audit/AuthorSite/`、第一章HTML和reader manifest的官网关联记录完整保留。原书第34章PDF340本身描述网站的AI辅助入口和生成例子、生成习题、批改与模型分析的用途；这可以作为书中陈述，但不是网站当前功能仍完全相同的独立证据。

## 可复用设计结论

高效读取来源于可定位的完整证据和按需加载，而不是缩写全书。字节哈希证明内容保留；活动记录证明声明的阅读覆盖范围；实际反馈与未见验证支持能力判断。三者分别验收。

## 长上下文与理解验收

一手来源：[Liu等，Lost in the Middle，TACL 2024](https://aclanthology.org/2024.tacl-1.9/)；[官方长上下文提示实践](https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/claude-prompting-best-practices#long-context-prompting)。前者在多文档问答和键值检索中发现相关内容的位置会影响当时受测模型表现；这不直接证明某个2026模型读本书的表现。后者建议明确区分来源与内容，并使结论有原文依据。

本次据此作出的设计推论是：仓库完整保存，执行时按作者顺序读完整单元，附上相邻论证、实际需要的前章原定义、原图和来源身份。以1055段全覆盖、整章9项重构、独立审查及未见验证检查理解，不能把“资料能检索”当作“本意已吸收”。实际效果仍须用该Agent的任务反馈评估，不能由规范或文件结构担保。
