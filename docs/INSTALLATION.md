# 学习观完整原书与 Agent 带读：安装与发布

## 2.0.5 已发布分发包（正文来源 2.0.4）

正式附件见 [v2.0.5 Release](https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v2.0.5)。本次只修复分发包装和入口说明，正文来源仍为 **2.0.4**。保留全部37单元、350页文字、历史记录及私有原件，不以摘要替代正文，不覆盖旧发行附件。

- **Plugin ZIP 制品（创建与更新必须分开）**： `xuexiguan-learning-v2.0.5-chatgpt-plugin.zip`。包内为根 `plugin.json` 加 `skills/read-xuexiguan/SKILL.md`。New Plugin 是新建流程，不等于更新既有插件；不得为本次升级再次创建副本。既有插件必须通过已授权的更新接口，以现有插件ID和当前release ID进行受保护更新并读回。包内保持技术名称 `xuexiguan-learning-github-bridge` 只是身份一致性检查，不能把同名ZIP上传自动视为更新。本构建器只生成本地制品，不创建或更新托管插件，不改变分享范围。
- **明确支持独立 Skill ZIP 的 Skills 入口**：使用 `read-xuexiguan-v2.0.5-standalone-skill.zip`。包内为 `read-xuexiguan/SKILL.md`；不能原样用于 Plugins。具体账户的入口支持仍需实际验证。
- 历史 `read-xuexiguan-v2.0.4-web.zip` 是独立 Skill 包，名称中的 web 不代表能在任何网页上传入口导入。旧文件及哈希保持不变。

**当前阻塞与验收边界：**已确认历史 standalone Skill 包缺少 Plugin 清单。但将完整托管2.0.4的2154文件按正确Plugin格式重新打包后，网页实际导入仍失败。因此此修复只解决缺少明确Plugin发行制品的问题，不宣称解决全部网页错误。GitHub 2.0.5 已发布；网页端到端导入、回读内容及调用仍须分别验证；离线通过不等于账户导入成功，也不保证每轮自动触发。

### 固定正式Skill制品与已跟踪外壳

新 `tools/build_whole_book_distribution.py` 从私有正式v2.0.4发行附件读取完整Skill，使用已跟踪的三个原样外壳文件，不再依赖未跟踪的托管tar快照。`packaging/source-lock.json`固定asset ID638105125、压缩10155619字节、SHA256 `66dce7b1b0e9cf85527fc27943ec4de2eeaeb27d3a414169a32500941cc6d85e`、完整文件清单摘要及三个外壳哈希。原样映射2151个正式源文件并添加现有plugin.json、兼容plugin.json、SCOPE.md，已独立证明与2154文件旧托管包对应文件逐字节相同。

构建器只做本地标准库校验与打包，不执行语料脚本，不联网、不上传、不创建插件；CLI不接受任意URL、外壳目录或替代源哈希。插件外壳分发版本2.0.5；全部2152技能文件保留2.0.4原始字节，包括旧来源清单与范围说明。私有正式源ZIP必须另行通过已有授权取得，不将正文或ZIP提交到此变更。

```
python tools/build_whole_book_distribution.py --official-skill-archive /absolute/path/read-xuexiguan-v2.0.4-web.zip --target chatgpt-plugin --output /absolute/path/new-output
python tools/build_whole_book_distribution.py --official-skill-archive /absolute/path/read-xuexiguan-v2.0.4-web.zip --target standalone-skill --output /absolute/path/new-output
python -m unittest discover -s tools -p 'test_whole_book_distribution.py' -v
python -m unittest discover -s tools -p 'test_download_official_skill.py' -v
python -m unittest discover -s tools -p 'test_distribution_ci_guard.py' -v
python tools/verify_whole_book_integration.py --official-skill-archive /absolute/path/read-xuexiguan-v2.0.4-web.zip
```

结构/下载安全/事件测试使用明确隔离合成夹具，不联网、不读取私有正文、不证明真实语料完整。真实集成命令使用固定正式源，缺文件或哈希不符非零退出，不跳过；独立构造全量预期映射，验证37单元、350页、1055段路径和全部文件。重复构建只证明同一本地运行时的ZIP哈希相同，跨运行时仅承诺文件级内容，不能承诺zlib/宿主镜像变化后压缩字节不变。

### 只读CI与实际运行记录

`.github/workflows/distribution-check.yml`仅允许本私有仓库指定开发分支的push和指向main的同仓库PR，使用精确head SHA、非cone锚定稀疏目录、固定官方action提交、Python3.12.14及 `contents: read`。不新建secret/token、不启用缓存、不上传artifact、不发布、不合并。源下载仅该步骤使用平台已有短期token，跨源重定向剥离Authorization；只允许已指定GitHub API路径和单一HTTPS Release分发host，大小、时间及重定向数受限。实际代码与源锁必须独立审阅。

2026-10-15，精确 head `de31826222da690bb60f96abc9fa37c090184241` 的 [CI 运行 38796504669](https://github.com/1235357/xuexiguan-agent-skill/actions/runs/38796504669) 和 [CI 运行 38797208289](https://github.com/1235357/xuexiguan-agent-skill/actions/runs/38797208289) 均已完成且结论为 success。这些是指定开发 head 的运行，不是 main 合并后新触发的运行。后续变更仍须精确差异独立审阅、授权核对及对应版本验证；每次重定向都须先通过严格来源校验才可访问目标。来源诊断只输出固定字面值，不记录URL、签名查询或token。未知来源不会被访问，不处理其二进制正文或启动构建。底层读取HTTP头可能预取字节，因此不宣称网络零正文接收；普通异常清理自有临时文件，进程被强制终止时可能保留私有临时文件至runner销毁，但不会发布输出路径或继续构建。未知host、权限拒绝、源包缺失或CI缺失应失败，不能扩权或换来源。两个必要job的conclusion必须严格为success，跳过不算通过。原始完整仓库再生成和旧全套回归仍未由此最小CI覆盖，真实ChatGPT网页导入仍须独立验收，不能由已发布状态或CI通过推导成功。

### 已文档化的插件容量边界

依[OpenAI插件错误参考](https://developers.openai.com/plugins/deploy/submission-errors)：压缩100MB、解压512MiB、5000条目、单条目100MiB。构建器采用100,000,000字节作为保守压缩边界，拒绝不安全路径、重复/归一化冲突、链接、特殊条目及市场清单，并读回全部文件。没有依据将EGM项目自己的256文件回归限制用于本书。小于这些上限仍不能解释或排除网页导入错误。


## 历史2.0.4独立Skill制品（不用于Plugins）

历史`read-xuexiguan-v2.0.4-web.zip`仅属于独立Skill格式，必须在明确支持该格式的Skills入口单独验证，不能上传到Plugins或作为既有插件更新。它包含一个`read-xuexiguan`：全部37正文、最新带读、旧批注和历史MD/JSON为普通明文文件。直接读`references/web-reading-index.md`，不需要CLI、gzip或Obsidian协议。网页包不含PNG/PDF/完整扫描；83原图与2历史截图的原路径、字节数、SHA-256和私有链接在`references/remote-original-images.json`。获取原图后才可声称视觉核验，无法访问时应明确证据缺失。

2.0.3含图ZIP实际被账户拒绝，显示25MB错误；其生成YAML也另有未引用冒号缺陷。旧制品不覆盖，不推荐安装。仅去图并修复YAML的候选ZIP为10,132,203字节，解压43,557,855字节，2026-10-13实际显示“Skill uploaded”。不能据此前错误推断25MB解压总量限制；最终2.0.4制品仍须独立账户核验。

完整约1GB原资源继续下载私有v2.0.2完整附件，旧80附件保留。私有v2.0.4只提供历史独立Skill ZIP、清单与审计说明；下文2.0.2章节包和npm为原发行说明，不能推定npm版已经发布。构建测试依赖PyYAML与jsonschema（`tools/requirements-build.txt`）；阅读脚本仍仅用Python标准库。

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

