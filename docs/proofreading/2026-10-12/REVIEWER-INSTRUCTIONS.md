# 原扫描逐字最终校对：复核者指令

用户最新明确本轮只验收Skill的准确性、全书覆盖、重新组织后是否适合Agent阅读。Obsidian和旧Release保持原样，不再制作阅读器或新Vault。逐页对照仍用于确认Skill原文准确。先完整读所负责页所属章节原文、当前逐段带读及必要上下文，再逐页全文比对。已有全书理解验收和350页查看记录是历史，不能当作本轮逐字校对已执行。当前已保存32页的本轮逐字记录可保留，其他页必须真实执行。

仓库根：`/workspace/scratch/c233b54e0430/output/xuexiguan-agent-skill`。Skill根：`skills/read-xuexiguan`。机器目录：`references/catalog.json`。原PDF已精确还原到`/workspace/scratch/c233b54e0430/tmp/pdfs/original.pdf`。所有原文件只读，不运行源插件。不操作Git；root统一checkpoint。

## 真实视觉操作

必须实际使用`view_image`打开所分配每一个完整原页PNG；根据catalog取得精确路径。每批至多2–3页，以保留逐字检查注意力。字号不清时使用original detail或从原PDF重新渲染更高分辨率局部，不能根据OCR/旧记录猜字。阅读输出若工具截断，分小页继续，不记为读完。图片哈希/尺寸不是视觉校对。

逐字核对正文、标题、标点、脚注、表格/跨页续表、数学/英文字母/希腊符号、上/下标、下画线、段落角色、图文图号/图中数字及箭头、跨页句子。打印页眉页码可独立记录而不用混入正文。故意错序实验句、作者原印数学/图号疑误必须忠实保留，不能修成常识正确的句子。Markdown的#c/#d/#e/#t、页边元数据和嵌入语法是结构投影，不是印刷原字；只在不忠实呈现时报告结构差异。不要遗漏无图页、提要页、前置页或空白页。

## 输出：每页一个原子JSON

仅写分配范围的`docs/proofreading/2026-10-12/pages/pNNNN.json`（先.tmp再replace）。字段：

- `schema`: `visual-page-proofreading/1`
- `pdf_page`, `print_page`, `unit_id`, `reviewer_identity`
- `source_text_path`（相对仓库路径）, `source_text_sha256`, `scan_path`（相对仓库路径）, `scan_sha256`；实际核对到catalog并保持原字节。
- `actually_viewed:true`, `whole_text_compared:true`，仅实际执行才能填true。
- `coverage`: `body`, `footnotes`, `tables`, `math_and_foreign_symbols`, `underlining_and_roles`, `figure_labels_and_placement`, `cross_page_continuation`, `headers_footers`；逐项对象`{checked:true,applicable:true/false,note:具体说明}`。
- `printed_header_footer`: `[ {position,text} ]`记录实际印刷文字/页码；不造不存在的字。
- `observations`: 非模板的页特定事实，说明本页关键对照与特殊处。
- `corrections`: `[ {before,after,category,location,rationale,confidence:"confirmed_visual"} ]`。before必须来自原UTF-8字节解码后的完整文本（用read_bytes().decode，不能换CRLF），在该页唯一；若重复，加足够邻近上下文。after忠实扫描，原字不增删改写。缺漏用唯一邻接anchor作before，after加入真实印刷遗漏。分类transcription/markup/embedding。本轮先提案，不能改原页。
- `printed_issues`: `[ {quote,location,note,leave_unchanged:true} ]`作者原印或图文疑点；区分与OCR转写错误。
- `uncertain_readings`: 未能确定的具体字/位置/原因，不能猜成confirmed。
- `result`: `matches_scan` / `confirmed_differences` / `unresolved`，与内容一致。
- `semantic_truth_certified:false`。

若任何可确定正文/脚注文字遗漏，必须给精确anchor补文提案，不能只在observations里提。所有改变将由其他复核者重新打开原页独立确认，然后root编译到新增校对层，旧原文/旧记录永久保留。

每完成约5页消息root（页范围/发现数/未辨处），便于Git保存。不得自动给所有页匹配通过，不允许用脚本循环生成虚假视觉观察。可以脚本写实际已完成的人工观察。不能声称已检查未实际看过的页。最终列明实际页覆盖、确定差异和未解决项。禁止发布新Release或推进下一阶段。
