# 《学习观》2.0.0：全书实际验收与完整 Skill／插件发行

全37单元、1055段已完成独立来源复核，93个不同的新情境完成先作答后评分；350扫描页和83原图均实际查看。原679文件、完整PDF与交付ZIP的原字节继续保留。初次复核失败、旧解释、全部冻结回答和修订过程均未删除。

## 选择附件

| 附件 | 用法与范围 |
| --- | --- |
| `read-xuexiguan-v2.0.0-skill-full.zip` | 完整本地Skill；单根目录含SKILL.md、全部原件与标准库阅读工具 |
| `xuexiguan-agent-skill-v2.0.0-plugin.zip` | 完整Agent Plugins／Claude Code插件；包含离线安装器和全部Skill字节 |
| `read-xuexiguan-<unit>-cloud-skill.zip`，共37份 | Claude Custom Skills等支持ZIP的云端技能入口；选当前单元对应包 |
| `release-assets.json`、`cloud-release-assets.json`、`SHA256SUMS.txt` | 39个ZIP的确切源提交、大小、SHA-256及容量/覆盖说明 |

每个Cloud包包含全书350页文字、37完整单元与旧批注、本轮1055逐段解释、完整验收证据、官网两版来源、56原Markdown笔记和4个Excalidraw场景；只附当前单元扫描和原图。37包集合精确覆盖350扫描与83原图。单包解压总量小于29,000,000字节，大JSON使用可逆gzip并由标准库脚本直接读取；原PNG没有重压缩。完整PDF/原ZIP分片、字体和原Obsidian插件二进制完整保存在两个完整版ZIP中。Cloud包不能替代原始交付包的恢复。

ZIP为单顶层Skill目录，安装时必须保留SKILL.md、references、scripts和assets全目录。不要下载GitHub自动生成的Source code ZIP作为Skill上传包。仓库为私有，下载或Git安装需要本账户访问权。

## 社区与本地安装

```bash
git clone https://github.com/1235357/xuexiguan-agent-skill.git
cd xuexiguan-agent-skill
git checkout v2.0.0
node bin/install.mjs --agent codex --project /absolute/path/to/project
node bin/install.mjs --agent claude-code --project /absolute/path/to/project
node bin/install.mjs --agent codex --project /absolute/path/to/project --verify
```

社区CLI支持从已授权的私有Git来源安装，也可把最终plugin ZIP解压后使用本地来源：

```bash
DISABLE_TELEMETRY=1 npx --yes skills@1.7.2 add 1235357/xuexiguan-agent-skill --skill read-xuexiguan --agent codex --agent claude-code --copy --yes
```

该社区Git命令读取仓库当前默认分支；需要精确发行版时先checkout上面的tag，再把命令来源替换为该本地目录。完整安装器逐文件SHA核对，拒绝覆盖未管理目录/个人修改，受管理升级保留旧字节备份。package.json/bin也提供Git来源npx入口；本次没有在npm公共registry发布，也未宣称获得官方目录审核。

## 实际验收与证据

[严格验收报告](https://github.com/1235357/xuexiguan-agent-skill/blob/v2.0.0/docs/acceptance-final.json)检查全段原文字节与顺序、来源复核的全部1055 findings和37×9重构、每单元至少2个不同新题、实际原答SHA/JSON pointer/独立评分身份，以及全部350/83图像记录。

[完整过程](https://github.com/1235357/xuexiguan-agent-skill/blob/v2.0.0/docs/acceptance/2026-10-10/FINAL.md)保留7份首次未通过复核及修订后重审。96份冻结回答中02的3份重复问题重新作答保留，但不增加93个不同问题的计数。原段位于新增带读之前，作者、前阶段编者、本轮解释和新情境明确分列。

发行脚本逐条核对ZIP entry、源SHA和容量，Cloud核验实际在37包中读取全37单元/旧批注/新带读及导航工具。最终plugin ZIP的完整本地安装和社区copy安装均核对到完整Skill ZIP的每条字节。所有ZIP来自相同源提交；发布前实际下载每个Release附件，再核对其大小与SHA-256。详细最终运行报告随仓库后续保存，不改变tag指定的包源。

## 平台入口与边界

Claude Custom Skills有专门的ZIP导入入口；Codex使用技能目录或插件安装入口。ChatGPT Work插件安装与普通聊天附件不同，不存在已验证适用于所有ChatGPT账户的通用聊天ZIP自动注册路径。托管账户上传与官方目录审核尚未实际执行；离线格式与字节校验不冒充它们。

有限完整来源验收不能担保任何agent永远不误解任何作者意图；所有证据保留semantic_truth_certified=false。原书疑误与转写/扫描差异仍按来源保留，不用修改原件隐藏它们。

先前Claude在线plugin validate被自动审批拒绝，原因是进程尝试向api.anthropic.com发送私有书籍；未重试或绕过，使用官方schema离线检查及实际本地安装。


最终Cloud运行检查还定位到第34章初读状态遗留为needs_review，虽然后续24段独立复核已完整支持。发行编译现在按完整独立findings、明确源SHA、不同复核身份和无缺陷记录派生当前状态；每段保留initial_reading_status、当前review路径和SHA，原raw审计文件不改。实际24段正例、幂等及12种不完整/非独立/错误SHA等负例通过回归，修复后的发行包重新构建和实跑核验。
