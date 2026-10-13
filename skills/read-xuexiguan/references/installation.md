# 学习观完整原书与 Agent 带读：安装与发布

## 2.0.4网页入口

选择`read-xuexiguan-v2.0.4-web.zip`，只安装一个`read-xuexiguan`：全部37正文、最新带读、旧批注和历史MD/JSON为普通明文文件。直接读`references/web-reading-index.md`，不需要CLI、gzip或Obsidian协议。网页包不含PNG/PDF/完整扫描；83原图与2历史截图的原路径、字节数、SHA-256和私有链接在`references/remote-original-images.json`。获取原图后才可声称视觉核验，无法访问时应明确证据缺失。

2.0.3含图ZIP实际被账户拒绝，显示25MB错误；其生成YAML也另有未引用冒号缺陷。旧制品不覆盖，不推荐安装。仅去图并修复YAML的候选ZIP为10,132,203字节，解压43,557,855字节，2026-10-13实际显示“Skill uploaded”。不能据此前错误推断25MB解压总量限制；最终2.0.4制品仍须独立账户核验。

完整约1GB原资源继续下载私有v2.0.2完整附件，旧80附件保留。私有v2.0.4只提供新网页ZIP、清单与审计说明；下文2.0.2章节包和npm为原发行说明，不能推定npm版已经发布。构建测试依赖PyYAML与jsonschema（`tools/requirements-build.txt`）；阅读脚本仍仅用Python标准库。

## 选择下载文件

下载 [GitHub Release](https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.2) 的显式附件，而非GitHub自动生成的 Source code ZIP。

| 文件类型 | 解压后入口 | 用途 |
| --- | --- | --- |
| `*-skill-full.zip` | `read-xuexiguan/SKILL.md` | 本地完整技能安装；云端导入选Cloud包 |
| `xuexiguan-agent-skill-*-plugin.zip` | `xuexiguan-agent-skill/plugin.json` 与 `.claude-plugin/plugin.json` | 完整本地插件；超出 OpenAI 插件 ZIP 上传限额，不要上传 |
| `read-xuexiguan-<unit>-cloud-skill.zip` | 同名单根目录里的 `SKILL.md` | 独立 Skill 格式；仅用于明确支持这种格式的技能入口 |
| `xuexiguan-<unit>-openai-plugin.zip` | `plugin.json` + `skills/read-xuexiguan-<unit>/SKILL.md` | OpenAI 插件 ZIP 入口的章节版；账户导入需实际验证 |

独立 Skill ZIP 包含一个顶层文件夹，文件夹名与 Skill YAML `name`相同。插件 ZIP 的顶层为插件目录，内部 skills/<skill-name>/ 才与 Skill YAML 名称对应。Claude Custom Skills支持从其技能管理入口上传Skill ZIP；Codex使用本地技能目录或插件安装入口。ChatGPT Work的插件入口与普通聊天附件不同，当前公开文档未提供适用于所有ChatGPT账户的通用Skill ZIP导入方式，因此不承诺把ZIP附在普通聊天中就注册为系统Skill。格式兼容、目录审核、账户功能和实际客户端导入分别验证。本仓库离线验证包结构，不能据此宣称已经通过所有平台的商店审核或登录后上传。

《学习观》提供完整版 Skill ZIP、完整插件 ZIP 和37份 Cloud Skill ZIP。完整版保留全部225 MB PDF原始字节分片、原始交付ZIP分片、350原扫描、83原图、Obsidian插件、字体及所有文字。Cloud每包保留全书350页文字、37单元正文和旧批注、本轮全部逐段带读与证据、官网来源、56份原始Markdown笔记和4场景；只附该单元扫描和原图。37包合起来覆盖全部350扫描和83原图。PDF、原ZIP及阅读器二进制资源继续完整保存在完整版，Cloud不是原始交付包的替代品。

Cloud不重压缩原PNG；JSON及较长的完整单元／带读Markdown使用可逆gzip，脚本直接读取解码后的完整源。`platform_package.py expand-sources`可在包外还原精确原字节，旧expand-json入口仍可用。默认正文、原段带读与理解包使用同一最终校对层；旧理解证据使用--prior-transcription校验。每包解压文件总量严格小于29,000,000字节，为Claude API的30 MB上限留出余量。当前API每请求最多20个Skill，代码容器无网络、不能临时安装软件包；按当前单元选择包，不能依赖运行时下载补齐缺图。

本书完整仓库与 Release 按所有者最新要求保持私有，仅用于其个人阅读、校对和安装。下载需要相应 GitHub 访问权；不得据此推导对原书或第三方资料的公开再分发许可。不要把令牌写进命令行、ZIP或仓库。

## 本地完整安装

Node.js 18+，Python辅助阅读脚本需要3.9+；安装器不依赖第三方npm模块，也不联网或执行书内Obsidian插件。

```bash
git clone https://github.com/1235357/xuexiguan-agent-skill.git
cd xuexiguan-agent-skill
git checkout v2.0.2
node bin/install.mjs --agent codex --project /absolute/path/to/project
node bin/install.mjs --agent claude-code --project /absolute/path/to/project
```

| `--agent` | 项目目录 | `--global`目录 |
| --- | --- | --- |
| `codex` | `.agents/skills` | `~/.agents/skills` |
| `claude-code` | `.claude/skills` | `~/.claude/skills` |
| `gemini-cli` | `.agents/skills` | `~/.gemini/skills` |
| `github-copilot` | `.agents/skills` | `~/.copilot/skills` |
| `cursor` | `.cursor/skills` | `~/.cursor/skills` |
| `generic` | `.agents/skills` | `~/.agents/skills` |

`--target /path/to/skills`指定技能父目录；`--skill read-xuexiguan`选择技能；`--list`列出技能；`--dry-run`只预览；`--verify`核验安装目录的全部文件SHA-256、字节数及额外文件。完整复制包括原资产、隐藏文件和中文路径，安装回执另放在技能父目录的`.skill-installation`。

重复安装相同内容保持幂等。只有未被修改的受管理安装可以用`--upgrade`升级，升级前把全部旧文件与回执保存在`.skill-backups`。未管理的同名目录、本地新增／删改文件以及符号链接路径都拒绝覆盖；先保存并处理个人改动。

## npm／npx和社区目录

2.0.2 将 npm 分发与完整书籍源分开。根 package.json 继续保持 private:true；`tools/build_npm_installer.py` 生成的可发布包仅含安装器、README 和 package.json，不含任何书籍正文、扫描、批注或历史资料。实际发布完成前，不应宣称该版本可从 registry 下载。

先克隆并检出上面的版本，再从 npm 运行离线安装器：

```bash
npx --yes --package=xuexiguan-agent-skill@2.0.2 xuexiguan-skill-install --source /absolute/path/to/xuexiguan-agent-skill --agent codex --project /absolute/path/to/project
```

`--source` 是完整仓库根目录，不是仅有 SKILL.md 的目录。安装器不会下载、索要凭据或执行书内插件；未提供完整来源时会明确拒绝。完整数据在完整 Git clone 与安装目录保存，npm 缓存只保存小型安装器。旧 Git 来源 npx 命令会让 npm 打包整个大仓库，不再作为推荐安装路径。

社区安装器仍可使用 Git 来源；它有自己的版本和更新行为，本次没有重新执行其联网安装路径。

社区CLI有自己的更新行为；上面的命令宜用于新的安装目录。要保留已有本地改动并取得完整备份，用本仓库安装器。直接URL下载在社区CLI有独立下载／解压／文件数预算，完整大书用Git来源。当前支持路径以版本1.7.2的维护方文档为据；其他Agent可由该CLI选择，无需修改原语料。

## 插件市场入口

可移植入口为根`plugin.json`（Agent Plugins 1.0.0）；`skills/`在插件根。Claude叠加入口位于`.claude-plugin/plugin.json`。仓库同时提供`.agents/plugins/marketplace.json`和`.claude-plugin/marketplace.json`，两者本地来源`./`均指仓库／插件根。

在支持的Claude Code客户端：

```text
/plugin marketplace add 1235357/xuexiguan-agent-skill
/plugin install xuexiguan-agent-skill@szsdt-xuexiguan
```

ChatGPT／Codex支持的本地客户端可读取仓库市场清单；重启或刷新客户端后选择插件。公开Plugins Directory或组织工作区发布仍需相应账号、审核与权限，GitHub Release不等于已进入官方目录。本项目不添加无用途的MCP服务器、自动联网钩子或凭证接收工具。

Claude CLI在线`plugin validate`在本次环境被自动批准审核拒绝：该进程尝试向`api.anthropic.com`发送私有资料。因此没有重试或绕过，验证报告记录为blocked；已改做官方schema和本地包内容验证。

## 构建与核验

```bash
python tools/validate_distribution.py
node --test tools/test_installer.mjs
python -m unittest discover -s tools -p 'test_cloud_release.py'
python tools/build_release.py --output /absolute/path/outside-repository --kind all
python tools/build_cloud_skills.py --output /absolute/path/outside-repository
python tools/verify_cloud_release.py --assets /absolute/path/outside-repository --report /absolute/path/outside-repository/cloud-execution.json
```

构建器仅取Git已跟踪文件，构建前必须提交全部新增或修改的发布文件并保持工作区干净；构建前后核对同一个提交。每份ZIP附逐文件大小、源路径和SHA-256，`source_commit`记录构建源的确切提交；构建完成后流式重新读取每个ZIP条目并对比原字节。输出和执行报告保存在仓库外，不将ZIP反复嵌入Skill。Cloud构建要求37单元、1055段本轮带读及独立复核、每单元至少两项不同题目的真实未见应用通过严格来源与原答案核验，再验证350/83的图像集合覆盖；失败尝试仍完整保留。

Cloud执行核验器实际解压37份ZIP，在每一包中运行全37单元原文、逐段带读、旧批注、前章定义packet和证据结构读取，核对所有原答案SHA；另实跑书籍导航、页／段／原图、原笔记、4场景，以及官网两版本完整带读、读前说明、原段和全书atlas。证据结构里的声明状态按实际结果记录：保留失败尝试可能使旧结构检查器的`held_out_validation_declared`为false，严格来源验收另按不同题目的已接受案例计数。结构与字节验证均不宣称无条件掌握作者所有本意。

来源与限制记录见仓库`docs/ecosystem/sources.json`；原始内容保留基线见`docs/distribution-baseline.json`。所有引用、阅读活动、视觉校对、结构验证和理解验收分别记录，发布机制不会替代实际理解。


## 2.0.2 实测状态与上传边界

见完整仓库 `docs/DISTRIBUTION-AUDIT-2.0.2.md`。npm 安装器只向本地Agent技能目录完整复制文件，不会替账户注册 ChatGPT Skill。完整版约1 GB，仅供本地使用；OpenAI 插件 ZIP 入口应使用新增的 `*-openai-plugin.zip`，独立 Skill 入口使用 `*-cloud-skill.zip`，两者不可互换。现有第34章官方包曾在账户保存时返回422，未得到具体字段原因；因此不能将离线结构通过描述为上传已成功，也不能把未知错误归因于文件数或gzip。按自己的账户实际支持的导入入口验证。


## OpenAI 插件 ZIP 的独立标准

2026-10-13 核对官方 [插件错误参考](https://developers.openai.com/plugins/deploy/submission-errors) 和 [插件结构](https://developers.openai.com/plugins/build/plugins)：压缩 ZIP 不超过100 MB，解压不超过512 MiB，条目不超过5000，单条目不超过100 MiB；插件名与技能名组合不超过64字符。新本地校验器按这些已文档化要求做预检，不冒充平台服务端校验或公开目录审核。

完整书籍插件实测约981 MB压缩、1.02 GB解压，明确不适合此上传入口；仍完整保留为本地归档。此前 standalone Cloud ZIP 没有插件清单，不能原样投递插件 ZIP 入口。新增37个章节插件外壳只增加短名 plugin.json 和 skills/ 层级，逐文件核对原Cloud包全部字节不变；每个包保留全书文本、校对、历史与本章图像。全书图像由37个包共同覆盖，按需要选择章节，不能把未安装章节的图像说成已看过。

这些是已确认的目标入口兼容性问题，不是对先前 standalone Skill 保存422响应的根因判定。Claude Cloud包29MB预算来自Claude API要求，不能转述成ChatGPT官方限制。

```bash
python tools/build_openai_plugins.py --assets /absolute/path/cloud-assets --output /absolute/path/openai-plugins
python tools/build_openai_plugins.py --verify /absolute/path/xuexiguan-34-openai-plugin.zip
python -m unittest discover -s tools -p 'test_openai_plugins.py'
```

不要把全书原始资产放进公共npm。本轮每个新插件包仍仅用于所有者的私有Release与个人安装。


若构建使用连接器提交的远端版本而本地 commit header 不同，可向三个构建器传入 `--verified-remote-commit /absolute/path/commit-api.json`。该文件必须来自已认证 GitHub commit API 的实际读取；构建器校验准确仓库URL、SHA格式、干净本地工作区与完整 Git tree 完全相同，记录真实本地checkout SHA、远端SHA和树一致证明，不伪装Git HEAD。元数据不包含凭据。树不同或来源URL不符立即拒绝。
