# 保存、校验与完整还原（v4.0.0）

## 内容

- 保存范围（原件层 + 1.0.0 非二进制层）
- 分片与文件上限
- 核验
- 还原命令
- 增量维护

## 保存范围

本 skill 完整保留两层资产，且所有大体积二进制原件均复用同一份 SHA-256 校验记录，零重复存储：

1. **原始不可变原件层（`assets/original-vault/`、`assets/binary-parts/`、`assets/source-archive/`、`assets/preservation-manifest.json`）**：保留原始交付 ZIP 的全部 679 个文件、完整原路径及全部 538,673,824 字节解压内容，同时逐字节分片保留原 ZIP（437,828,545 字节）与原扫描 PDF（224,858,829 字节，SHA-256：`73083f595130d60c8b22ad19ea71641be587e89d6bdd7f9e199b3e516c6a69b2`）。原字体 `simkai.ttf`（11,779,732 字节，SHA-256：`95b3e69321f4e55f6ecf36b29d1e31a0c1205acfde0117df6472a17494c3cbd2`）、350 张原页扫描、83 张原图裁切、官网快照与第一章 HTML 均完整保存。
2. **`《学习观》1.0.0` 非二进制层（`assets/edition-1.0.0/`，合计约 4.25 MB）**：
   - `assets/edition-1.0.0/vault/`：149 个非二进制文件，含 60 篇 Markdown（`00 开始阅读.md`、37 单元 `正文/*.md`、5 篇 `练习/*.md`、6 篇 `附录/*.md`、13 项 `知识网络/*`、1 项 `Excalidraw/*`）、4 项 `ThirdParty/*`、`Assets/Reader/book.json`（37 单元、1,055 定位点、247 概念、34 组两步练习 `practice`、80 项图注审核）、78 个 `Assets/Drawio/*`（34 张分章图 + 4 张核心重绘图 + 2 个合集，573 个可编辑图元）及 3 个 `Assets/Redraw/*`。
   - `assets/edition-1.0.0/plugin/`：`xuexiguan-reader v1.0.0` 精简运行包（`main.js`、`manifest.json`、`styles.css`、`versions.json`、`book-format.md`；发布 ZIP SHA-256：`63aa26c829c6109c79b26d7bccb91379aa79c77c86dcbdfd4fb4a3b1d4473471`）。
   - 完整机器清单见 [1.0.0 版本清单](edition-1.0.0-manifest.json)。

GitHub 凭证、个人阅读进度、账号密钥与本机绝对路径均不作为 skill 资料上传。

## 分片与文件上限

不超过 32 MiB 的原文件在 `assets/original-vault/` 或 `assets/edition-1.0.0/` 直接保存。超过 32 MiB 的原件按原始字节顺序分成不超过 32 MiB 的 `.bin`，保存在 `assets/binary-parts/`（原扫描 PDF）与 `assets/source-archive/`（原交付 ZIP）。全仓库不存在任何大于 32 MiB 的受控文件。

按 manifest 顺序连接分片后，大小与整文件 SHA-256 必须等于原文件。32 MiB 低于 GitHub 普通 Git 的 50 MiB 警告值和 100 MiB 硬限制，且无需 Git LFS 即可无损获取全部原件。

## 核验

```bash
python -B -X utf8 scripts/verify_proofread.py
python scripts/restore.py pdf --output /ABS/PATH/original.pdf
python scripts/restore.py vault-1.0.0 --output /ABS/PATH/xuexiguan-1.0.0-vault
```

`verify_proofread.py` 同时检查当前校对层与默认阅读入口的一致性、`edition-1.0.0` 全部资产计数/插件版本/新子命令路由，以及根目录零杂项和 `SKILL.md` / `references/` 零违禁词；`restore.py` 在还原时逐片校验大小与 SHA-256，并在最终发布前再次核对整文件 SHA-256。校验文本与字节忠实于归档层，不替代人工对扫描与图意的复核。

## 还原命令

在 skill 根目录执行；输出路径必须选在 skill 仓库之外的目录。

```bash
python scripts/restore.py archive --output /ABS/PATH/original.zip
python scripts/restore.py pdf --output /ABS/PATH/original.pdf
python scripts/restore.py vault --output /ABS/PATH/restored-original
python scripts/restore.py vault-1.0.0 --output /ABS/PATH/restored-1.0.0
```

Windows 下可使用任意位于仓库之外的完整路径，例如 `--output 'X:/xuexiguan-restored-1.0.0'`。

- `vault` 模式保持 `Obsidian prepared/` 这一历史原 ZIP 顶层目录与原始配置，确保向后兼容。
- `vault-1.0.0` 模式直接组装完整可开的 **1.0.0《学习观》Obsidian 库**：将 1.0.0 书稿 149 个文件与经 `assets/preservation-manifest.json` 校验还原的 435 个二进制原件（350 张扫描页 + 83 张裁图 + `simkai.ttf` + 214.44 MB 原扫描 PDF）拼合至 `[Course]/README_FIRST_学习观 从感觉懂了到真正学会 - 于建国/学习观/`（合计 584 个书内文件），并写入已净化的 `.obsidian/` 工作区配置与 `xuexiguan-reader v1.0.0` 插件至 `.obsidian/plugins/xuexiguan-reader/`。

还原过程先核对每片和整文件，再通过原子链接在输出目录发布已验证字节。遇到不同内容的同名文件立即停止、绝不覆盖；同名且字节一致则安全复用。

## 增量维护

新增索引、勘误、人工图意、阅读记录、评估或新练习；不改变原件。来源更新时将新输入作为新版本保留，明确新旧关系。不得为通过校验修改 manifest 的期望哈希；如果真实原件更新，创建新的来源版本与审核记录。
