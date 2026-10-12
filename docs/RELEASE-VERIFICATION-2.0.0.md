# 2.0.0 正式发行：完成范围与最终证据

GitHub Release 已于2026-10-12 02:18:42 UTC正式发布：[v2.0.0](https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.0)。42个明确附件（39 ZIP与3校验/索引文件）均已实际从远端下载，字节数与SHA-256完全匹配。原书、字体、原插件、完整PDF及原交付包字节均继续保留。

| 验收 | 实际结果与报告 |
| --- | --- |
| 全书理解活动 | 37单元、1055原段完整解释与独立复核，93个不同未见问题先作答后评分；350扫描/83原图实际查看。见acceptance-final.json |
| Cloud真实运行 | 37包，每包37完整单元，共1369个unit×package组合；完整原文、旧注、前置定义、实际答卷来源、4场景及两版官网来源全部实跑。见cloud-release-execution-2.0.0.json |
| 最终安装 | 最终plugin ZIP解包后，Codex/Claude Code各2条安装链路，4份各1815文件逐字节匹配；704原assets共978028380bytes无损。见final-installation-verification-2.0.0.json |
| 容量与范围 | 每Cloud包完整书文及全部逐段带读，按当前单元附扫描/原图；集合覆盖350/83。最大解压26900051bytes；两个完整版含全部原二进制。见release-assets-2.0.0.json |
| GitHub原始发行源 | 明确锁定9eb6ea3c182efaf14a241e246c8b1b0fa1ec7dda，2391文件原始字节/大小/模式全部等于远端树。见release-source-remote-verification-2.0.0.json |
| 最终Release下载 | 42/42附件实际下载并匹配SHA，最后plugin首次检索不同而未发布，随后完整新检索匹配；未重新上传或隐藏首次失败。见published-release-verification-2.0.0.json及plugin-download-recheck-2.0.0.json |
| 所有自有Skill范围 | 当前27 owned仓库、27个完整非截断默认树，只有书与论文指南两个Skill；paper v4.7.0已发布，book本次已发布。见owned-skill-inventory-final.json |

历史d995构建、首次Cloud旧状态错误、上传进度快照与首次范围读取未完成记录继续保留。release-upload-progress-2.0.0.json只是中途14附件的历史快照，当前状态以published-release-verification-2.0.0.json为准。来源tag保持9eb不动，main随后保存验收与出版报告。

Claude Custom Skills使用Cloud ZIP导入；本地完整阅读使用skill-full ZIP；插件使用plugin ZIP或安装文档中的Git/npx方式。普通聊天附件不自动注册系统Skill，托管账户导入和官方目录审核未实测。有限来源/运行/新题验收不担保所有未来作者意图，semantic_truth_certified始终false。
