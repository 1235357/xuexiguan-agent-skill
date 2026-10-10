# 作者官网：完整来源与Agent阅读入口

来源核查：2026-10-10 UTC。三个HTTP页面成功取得；内置浏览器超时，未完成视觉与实际交互检查。这里记录实际HTML、CSS、JavaScript和嵌入数据的静态分析，不能据此保证屏幕布局没有重叠。

## 完整资料

| 原来源 | 原始文件／完整结构 | 身份 |
| --- | --- | --- |
| 主站 `https://www.modevol.com/` | `assets/web-snapshots/modevol-home.html` | 当前HTTP快照 |
| 全书框架 `https://www.modevol.com/p/xxg` | `assets/web-snapshots/modevol-xxg.html`；`references/author-site/atlas.json` | 当前HTTP快照与全部atlas数据 |
| 第一章 `https://www.modevol.com/p/c1e` | `assets/web-snapshots/modevol-c1e.html`；`references/author-site/c1e-current.json` | 当前作者原文／作者带读 |
| 用户额外上传的第一章HTML | 见 `references/author-site/manifest.json` 的user_uploaded_html条目；`c1e-user-uploaded.json` | 用户提供的另一个完整版本 |

每个HTML都原字节保存；两版第一章各含21个完整原文块、12节完整解说、3段读前说明。抽取的HTML块是原文件的连续字符切片，未重排内容。JSON还保存所有块属性、关联、原段元数据、字符边界和HTML哈希。可读文本投影只简化空白；HTML中的SVG图形、属性、原链接、CSS和脚本仍保存在原HTML，不以纯文本取代它们。

全书框架不是一个普通可见HTML目录：原页面内嵌gzip/base64载荷，解压后前4字节表示JSON头长度，JSON头含完整atlas。脚本直接读取数据，不执行网页JavaScript。atlas完整保留34章、296概念、定义、阶段、提及关系、部分结构和第34章说明；在线概念数与原包247项索引有不同的粒度与版本，不互相覆盖。

## 阅读顺序

1. `python scripts/author_site.py index`：定位作者解说，不把标题列表当成已读。
2. `python scripts/author_site.py preread`：读取全部三段读前说明。
3. `python scripts/author_site.py guide g1 --include-original`：读取第一节完整解说与所关联的完整原文。按g1–g12继续。
4. `python scripts/author_site.py passage p12`：单独读完整原文。需要所有原属性、精确HTML或SVG时加 `--json`。
5. `python scripts/author_site.py atlas --chapter 1`：读该章框架和关联概念；`atlas --concept 情况` 查概念的全部匹配记录；不加过滤返回全部atlas。
6. 要研究用户上传版本，在guide、preread、passage后加 `--version user-uploaded`。
7. `python scripts/author_site.py verify`：重新从原HTML抽取并逐项比较；不能以此代替真实视觉检查。

解说块的目标关联使用p1–p21，书内段落使用01-s0001等旧ID。先按标题与完整正文对照，不能直接把两套ID视为相同。当前HTTP快照只取得第一章的作者带读，不能声称取得全书34章作者右栏。

## 与本书、编者批注分开

作者官网的身份为 `author_site_current_snapshot` 或 `author_site_user_uploaded_snapshot`；原包37段编者解说仍为 `prior_editor_annotation`。官网右栏与原包编者批注的全文各自保存，不混编。

官网有“明确知识 → 诊断学生 → 制定材料 → 使用材料 → 验证成效”的表述；扫描书第34章使用“描述知识 → 评估学况 → 制定材料 → 继承模型 → 验证模型”。这说明版本用语不同，不能用网页改写书中文字。原书材料标签与网页颜色归类有差别时同样并列记录。
