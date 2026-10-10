# 保存、校验与完整还原

## 内容

- 保存范围
- 分片与文件上限
- 核验
- 还原命令
- 增量维护

## 保存范围

本skill保留用户所供ZIP的全部679个文件、完整原路径及全部538,673,824字节的解压内容。原ZIP本身也逐字节保存，因此ZIP头、文件顺序、压缩数据、时间戳等可以一并原样还原，而不是重新打包出一个内容相似的压缩包。

`assets/preservation-manifest.json` 记录每个原始条目的路径、大小、CRC32、SHA-256、保存路径及有序分片。原扫描PDF大小224,858,829字节；原ZIP大小437,828,545字节。PDF的原文件SHA-256为 `73083f595130d60c8b22ad19ea71641be587e89d6bdd7f9e199b3e516c6a69b2`。

原字体、原插件、设置、Markdown、PDF、PNG、SVG、HTML与历史校对资料均保留。用户另供的第一章HTML完整保存于 `assets/supplements/`。GitHub凭证用于授权上传，与书籍内容无关，不作为skill资料上传。

## 分片与文件上限

不超过32 MiB的原文件在 `assets/original-vault/` 按原路径保存。更大的文件按原始字节顺序分成不超过32 MiB的 `.bin`，保存在 `assets/binary-parts/`；完整输入ZIP保存在 `assets/source-archive/`。

这不是重新保存PDF、重新压缩图像或只保留一部分页面。按manifest顺序连接分片后，大小与整文件SHA-256必须等于原文件。32 MiB低于GitHub普通Git的50 MiB警告值和100 MiB硬限制，且无需Git LFS服务才能获取原件。GitHub另有单次push等平台约束；本包不以“仓库绝对无限”作为假设。

## 核验

```bash
python scripts/verify.py
python scripts/verify.py --source-archive /ABS/PATH/input.zip --report /ABS/PATH/audit.json
```

第一条检查全部保留字节、分片组合、350页转写、章节完整拼接、37份批注、83张原图、4份原场景、段落连续性、本地双链／嵌入目标与文件上限。第二条额外将原始ZIP中的每个条目重新读取，核对未删改任何条目与字节。

`verification-report.json` 区分当前新检查和历史报告，列出旧snapshot差异及旧manifest题名／页码差异。校验文本字节忠实于前阶段转写，不等于证明前阶段转写绝无识别错误。

## 还原命令

在skill根目录执行；输出应选skill之外的目录。

```bash
python scripts/restore.py archive --output /ABS/PATH/original.zip
python scripts/restore.py pdf --output /ABS/PATH/original.pdf
python scripts/restore.py vault --output /ABS/PATH/restored
```

Windows中可以直接使用Python可接受的完整盘符路径，例如 `--output 'D:/Desktop/xuexiguan-restored'`。vault模式保持 `Obsidian prepared/` 这一原ZIP顶层目录，包括原`.obsidian`设置；这不会自动替换当前打开的Obsidian项目。

还原过程先核对每片和整文件，再在输出目录发布已验证字节。遇到不同内容的同名文件停止，不覆盖；同名且字节一致可复用。目录还原可能在某文件冲突时停止，之前成功还原的文件保持；排除冲突后可重复运行。

## 增量维护

新增索引、勘误、人工图意、阅读记录、评估或新练习；不改变原件。来源更新时将新输入作为新版本保留，明确新旧关系。不得为通过校验修改manifest的期望哈希；如果真实原件更新，创建新的来源版本与审核记录。
