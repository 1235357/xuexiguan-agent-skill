# 《学习观》2.0.1：最终逐字校对同步发行

本版将350页实际逐字比较、153项独立确认修正的校对层同步到完整Skill、完整插件及37个Cloud包。完整保留37单元、1055连续原段、83原图及原交付资料；默认正文、原段带读和理解包统一读取当前校对版。历史转写和理解证据使用`--prior-transcription`，原书印刷疑点按原样保留。

| 附件 | 内容与入口 |
| --- | --- |
| `read-xuexiguan-v2.0.1-skill-full.zip` | 完整Skill，包括所有原二进制及当前校对层 |
| `xuexiguan-agent-skill-v2.0.1-plugin.zip` | 完整Skill、插件清单与离线安装器 |
| `read-xuexiguan-<unit>-cloud-skill.zip`，共37份 | 每包包含全书正文、历史证据及当前校对层；仅按单元附扫描／原图，集合覆盖350页与83图 |
| `release-assets.json`、`cloud-release-assets.json`、`SHA256SUMS.txt` | 确切源提交、范围、大小及39个ZIP的SHA-256 |

Cloud包使用标准库读取可逆gzip保存的JSON及较长的完整正文／带读Markdown，解码字节与仓库源完全一致；原PNG没有重压缩。运行`python scripts/platform_package.py --verify`验证本包全部文件，`expand-sources --output /ABS/PATH`可在包外还原压缩源。每包解压文件总量严格小于29,000,000字节；完整PDF、原ZIP、字体及Obsidian插件二进制保留在两个完整版中。

从本Release的显式附件安装，保留全部目录；仓库保持私有。精确版本安装时checkout `v2.0.1`，然后执行`node bin/install.mjs --agent codex --project /absolute/path/to/project`或选择`claude-code`。详细入口见[安装说明](https://github.com/1235357/xuexiguan-agent-skill/blob/v2.0.1/docs/INSTALLATION.md)。

本版修复Cloud适配器缺少当前读取接口的问题，并让Cloud运行检查分别核对当前正文与历史理解证据。历史v2.0.0的tag与附件保持原版；旧派生指令和工具的精确字节另存审计快照，原书assets不变。

逐字校对证据见[最终报告](https://github.com/1235357/xuexiguan-agent-skill/blob/v2.0.1/docs/proofreading/2026-10-12/FINAL.md)。发行后的实际逐包运行、完整安装与远端下载复验记录保存在main的`docs/RELEASE-VERIFICATION-2.0.1.md`及关联JSON。发布程序逐项实际下载附件并核对SHA-256，全部匹配后才正式发布。

本验收区分转写忠实性、来源保存、实际读取和理解活动。原书自身疑点及外部科学论述有效性分别保留；没有将有限检查表述为作者全部本意的无限担保，也未把离线包验证表述为托管账户导入或官方目录审核。
