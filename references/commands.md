# Agent命令与资源定位（v4.0.0）

## 内容

- 常用阅读命令
- 1.0.0 练习、Draw.io 图解与错答示范命令
- 机器输出与完整性
- 链接与特殊文档
- 作者官网解说与全书理解
- 阅读记录
- 构建、核验与还原

以下命令相对于 skill 根目录；任何命令可以用脚本绝对路径从其他工作目录执行。Python 3.9+ 标准库即可运行（建议在 Windows 下使用 `python -B -X utf8`）。

默认阅读使用已经验收的当前校对层。`book.py`、`study.py`、`understanding.py packet/path/template/check-evidence` 与 `reading_ledger.py` 支持 `--prior-transcription` 复查历史转写。历史证据的哈希与当前版本不同，默认校验会拒绝混用；整章带读中保留的旧重构状态注明历史身份。

## 常用阅读命令

```bash
python scripts/book.py index
python scripts/book.py page 9
python scripts/book.py page 184 --json
python scripts/book.py chapter 02 --include-annotations
python scripts/book.py annotation 34
python scripts/book.py concept '经验预测'
python scripts/book.py segment 01-s0012 --context 2
python scripts/book.py search '下上错配' --scope author
python scripts/book.py search '下上错配' --scope editor
python scripts/book.py search '下上错配' --scope all --offset 12 --limit 12
python scripts/book.py figure 34-1 --json
python scripts/book.py drawing drawing-04 --json
```

单元 ID 从 `index` 获取：`front`、`part-1`、`part-2` 和 `01`–`34`。使用确切目录 ID，脚本也接受章号整数和完整题名。

## 1.0.0 练习、Draw.io 图解与错答示范命令

`v4.0.0` 新增三条面向《学习观》1.0.0 层的零依赖子命令（均支持 `--json`）：

```bash
python scripts/book.py practice 02 --json
python scripts/book.py practice --list --json
python scripts/book.py drawio 34 --json
python scripts/book.py drawio 27-1 --json
python scripts/book.py drawio four-core --json
python scripts/book.py drawio all --json
python scripts/book.py drawio compare
python scripts/book.py misconception-demo --json
```

- `practice <unit>` / `practice --list`：读取 `assets/edition-1.0.0/vault/Assets/Reader/book.json` 中的 34 组两步换条件练习对象 `{ask, check, retry, compare}`。教学时须严格遵守先锁判断再揭示、不给虚假评分徽章。
- `drawio <target>`：按章号（`01`–`34`）、核心重绘图号（`27-1`、`34-1`、`34-3`、`34-6`）、`four-core`、`all` 或 `compare` 定位 78 个 `.drawio`/`.svg` 文件（34 张分章图 + 4 张核心原图重绘 + 2 个合集，共 573 个可编辑图元）、`Assets/Redraw/`（图 34-1 Archify 交互重绘）及 `原图与重绘对照.md` 对应章节说明。
- `misconception-demo`：原文返回 `assets/edition-1.0.0/vault/练习/从一次错答开始.md`（函数映射错答拆因示范）。

## 机器输出与完整性

各阅读子命令支持末尾 `--json`，返回完整文本和明确来源层。原文页包含 PDF 序号、印刷页码、原页图的绝对路径和该页所有裁图。段落返回原字符边界及跨页扫描路径；章节返回完整逐页材料，批注须明确选择追加。

`search` 默认 literal 搜索，`--regex` 可选。`total_matches` 报告总匹配数，`returned_matches` 报告本次返回数；`offset` 为从 0 起的导航位置，`truncated` 说明仍有未展示内容。片段仅用于定位，不能替代完整原文。`--scope author` 读逐页原文，`editor` 读独立解说与编者知识网络／练习，`all` 两者都搜并保留身份。

`concept` 只返回原 reader manifest 的定位和索引定义；实际回答需读取原段。`drawing` 默认给出文本和连线可读投影，`--json` 返回包含背景、坐标、样式、绑定关系等全部属性的原场景。

## 链接与特殊文档

```bash
python scripts/book.py resolve '[[正文/01 何以避害]]'
python scripts/book.py resolve '[[附录/原页索引#^pdf-0009]]'
python scripts/book.py resolve 'obsidian://jiangou-reader?unit=01&segment=01-s0012'
python scripts/book.py resolve '../目标笔记' --from-note '知识网络/当前笔记.md'
python scripts/book.py note '附录/全书解说与批注#第01章 何以避害'
```

处理包含单方括号的 `[Course]` 原路径，不能用遇到第一个 `]` 就结束的 wiki 正则。未找到或多义目标返回错误，不静默猜另一本书。HTML 和外部 URL 不自动执行／抓取；返回其位置或访问状态。

## 作者官网解说与全书理解

```bash
python scripts/author_site.py index
python scripts/author_site.py preread
python scripts/author_site.py guide g1 --include-original
python scripts/author_site.py guide g12 --version user-uploaded --json
python scripts/author_site.py passage p12 --json
python scripts/author_site.py atlas --chapter 34
python scripts/author_site.py verify
python scripts/understanding.py packet 19 --with-prior-definitions --include-annotations
python scripts/understanding.py template 19 --output /ABS/PATH/chapter-19-evidence.json
python scripts/understanding.py check-evidence /ABS/PATH/chapter-19-evidence.json
```

`guide`／`preread`／`passage` 不指定 ID 时返回所有完整块。`--json` 保留精确 HTML 和全部块属性；默认文本是阅读投影。两版作者带读与前阶段编者批注身份不同。`atlas` 不加过滤时返回全部数据。理解 `packet` 覆盖全部原段；证据模板默认待审，不自动判定掌握。详见 `author-site.md` 与 `understanding-protocol.md`。

## 阅读记录

```bash
python scripts/reading_ledger.py init --file /ABS/PATH/reading.json
python scripts/reading_ledger.py mark --file /ABS/PATH/reading.json --pages 8-12 --text-read
python scripts/reading_ledger.py mark --file /ABS/PATH/reading.json --pages 9 --scan-viewed --note '已核对图1-1'
python scripts/reading_ledger.py status --file /ABS/PATH/reading.json
```

记录使用当页文本／扫描的哈希区分来源版本。不要把测试过程虚报为新的一次真实阅读。记录文件在 skill 目录之外保持，不混入不可变原材料。

## 构建、核验与还原

```bash
python scripts/build.py --archive /ABS/PATH/input.zip --supplement /ABS/PATH/chapter1.html
python scripts/author_site.py rebuild --input-dir /ABS/PATH/author-html-snapshots
python scripts/understanding.py rebuild
python -B -X utf8 scripts/verify_proofread.py
python scripts/restore.py pdf --output /ABS/PATH/original.pdf
python scripts/restore.py archive --output /ABS/PATH/original.zip
python scripts/restore.py vault --output /ABS/PATH/restored
python scripts/restore.py vault-1.0.0 --output /ABS/PATH/restored-1.0.0
```

- `verify_proofread.py` 同时校验全书 350 页/37 单元/1,055 段校对层一致、`edition-1.0.0` 全部资产（37 单元、34 练习、78 Draw.io/SVG、60 Markdown、`xuexiguan-reader 1.0.0`）以及零根目录杂项与零违禁词门禁。
- `restore.py vault-1.0.0` 组合 `assets/edition-1.0.0/{vault,plugin}` 与 `assets/preservation-manifest.json` 中经 SHA-256 校验的 350 张原扫描、83 张原图、正楷字体与 214.44 MB 原扫描 PDF，还原完整 1.0.0《学习观》Obsidian 库（含 `.obsidian/plugins/xuexiguan-reader/` 1.0.0 运行时与已净化工作区配置）。
- `build.py` 用于在独立的新技能目录重建派生层；不会做 OCR 或改写作者文本。不要用新输入覆盖已存在的不可变版本，先备份或创建新版本目录。完整还原行为与证明边界见 `preservation.md`。
