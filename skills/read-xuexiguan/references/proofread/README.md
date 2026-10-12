# 当前逐字校对层

本层已经完整验收并启用。350页比较记录齐备，153项采用的修正全部独立确认；37单元、1055连续原段、83原图的身份及顺序保留。7项文字、145项标记、1项图嵌入修正在[patches.json](patches.json)逐项列出，[report.json](report.json)记录完整范围及原印疑点。

从[active.json](active.json)取得当前catalog及study-index。`pages/`为完整逐页转写，`units/`为完整章／前置资料，`study-data/`和`study/`按完整原段与独立解释编排，`understanding-plan.json`组织阅读顺序及前章定义候选。`page-reviews/`、`independent-reviews/`保留实际观察及逐项修正哈希。

使用默认`book.py`、`study.py`、`understanding.py`入口读取当前版本。添加`--prior-transcription`可复查历史转写和旧证据。带读的旧重构、候选差异与pending具有历史身份；JSON的`current_proofreading`给出当前单元状态。原书自身印刷疑点保持原样，不从转写校对通过推断作者意图或外部科学结论已获无限证实。

运行`python scripts/verify_proofread.py`核查当前页、章、段、带读Markdown和111次完整章节CLI输出的一致性；该程序不替代实际视觉记录。
