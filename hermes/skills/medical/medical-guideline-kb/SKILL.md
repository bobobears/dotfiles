---
name: medical-guideline-kb
description: 医学/政策/投资资料入库个人知识库。抓取→提取→markdown→SQLite索引。
---

# 个人知识库入库工作流

用户（金医生，全科/内科/精神科医生 + 社区卫生服务中心管理者，同时是 A 股长线投资者）有个人知识库目标。各类资料需要按固定结构入库，方便日后检索引用。

## When to Use

触发信号（命中任一即走本技能）：
- 用户发文件（PDF/DOCX/XLSX/PPT）或链接（公众号、官网、B 站 BV 号）并说"纳入知识库""存档""入库存档"
- 用户只发文件不写字——**默认就是要入库**，不要先问"要不要入库"
- 需要查库内已有资料（药品目录/医保规则/项目价格/精神障碍名单/投资笔记）
- 用户问"库里有没有 X"这类检索需求
- 用户发**就医票据 / 发票 / 处方**图片并说要"保存""作为个人健康资料"→ 走 2l：存 `~/Documents/个人健康/`，**不进** knowledge.db

不适用：单纯要我读一份文件做一次性分析、不要求存档的场合。

## 知识库结构（固定）

```
~/private_db/knowledge/
├── db/knowledge.db                    # SQLite 索引
├── medical/指南规范/                  # 医学指南/共识/规范
│   └── YYYY-标题.md                   # 结构化 markdown
├── medical/疾病知识/                  # 疾病类知识：科普解读、筛查工具（IOF/OSTA等）、患者教育材料
├── medical/药物交互/                  # 药物类（预留分类）
├── medical/心理量表/                  # 量表类（预留分类）
├── medical/卫生政策/                  # 卫健委政策/统计公报/文件解读
├── medical/运营管理/                  # 医管/医院运营方法（如医防融合落地）
├── medical/医保监管/                  # 国家医保智能监管知识库/规则库（批次规则知识点）
├── medical/应急预案/                  # 医院应急预案/管理制度汇编
├── medical/人事政策/                  # 人事/工资/离退休待遇政策（如国人部发〔2006〕60号）
├── medical/信息化建设/                # 医院信息化/弱电智能化建设方案、电子病历与版式标准
├── medical/中医药/                    # 中医课件：经方/耳穴/皮肤病等基层实用技术
├── medical/医疗服务价格/              # 省/市级价格目录与规范整合通知
├── medical/工作量统计/                # 月度公卫工作量表（md + xlsx）
├── investment/                        # 投资研究（干非医学：市场分析、投资方法论、个股研究）
└── source/                            # 原文备份（HTML/PDF/XLSX/DOCX/音视频）
```

**分类与 medical/ 的边界**：知识库不只装医学。投资/理财、泛行业研究这类内容建**平行顶层目录**（如 `investment/`），`category` 字段用目录名同名。不要塞进 `medical/` 下——混存后按分类检索药品/规则时会被无关条目干扰。

## 入库流程

### 1. 抓取文章
微信公众号文章：
```bash
curl -sL --connect-timeout 10 \
  -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36" \
  -o /tmp/wechat_article.html "<URL>"
```
**curl 返回空壳判定**（微信公众号对非微信客户端会返回 Vue 框架代码而非正文）：
- 正常文章 HTML 约 **2.9–4 MB**，含 `<div id="js_content">` 正文容器
- **空壳仅约 17 KB**（只有 `<script>`/Vue 框架，无正文）——判定方法：`wc -c` 看大小 + `grep -c 'js_content' file`（空壳里 `js_content` 只作为 JS 变量名出现在 `<script>` 里，不是 `<div id="js_content">` 容器）
- 拿到空壳时**不要继续走提取流程**（会得到 0 字符正文）：直接走下方「微信反爬」分支，请用户复制正文/截图
- **用 `text=True` 模式 curl 会丢内容**：微信公众号页面是 UTF-8 大文件，`curl ... --data` 或 Python `requests.get(text=True)` 在某些情况下只拿到几 KB。用二进制模式 `curl -sL -o file` 最可靠

### 2. 提取正文
用 Python 正则：
- 标题: `<meta property="og:title" content="...">`
- 公众号: `<meta property="og:article:author" content="...">`
- 发布时间: `var ct = "<timestamp>"`
- 正文容器: `<div id="js_content">` 开头的剩余部分，截断到 `<script`
- 清理: 去 `<br>`→换行、`</p>`→换行、去所有标签、`html.unescape`
- 去开头引导行（"点击标题下" / "点击文末"）

### 2a. PDF 文件入库（本地附件/官方文件）
用户直接给 PDF 时（如《国家基本公共卫生服务规范》整本文件）：
- `pdfinfo` 确认页数；`pdftotext -layout <pdf> out.txt` 提取（先抽几页验证有文字层，扫描件才走 OCR）
- 长文档按章节拆分入库更实用：用 form feed (`\f`) 切块 + 章节标题行匹配定位边界。**定位边界别靠猜行号**：全文按 `\f` 分页后逐页打印首行 + 特征标记（`【B】`/`第X章`/`附件`/目录点线），一眼看出页↔章映射，再按页区间 `grab(a,b)` 取。整本一份、或「正文+附件」两份都行——附件是查询目录（病种/药品清单）时单列一条更实用
- 清理：**只删页码，绝不无差别删"纯数字行"**——表格里的数字（条款数量 16/15/15/10/56、评级门槛 ≥95%、序号）本身常常独立成行或落在行尾，按"纯数字"一刀切会让表格数据**静默消失且不报错**。页码只有两个特征：① 整行只有数字**且前导空格 ≥10**（`re.fullmatch(r'\s{10,}\d{1,3}', ln)`）② 位于该页最后 3 行内。清理完必须回看含数字的表格确认数据还在
- **无边框表格的 PDF**（如《社区卫生服务中心服务能力标准》的"能力条款｜评价要点"）：`pdfplumber.extract_tables()` 返回 **0 张表**——只有文字定位、没有框线时它识别不出表格，不要据此判定"这 PDF 没表格"。改用 `pdftotext -layout` 保留列位置，并把正文**整体包进 ```text 代码块**：markdown 会把连续空格压成一个，不包代码块则两列表格错位、条款号被拆成"基本功/能"
- 表格列内换行会让左列折成两行（`1.1.1 基本功` + `能`）——这是 pdf 单元格折行，**内容完整就别硬修**，保留 layout 原样比强行拼回更不容易丢字
- 每章生成一个 md（frontmatter 齐全，正文引用块注明原文 PDF 备份路径），整本 PDF 拷一份到 `source/` 作原文备份
- 批量入库用一次性脚本循环 INSERT documents，最后 SELECT COUNT(*) 验证
- 已入库案例：2017《国家基本公共卫生服务规范（第三版）》拆为总览+13章共14条（id 7-20），文件 `medical/指南规范/2017-基本公卫规范第三版-*.md`
- **官方站下载的 PDF（如 openstd 强制性国标）常由「方正飞翔」排版**：`pdftotext -layout` 能拿到完整正文，但**封面大字**（"中华人民共和国国家标准"等特殊字体）会输出控制字符（`\u0001\u0002…`）——用 `re.sub(r'[\x00-\x1f]', '', s)` 清掉；封面信息（标准号/发布实施日期/CCS/ICS/归口部门）从官方信息页补录，并在"文档说明"里注明"封面为特殊字体无法从文本层提取，据官方信息页补录"。别因为封面乱码就以为整个 PDF 无文字层而转去 OCR。
- 浏览器下载会把文件名空格写成 `+`（如 `GB+48013-2026.pdf`）；备份进 `source/` 时改成规范名，用户目录里的原文件不必动。
- **PPT 转出来的 PDF**（`pdfinfo` 里 `Creator: WPS 演示`、页面 `960x540` 即 16:9）文字层极稀疏：89 页可能只有 ~1.8 万字符，**大量页是整页图片（病历扫描、检验单、处方照片）**。开工前先量化，不要默认它是纯文字文档：
  - 按 `\f` 切页统计每页 `len(strip())`：**0 字符页 = 纯图片页**；`pdfimages -list | tail -n +3 | wc -l` 数图片总数（89 页课件可能有 380+ 张图）
  - 文字页直接入库，图片页 OCR 后按 `===== 第 N 页 =====` → `### 第 N 页` 合入，并在"文档说明"里写明哪些页是图片
  - 只有少数关键页（≤5）需要看内容时，用 `vision_analyze` 直接看，不必起 OCR 服务

### 2b. 图文笔记 / 文档截图型文章（正文全为图片）
部分公众号文章正文是图片而非文字。先判类型：提取 `<img data-src>` 后用 `file` 看尺寸——`1080x1513` 等 A4 比例 = **文档页面截图**（如《医院各类应急预案汇编》118页预览28页）；`960x552` 等 = 图文卡片。处理：
- 提取所有 `<img data-src>` URL，curl 下载到 /tmp（`mkdir -p /tmp/artN_imgs`）
- 用本地 LM Studio 多模态模型 OCR（`http://127.0.0.1:1234/v1/chat/completions`，qwen3.8-27b@q8_0，base64 内联图片）
- **必须后台跑**：每张 1-2 分钟，28 张 ≈ 40 分钟，远超 execute_code 的 300s。写脚本 → `terminal(background=true, notify_on_complete=true)`，脚本每处理一张就写进度文件（供轮询）并增量写结果文件
- OCR 提示词：文档页用"这是一页XX文档。请完整提取图中所有文字，保持原有结构和层次（标题、条款编号、正文），不要总结、不要添加解释。"；图文卡片用"…保持原结构和层次，不要遗漏…只要原文。"
- 偶发单张 timeout，单独重试即可
- **入库前清理与标注**（重要）：① 剔除广告/引流行（"免费资料加微 xxx"、"点击阅读原文"）；② 页标记 `===== 第N页 =====` 转成 `### 第 N 页`；③ 加"文档说明"头写明原文总页数 vs 本库收录范围（如"仅公众号预览 28 页，非完整 118 页"），并提醒模板性质（署名"XX 医院"、名单为空，落地需填实际）
- **OCR 引擎选择**（按本机实测）：
  - 少量图片 / 需要先判断页面类型（≤10 张）→ **`vision_analyze` 工具**：它把图直接读进自己的上下文，不依赖任何本地服务，用来抽样确认"这页是病历、检验单、处方还是纯装饰"最快
  - 大量图片且长时间无人值守 → **本地 llama-server**（`http://127.0.0.1:1234/v1/chat/completions`），后台跑 + 进度文件 + `notify_on_complete=true`
  - 备选 → **DeepSeek API**（`api.deepseek.com/v1/chat/completions`，model=`deepseek-chat`，base64 内联，temperature=0.1，max_tokens=4000/页），key 在 `~/.hermes/.env` 的 `DEEPSEEK_API_KEY`，3 页 ≈ 10 秒
- **发图片前先查本地端口的多模态能力**：`GET http://127.0.0.1:1234/v1/models` 看 `capabilities` 是否含 `multimodal`。llama-server 启动时**没带 `--mmproj`** 就只报 `["completion"]`，此时发图片会返回 **HTTP 500**——这是能力没加载，不是模型坏了。修法：**另起一个临时实例**，不动正在跑的主服务：
  ```bash
  ~/.local/share/llama.cpp/llama-server \
    -m ~/models/qwen3.8-27b/Qwen3.8-27B-Q4_K_M.gguf \
    --mmproj ~/models/qwen3.8-27b/mmproj-Qwen3.8-27B-BF16.gguf \
    --host 127.0.0.1 --port 1235 -a qwen3.8-ocr -c 16384 -np 1 --fit on -fa on
  ```
  用 `terminal(background=true)` 起（`nohup`/`setsid` 会被守卫拒），约 40 秒就绪；选 Q4_K_M 而非 Q8_0 省内存。请求里 model 填 `qwen3.8-ocr`，OCR 跑完 kill 掉临时实例
- **本地 OCR 吞吐**：复杂页（检验单、多列表格）Q4_K_M 约 **100 秒/页**，31 页 ≈ 50 分钟——必须后台 + 每页写进度文件，不要前台干等；识别质量对印刷体检验单很好（项目/数值/单位/参考区间都能还原）
- **重复文档处理**：同一文件不同格式（PDF 扫描件 vs DOCX 文字版）到达时，先 `SELECT id, title FROM documents WHERE title LIKE '%关键词%'` 查重。若已有记录，**不重复 INSERT**——只补 `source/` 备份 + patch md 中的备份引用行（注明新增格式版本）
- **同一文件被重复发来**：微信会把同一文件缓存到不同的 `native-inputs/<hash>/` 目录，**文件名相同不代表是同一份**（两个路径下都是 `doc_xxx_标题.pdf`）。用 `sha256sum <新文件> <source/里已备份的那份>` 对比确认；哈希一致就直接回"已入库（ID xxx），本次无操作"，不要再解析/OCR 一遍。查重以哈希为准，不以文件名为准
- **官方简介/致辞类文章 vs 已在库的全文**：官方公众号发来的一篇简介，常对应库内早已入库的整本手册/指南全文。先查 title 确认——若全文已在库，**不新建条目**，改为校正已有记录元数据：`authors`/`source` 以官方发布机关为准（转载平台标注的出品方经常是错的，例：《中医医疗技术手册（2026版）》实为国家中医药管理局医政司，不是平台写的"中国中医药科技发展中心"），补 tags（如页数、版次），并在 md 备注注明"原记录系转载平台标注，已校正"。新建会导致同名两份，检索混乱。**校正必须同时改三处**：frontmatter、SQLite `documents` 行、以及 **md 正文里的元数据表**（如 `| 发布机关 | ... |` 行）——正文表格多半是从转载平台抄来的，只改 frontmatter 会留下一份自相矛盾的文档；改完 `grep -n "<旧机构名>" <md>` 确认全文零残留

### 2b2. 短技术文 + 图示增量信息（正文有字但很短，图里有正文没写的东西）

健康/康复类公众号常见的形态：**正文只有 800～1500 字**（一个操作要点或一个小技巧），但配 **4～6 张 1080×804 类示意图**（步骤图、解剖图、体位图）。判据：`js_content` 提取出的正文很短，同时 `<img data-src>` 数量 ≥3 且尺寸接近 4:3/1:1（不是 A4 比例，所以不是文档页截图）。

这类**不要因为字少就当低价值跳过，也不要因为图多就走 2b 的全量 OCR**：

1. **正文照录**，保留原文分步、时长、注意事项——八个字的临床要求（如"保持 30 秒""头前倾 30°"）一个字都不能省。
2. **每张图用 `vision_analyze` 看一遍**（数量少，不必起 OCR 服务），重点是读出正文没有的**标注文字**。下载微信图片必须带 `-A "<手机微信 UA>" -H "Referer: https://mp.weixin.qq.com/"`，否则拿不到。
3. **把图里的增量信息按位置嵌回对应步骤**，写成 `> 【配图 N】…标注「…」` 的形式。这一步是这类文章真正的价值所在：**示意图常常标注了正文省略的机理或方向**（例：正文只说"头后仰 20～30°"，解剖图里「耳石随重力移动」的标注才解释清楚为什么要这个角度）。图里有的、正文没有的，必须显式写出来并注明来自配图。
4. **配图单独备份** → `source/<YYYY-主题>-配图/步骤图N.jpg`，并在 md 引用块里注明备份路径。
5. **必须补一节「文档说明」写信息边界**——这类文章是康复师/自媒体的经验分享，**不是诊疗指南**，常见缺失：**禁忌症、适用人群、并发症处理、疗效与失败后的替代方案**。逐条写成"原文未涉及 XXX，临床施术前需自行评估"。
   这条对金医生（临床医生，会真的照着操作）是必需项，不是可选修饰：把缺禁忌症的短文存进库而不标注，等于埋一个隐患。
6. 原文末尾的系列目录（同时发布的同系列文章）可保留成一小节，供日后反向征集入库。

### 3. 生成 markdown
frontmatter 字段（必须齐全）：
```yaml
---
title: "..."
type: 指南规范
source: "<公众号/期刊>（微信公众号）"
url: "<原文URL>"
published: YYYY-MM-DD
journal: "<期刊, 卷(期): 页码>"
doi: <DOI>
authors: "<机构/作者>"
tags: ["慢性病管理", ...]
keywords: "..."
imported_at: YYYY-MM-DD HH:MM:SS
---
```
正文含引用块（来源/刊期/DOI/作者）。

### 4. 入库 SQLite
表 `documents`：id, title, type, source, url, published, journal, doi, authors, tags, keywords, category, file_path, imported_at

### 5. 验证
- `find` 确认三件套：md + html备份 + db
- SQLite SELECT 确认记录
- 报告入库摘要 + 文章核心价值要点

### 2b1. DOCX / XLSX 直接入库（微信文件、通知、名单、花名册）
用户常从微信收 .docx/.xlsx（通知、名单、花名册）要求入库。通用流程：
- **备份优先**：先 `shutil.copy2` 原文到 `source/<专题子目录>/`（同批多文件放同一子目录，如 `source/2026-安徽省中医馆骨干人才培训/`），备份名规范化（去 `(1)` 等后缀，前缀年份）
- **解析工具选择**：`python-docx`（`from docx import Document`）读段落+表格；openpyxl 读 xlsx。execute_code 的 kernel python 不一定带这两个库，**先试 import，失败退回标准库**：
  - .docx 兜底 = `soffice --headless --convert-to txt:Text --outdir /tmp/xx <docx>` 后读 txt
  - .xlsx 兜底 = `unzip -o` 后解析 `xl/sharedStrings.xml` + `xl/worksheets/sheet1.xml`（单元格 `t="s"` 查 sharedStrings 索引，`t="inlineStr"` 取 `<is><t>`，列号从 `r` 属性 A1 式引用换算），纯标准库无依赖
- **名单/花名册类**：数据行按"首列为纯数字序号"过滤；md 里放完整表格 + 各市/各单位统计；**主动检索用户本人及本站相关行**（按单位名 LIKE）加粗标注，这是此类文件对用户的核心价值
- **文件名口径 ≠ 实际范围**：名单文件名可能是某一市的口径（如"六安市…名单"）但实际含多市全量，**以表头标题和行内容为准**，md 里注明这个差异
- 三件套与 frontmatter 同 PDF 流程（type 用 培训通知/培训名单/卫生政策 等按内容定）；同批多文件各插一条 documents 记录

### 2c. 月度工作量统计 Excel（精神障碍管理公卫）

- **建表/追加的完整操作与样式基准见 `templates/月公卫工作量统计表模板.py`**（可直接运行生成当月空白表；追加数据走 smd-patient-db「完善月度工作量统计表」节的备份→load→填→save→读回→同步流程）
用户每月给一份《YYYY年M月公卫工作量统计表.xlsx》（sheet 名可能滞后，以表内"统计月份"为准）。流程：
- 列结构固定：序号/时间(Excel日期序列号, epoch=1899-12-30)/姓名/档案录入(份)/电话访视(次)/上门访视(次)/其他（含"新增N份"）
- 三件套：①原文 xlsx 备份到 `source/YYYY-MM-精神障碍管理公卫工作量统计表-原文.xlsx`；②md 写入新分类目录 `medical/工作量统计/YYYY-MM-...md`（frontmatter type=工作量统计，含明细表+月度汇总）；③INSERT documents（category=工作量统计，file_path 用绝对路径）
- 同时生成下月空白工作表：load_workbook 原文件 → sheet 改名"M月公卫工作量"、A2 改月份、清空数据行 B..G（保留 A 列序号与格式），存为 `medical/工作量统计/YYYY年M月公卫工作量统计表.xlsx`
- 空单元格多为空格占位，md 中统一显示"—"；汇总按人拆分上门访视次数并累计新增患者份数
- **新月份建表（无上月原文件时）**：参照上月文件样式重建（列宽 A6/B12/C13/D16/E13/F13/G18，行高 R1=30/R2=20/R3=36/数据行=22，标题 Arial 14b 蓝底 FFBDD7EE 跨 A1:G1，副题"统计月份：YYYY年M月"跨 A2:G2 宋体11，表头 Arial 11b 蓝底 FFD9EAF7+四边细边框，数据行序号/日期/姓名居中、姓名宋体、数字 Arial、日期 datetime+`m"月"d"日"`，预留 21 行空行带边框）。建在权威路径，同步到当月目录 `~/下载/精神障碍管理/YYYY/YYYY.M/`（**中间有年份目录层**，如 `~/下载/精神障碍管理/2026/2026.12/`；平级 `~/下载/精神障碍管理/YYYY.M/` 是废弃路径，不要新建）。后续口头汇报按 smd-patient-db「完善月度工作量统计表」节追加（备份→load→填→save→读回→同步）
- **"其他"栏简记**：新增档案记"新增N份"；纸质随访录入等非数值工作用文字记入"其他"栏（如"纸质随访录入1次"），不硬塞进数字列

### 2d. 国家医保智能监管知识库/规则库（批次规则表）
用户给《国家医保智能监管知识库、规则库》压缩包：第一批～第二十批，每批 1 份 xlsx（2 个 sheet：`规则对应知识点明细` + `知识点对应药品代码`），个别批次是 PDF 表格。

- **批次/规则名**：文件名前缀 `第X批[-N]` 是批次；引号内文字是规则名（药品区分性别使用、药品限适应症、医疗服务项目重复收费…）；无引号时取 `第X批` 之后的剩余文字
- **sheet1（知识点明细）**：表头固定在第 4 行（首列 `序号`），第 2 行标题、第 3 行空行；数据从第 5 行起，**末尾有 `合计` 行 + `备注：`/`说明：` 脚注行，必须过滤**（只保留首列为纯数字的行）
- **sheet2（代码明细）**：表头首列是 `对应知识点序号`（不是 `序号`），续行首列/名称列为空 → 表头判定要放宽（含 `序号` 且有 `代码`），数据行按"末列非空"过滤，并用上一条非空值回填 `对应知识点序号`/`药品通用名`
- **16384 列陷阱**：代码 sheet 声明的 max_column 常是 16384，openpyxl 必须 `iter_rows(min_col=1, max_col=64)` 限列，否则内存爆
- **PDF 批次**（第二批 手术项目未按规定折价收费，24 页 378 行）：用 `pdfplumber` 的 `extract_tables()` 直接还原；`pdftotext -layout` 会把名称和组别按换行拆碎，不可靠
- **输出**：每批次一份 md → `medical/医保监管/第X批-规则名.md`（frontmatter type=规则库 + 知识点明细表）；原始文件整包备份 → `source/国家医保智能监管知识库规则库/`
- **两张可检索表**（写入 `knowledge.db`，供日后按药品名/项目名/代码查询）：
  - `insurance_rules(doc_id,batch,batch_file,rule_name,rule_type,seq,item_name,detect_logic,basis,code_count,extra)`
  - `insurance_codes(doc_id,batch,rule_name,seq,item_name,code)`
  - documents 表每批次各登记 1 条（category=医保监管）
- **已入库案例**：21 批 29 个文件 → 知识点 3688 条、代码 21711 条
- 一键脚本（**幂等**，入库前按 category 清旧记录）：
  ```bash
  python3 scripts/kb_import_insurance.py <解压目录> [--dry]
  ```

### 2e. 国家医保药品目录（整本 PDF）
用户给《国家基本医疗保险、生育保险和工伤保险药品目录》PDF（如 2025年版，医保发〔2025〕33号，202页）。官方附件直链在 nhsa.gov.cn 通知页的 `module/download/downfile.jsp?classid=0&filename=<hash>.pdf`。

- **四部分 + 三个陷阱**：
  - p9-82 西药（10列，含剂型）、p83-125 中成药（9列无剂型）、p126-180 谈判西药、p181-188 谈判中成药（ZA分类）、p189-191 竞价药品（XA/XC分类，编号各自从1起！）、p192-201 中药饮片（6列双栏）
  - **凡例/目录页也有小表格**（p4-7），必须按页码+列数白名单过滤
  - **名称单元格多行有两种**：长药名被列宽折断（合并回一个名字）vs 同一编号下多个规格竖排堆叠（如 瑞格列奈二甲双胍Ⅰ/Ⅱ，拆分）。判定信号：**含≥2个不同罗马数字(Ⅰ-Ⅴ)才拆，否则一律合并**——无罗马数字的堆叠合并后仍可用 LIKE 检索到
  - **remark/pay_standard 多行是长文本折行**，`re.sub(r'\s+','',...)` 合并回一句；剂型列单值广播
- **校验基准（2025年版）**：西药唯一编号1446、中成药1335、谈判西药399+谈判中成药61=472、竞价12、饮片892（其中□单方不付116）；官方口径"谈判西药411"=399+竞价12
- **输出**：`yb_drugs(section,atc_code,category_path,class_ab,seq_no,drug_name,dosage_form,pay_standard,remark,valid_period)` 表 + `medical/医保监管/2025年国家医保药品目录-{总览,西药部分,中成药部分,谈判竞价药品部分,中药饮片部分}.md`；PDF 备份到 source
- **已入库案例**：2025年版 → yb_drugs 4853 行（含★重复剂型行）
- 一键脚本（幂等，清 yb_drugs + documents type='药品目录'）：
  ```bash
  python3 scripts/kb_import_ybml.py <pdf路径> [--dry]
  ```
- **与规则库打通**：`yb_drugs`(在不在目录/甲乙类/支付标准) × `insurance_rules`(有什么限制)，按 drug_name/item_name LIKE 联查，如度拉糖肽→谈判西药#27 + 命中二线/机构级别/适应症3条规则

### 2f. 安徽省医疗服务价格项目（省级规范整合通知）
用户要查**具体医疗项目的单价**时，数据源是省医保局官网"部门文件"栏目的规范整合通知（皖医保发〔2025〕18号/22号等），附件为 .doc/.docx 价格项目表。

- **找文件入口**：`POST https://ybj.ah.gov.cn/site/label/8888`，参数 `labelName=publicInfoList&siteId=49631971&organId=7071&pageSize=50&catId=49948391&type=4&file=/ybj/xxgk/publicInfoList_newest2020`（部门文件栏目 catId=49948391；政策解读 49948471）。返回 HTML 列表，含 `title="..."` + `/public/7071/<id>.html` 链接
- **详情页**：`https://ybj.ah.gov.cn/public/7071/<id>.html`，正文含发文字号（皖医保发〔20XX〕N号）、成文/发布日期；附件在 `/group6/M00/.../*.doc(x)`
- **表格结构**：整合表 10 列 `序号|项目代码|项目名称|服务产出|价格构成|计价单位|价格（元）|计价说明|支付分类|统计/分类`；废止表 9 列 `序号|项目编码|项目名称|项目内涵|除外内容|计价单位|价格（元）|计价说明|支付分类`；映射关系表 6 列对照（无单价，不入库）
- **解析坑**：① .doc 需 LibreOffice 转 docx（`soffice --headless --convert-to docx`）；② 表头单元格可能含内部空格（"价格 （元）"），匹配前必须去空白；③ 列名匹配要精确，`g("价格")` 会误命中"价格构成"列；④ 价格值可能是"自主定价/市定价"等合法非数字
- **输出**：`yb_price_items(docno,file,category,seq,code,name,output,price_comp,unit,price,note,pay_class,stat_cat,is_abolish)` 表 + `medical/医疗服务价格/<发文字号>.md`；20个原始附件备份到 source
- **已入库案例**：18号（综合诊查/超声/精神治疗/放疗/康复，整合217+废止279）、22号（血液等十二类，整合1861+废止1956），共 4313 条
- 一键脚本（幂等，清 yb_price_items + documents category='医疗服务价格'）：
  ```bash
  python3 scripts/kb_import_ahprice.py [--dry]
  ```
  （附件清单硬编码在 DOCS 里；新增批次时往 DOCS 加条目即可。下载偶发超时，脚本内置 3 次重试+失败跳过）
- **与药品目录/规则库打通**：`yb_price_items`(项目单价) × `yb_drugs`(药品甲乙类) × `insurance_rules`(监管限制)，按名称 LIKE 联查

### 2h. SPA 知识库站点（hash 路由 + 静态 data JS）

**识别特征**：URL 形如 `plugin.php?id=xxx:index#/route`；curl 只拿到几 KB 空壳（无正文），浏览器 `document.body.innerText` 却有内容。

**破法：抓 window 全局数据文件，不爬页面**

1. 浏览器打开目标页，读资源列表里的 `/data/` JS：
   ```python
   js("performance.getEntriesByType('resource').map(r=>r.name).filter(n=>/\\/data\\//.test(n))")
   ```
   典型分层：`data/kb.js`（页面配置/代码）、`data/library.js`（目录树+部分正文 `kw`）、`data/docs/<id>.js`（**完整正文**）、`data/evidence/*.js`（统计）
2. 直接 curl 下载这些 `.js`（静态资源，无需登录）
3. 解析：文件形如 `window.TCM_DOCS=window.TCM_DOCS||{};window.TCM_DOCS["id"]={...}` —— **必须用正则 `window\\.XXX\\["<id>"\\]\\s*=\\s*` 定位后再 json.loads**；从头找第一个 `=` 会拿到 `||{}` 片段直接失败
4. 正文两种形态要同时兼容：标准类 `items[].text`；手册类 `items[].fields[{label,text}]`

**坑**：`#/item/<itemId>` 会 404，真实路由是 `#/item/<docId>/<itemId>`；目录页 `kw` 可能为空而正文在 `docs/*.js`，别只信 library.js；教程/病例详情可能未开放（只有目录标题），要区分“目录可抓”与“正文可抓”。原始 JS 备份到 `source/<站点名>-原始数据/`。

### 2g0. 微信公众号文章反爬（环境校验 + 空壳）

微信公众号文章（`mp.weixin.qq.com/s/...`）有两层反爬，与政府站 WAF 机制不同：

**第一层：curl 返回 Vue 空壳**
- 非微信客户端（桌面 Chrome/Edge、headless 浏览器）curl 该 URL，**经常只返回 ~17 KB 的 Vue 框架代码**，没有 `<div id="js_content">` 正文容器
- 判定：`wc -c` 文件大小（正常 2.9–4 MB vs 空壳 ~17 KB）+ `grep -c '<div[^>]*id="js_content"' file`（空壳 = 0 匹配）
- **不要继续走正文提取**——会得到 0 字符

**第二层：浏览器环境校验（验证码拦截）**
- 用 headless/无登录态浏览器打开同一 URL，微信检测到非微信客户端环境，**重定向到「环境异常，完成验证后即可继续访问」验证码页**
- 验证码页特征：`document.title` 可能显示为 `🐴`（与 nhc.gov.cn icloudwaf 空页相同的指纹，但原因不同——微信是主动校验，nhc 是被动 WAF 拦截）
- **不要尝试绕过验证码**（安全策略：不绕验证机制）

**正确处理路径**（按优先级）：
1. **请用户在微信 App 里打开文章**，复制正文文字粘贴给我 → 我整理入库（最可靠，零成本）
2. **用户截图发给我**（手机微信截图，关键部分 2–3 张）→ 我用 `vision_analyze` 提取文字后入库
3. **如果文章在库内已有全文**（官方公众号常转载已有手册/指南）→ 先查 title 确认，不新建条目（见 2b 末尾「官方简介 vs 已在库全文」）

**不要做的事**：反复重试 curl（空壳是微信主动返回的，重试无效）；用浏览器硬闯验证码（触发风控，且违反安全策略）；把空壳 HTML 当正文备份到 source/（无价值，浪费磁盘）

### 2g1. 批量抓取微信公众号文章合集（多篇指南/共识）

用户发一篇「合集」类公众号文章（目录含 N 篇子文章链接），要求把**全部子文章正文**入库（不只是目录）。

**与单篇入库（步骤1-5）的区别**：批量抓取需要**先提取链接列表 → 逐篇抓取 → 合并结果 → 批量 INSERT**。

#### 1. 提取子文章链接

合集文章的 `js_content` 里用 `<a href="...">` 嵌入每篇子文章的 URL。提取方法：
```python
# 从合集正文 HTML 中提取所有 mp.weixin.qq.com 链接
links = re.findall(r'<a[^>]+href=["'](https?://mp\.weixin\.qq\.com/s/[^"']+)["']', content_html)
# 去重（同一篇可能在不同位置被引用多次）
unique_links = list(dict.fromkeys(links))
```

**坑**：
- 合集文章本身可能很长（3-4MB HTML），`js_content` 偏移量很大（如 987,205 字符处）——**先定位 `js_content` 起始位置，再在后续内容中找链接**，不要全文搜索（会命中 `<script>` 里的无关 URL）
- 链接可能是 `http://` 或 `https://`，都要处理
- 去重后才是真实篇数（153 个链接 → 130 篇唯一文章）

#### 2. 逐篇抓取（后台跑，每篇 sleep 1）

**必须用后台 `terminal` 进程**，不要在前台 execute_code 里循环（130 篇 × 3-5 秒/篇 ≈ 7-11 分钟，远超 execute_code 的 300 秒上限）。

抓取脚本要点：
```python
for i, link in enumerate(unique_links):
    # 1. curl 二进制模式（text=True 会截断大文件）
    r = subprocess.run(['curl', '-sL', '--connect-timeout', '15', '--max-time', '60',
        '-A', '<完整浏览器UA>',
        '-H', 'Accept: text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
        '-H', 'Accept-Language: zh-CN,zh;q=0.9,en;q=0.8',
        '-H', 'Referer: https://mp.weixin.qq.com/',
        link], capture_output=True, timeout=75)
    html = r.stdout.decode('utf-8', errors='replace')
    
    # 2. SPA 判定（无 js_content div = 微信新版模板，正文由 JS 动态加载）
    if 'id="js_content"' not in html:
        status = 'spa'
        # 不要重试（重试无效，SPA 是微信主动返回的模板差异）
    # 3. 验证码判定
    elif 'wappoc_appmsgcaptcha' in html or '环境异常' in html:
        status = 'captcha'
        time.sleep(30)  # 验证码触发后等 30 秒再试
    else:
        # 4. 正常提取正文（同单篇流程）
        status = 'success'
        
    # 5. 保存 HTML + txt 到 source/weixin_guides/
    # 6. sleep 1（避免触发风控）
```

**实测结果**：130 篇中 68 篇成功（52%）、52 篇 SPA（40%）、0 篇验证码。**SPA 是微信较新模板，curl 无法绕过**（浏览器也会被验证码拦截），只能找其他开源来源。

#### 3. 合并结果 + 批量 INSERT

- **合并时注意键名一致性**：样本测试和批量抓取的结果 JSON 可能用不同的键（如 `text` vs `text_file`），合并前统一字段名
- **分类统计要复核**：自动分类（按标题关键词）可能漏掉某些类别（如「呼吸系统」），入库前抽查 5-10 篇确认分类正确
- **批量 INSERT 用循环 + commit 一次**（不要每条都 commit，130 次 commit 会锁表很久）

#### 4. SPA 格式文章的补救路径

curl 拿不到正文的 SPA 文章，按优先级尝试：
1. **cmab.yiigle.com**（中华全科医师杂志官网）：URL 模式 `https://cmab.yiigle.com/uploads/guide_html/{指南名称}.html`，**只收录 2018-2019 年的旧版指南**（2021+ 的新版不在该路径）
2. **web_search 找转载源**：搜「{指南名称} 全文」，常见来源包括：
   - `99homecare.com`（PDF 直链）
   - `xa3yuanlib.yuntsg.com`（PDF 上传文件）
   - `huxijie.com`（呼吸界，HTML 全文）
   - `sohu.com`（搜狐健康，HTML 全文）
   - `cn-healthcare.com`（中国卫生网，HTML 全文）
   - `medi-guide.meditool.cn`（医典，PDF）
   - `icuguideline.com`（PDF）
3. **请用户在微信 App 里打开**，复制正文粘贴给我（最可靠，但耗时）

**不要做的事**：
- 反复重试 curl（SPA 是模板差异，不是网络问题）
- 用浏览器硬闯验证码（触发风控，且违反安全策略）
- 把 SPA 空壳 HTML 当正文备份到 source/（无价值，17KB 的 Vue 框架代码）

### 2g. 政府官网文章（WAF 反爬，如 nhc.gov.cn）
国家卫健委官网（nhc.gov.cn）用 icloudwaf：**curl 返回 HTTP 412**（JS 挑战页），**headless 浏览器返回 title="🐴"、HTML 仅57字节的空页**；`web_extract` 报 Failed to fetch；archive.org 国内多超时。绕行路径：

1. **用 `web_search`（tavily）读取栏目内容** — tavily 能读到 nhc 页面文本。搜「国家卫健委 <司局> <栏目> <年月> 通知」即可拿到**栏目列表页的完整条目（标题+日期）**，据此锁定目标文章（不必知道原 URL 对应哪篇）
2. **从权威转载源取全文** — 国家级文件常被学会（如中国老年保健医学研究会 caogr.org）、地方政府站、行业媒体全文转载。抓取后**必核对**：发文字号、印发机关、日期、章节数/结尾是否完整
3. **入库时在"文档说明"里写明**：原文链接 + 实际抓取源 + WAF 原因，避免日后误判为官网原文
4. **官方原文受验证码保护时，请用户下载 PDF 后入库**——官方站（如 openstd 强制性国标）的"下载"按钮设图形验证码，**不要绕验证机制**；把链接给用户（他输验证码只需几秒），请他下载后放入 `~/下载/知识/`，再用 2a 的 PDF 流程提取。验证码拦截不是失败，是分工。
   - **openstd 的在线预览不可用来提取正文**：`viewGbImg` 返回的是**多页缩略拼贴图**（15 页只给 4 张、内容互相重叠），OCR 出不来可靠文本——**发现是拼贴缩略就立刻停手**，直接走用户下载路径，不要在预览图上反复调 OCR。另：预览页请求必须带 `Referer: https://openstd.samr.gov.cn/bzgk/.../newGbInfo?hcno=...`，不带 Referer 只会返回标准信息页（无预览元素）。
5. **拿到正式文本后，回头核对之前基于自媒体的条目**：自媒体披露的具体数字常有错（实例：某公众号称养老护理员配比 1:4/1:5/1:12/1:20，GB 48013—2026 原文 9.2.7 为 1:5/1:10/1:15），用 patch 把旧条目的"无法证实"警告改写成逐条核对表

已入库案例（政府站 WAF）：《医养结合机构管理指南（试行）》（国卫办老龄发〔2020〕15号，nhc 栏目 lljks/c00158；经 caogr.org 转载取全文，7 章完整）；《养老机构基本规范》GB 48013—2026（openstd 预览仅低清缩略+下载需验证码 → 请用户下载 PDF → pdftotext -layout 提取 15 页全文）

### 2h. OFD 公文表格（竖排文字）解析 + 省级价格代码库 Excel
市医保局备案函等公文常用 **OFD**（电子公文标准）。它不是 PDF，是 **ZIP 容器**（`unzip -l` 可见 `Doc_1/Page/Page_N.xml` + 印章图片）。纯文字层提取不可靠（竖排表格按 XML 顺序输出会串列），必须**坐标重建**。

- **OFD 表格解析坑（竖排）**：
  1. `TextObject` 带 `Boundary` 属性（x,y,w,h）+ 带命名空间前缀的 `TextCode`（如 `</ofd:TextCode>`），正则要带前缀
  2. **竖排表格**：每列文字自上而下读，列与列之间从右往左——简单的"按 Y 分行、按 X 分列"会错
  3. 列边界要用**坐标标定**（dump 某页 x 区间内的单元格 x 值，肉眼定列带），不要靠猜
  4. **跨页行会被 y 过滤丢弃**（如序号 4/10 落在页尾/页首），要按序号连续性补齐
  5. 竖排文字拼接顺序会乱（"吸入过敏原注射免疫治"+"疗"），名称/内涵字段建议**人工按 XML 顺序 + 语义校准**，不要追求全自动
  6. 价格列通常干净（数字无串扰），可自动取
- **交叉验证**：把 OFD 提取的**项目代码**拿去 Excel 省库 `基础项目全量库` 的"地方项目代码"列查——精确匹配的是省码，查不到的多为**地方自定义码**（如亲情陪产/上门服务费/床位费），属正常
- **省级价格代码库 Excel**：`ah_price_db(sheet,seq,code,name,col1..col9,raw,imported_at)` 表存全量（4 sheet：基础项目全量库/立项指南/新增变更/停用）；code 列**优先取"地方项目代码"**（安徽本地执行码），col1/col2 存国家代码/名称备查；raw 存整行 JSON 兜底
- **输出**：`yb_price_items`（docno=发文字号，12 行备案）+ `ah_price_db`（省库全量）+ `medical/医疗服务价格/<发文字号>.md`；原文（OFD+XLSX）备份到 `source/` 各自子目录
- 入库脚本 `work/kb_import_2026price.py`（幂等：清 yb_price_items 该 docno + ah_price_db 重建 + documents 按 title+category 去重），用法：`python3 kb_import_2026price.py --dry` 先核对，再正式跑

### 2i. 市级医疗服务价格目录（多 sheet Excel → aq_price_db）
用户给安庆市医保局的《安庆市医疗服务价格目录》整本 xlsx（**31 个 sheet**）要求入库。与省级 2f 的规范整合通知（.doc 附件）不同，这是**多 sheet Excel**，主体是 `基础全量库`（~2160 数据行，按 9 大分类章节组织），另有 30 个专项 sheet（精神治疗/护理/超声检查/检验…，列结构各异）。

- **独立表 `aq_price_db`**：不追加到省级 `ah_price_db`——市级与省级的列 schema 不同（市级是三级分档价格 + 专项 sheet 列结构不统一），混存会互相污染。`aq_price_db(sheet,code,name,nei,chu,unit,price1,price2,price3,jijia,raw,imported_at)`，`sheet` 列区分来源（`基础全量库` vs 各专项名）。共入库 5064→修正后 4868 条（专项 sheet 动态表头修正后）。
- **基础全量库解析**：跳过总说明行、分类标题行（一~十一，如"七、中医及民族医诊疗类"）、重复表头行（表头在每个分类块重复出现，遇"项目名称"行重置列映射）；`△` = 非政府指导价（放开/新增/特需），共 459 项，存进价格列原样保留（不转数字）。
- **专项 sheet 表头动态检测（核心坑）**：专项 sheet 在真正的表头行**上面有标题行**（如"精神治疗类医疗服务价格表"），表头**不在第 0 行**。解析前必须在前 15 行内搜索含 `项目名称` 或 `项目编码` 的行作为表头行，列映射相对该行的列下标计算。不动态检测会把标题行当表头 → code/name 全空。
- **价格三档列映射（易错，必须验证）**：市级 sheet 的价格列名是 `市属三级医疗机构价格`/`市属二级`/`市属一级及以下`。映射必须是 **price3=三级、price2=二级、price1=一级及以下**（级别越高 price 档越大）。我第一版把 一级→price1 写反了，导致"心理治疗个体 72/77/86"被映射成 72=三级、86=一级（级别越高越便宜，明显错误）。**验证法**：抽一个项目看三档是否"级别越高越贵"（三级 > 二级 > 一级），反了就是映射写反。`find()` 的候选列表顺序也要把三级放最前，避免"三级"子串先被"一级及以下…三级"误命中。
- **幂等脚本**：`work/kb_import_aq_catalog.py`（清 aq_price_db 全表重建 + 按 title+category 去重 documents + 备份原文到 `source/安庆市医疗服务价格目录2026.10.20/`）。先 `--dry` 核对各 sheet 行数，再正式跑。
- **源路径回退**：脚本先查微信缓存原路径，不存在则回退到 `source/` 备份目录（微信缓存路径可能变化/被清理）；`shutil.copy2` 包 `try/except PermissionError` 处理只读备份。
- **输出**：`aq_price_db` + `medical/医疗服务价格/2026安庆市医疗服务价格项目目录.md`（含分类章节、专项 sheet 概览、常用查询示例）
- **查询**：`SELECT name,unit,price3,price2,price1 FROM aq_price_db WHERE sheet='精神治疗类' AND name LIKE '%心理治疗%'`；查"△"非指导价 `WHERE price1='△'`；查基础库某分类 `WHERE sheet='基础全量库' AND cat='七、中医及民族医诊疗类'`

### 2j. PPT 课件（幻灯片 PDF，含大量图片页）

WPS 演示/PowerPoint 导出的 PDF（如 960×540 或 16:9 尺寸）往往是「文字层 + 扫描图片」混合：

**判类型**：`pdftotext -layout` 后按 `\f` 分页，统计每页字符数——**<40 字符的页 = 纯图片页**（病历、检验单、处方、影像）。

先分成两种 PPT，处理路径完全不同，**先统计再决定要不要起 OCR**：

- **文字层充足型**（平均 ≥100 字符/页，如 56 页 / 2 万字符）：仅少数页稀疏、且多是章节过渡页 → **直接结构化入库，不需要 OCR**。强行起 OCR 服务既慢又易超时。
- **文字层稀疏型**（平均 <50 字符/页、大量 0 字符页）：见下方 OCR 流程。

#### 文字层充足型：把平铺文本还原成结构

PPT 转文本后是「一页一标题 + 若干要点行」平铺，`\f` 是页分隔符。按下面顺序加结构（**用正则逐行判定，别手工改**）：

| 形态 | 规则 | 转成 |
|---|---|---|
| `一、xxx` / `二、xxx` | `^[一二三四五六七八九十]、` 且长度 <32 | `## ` |
| `01概述`、`02小儿的生理特点` | `^0\d[^\d.]`（**排除数字后跟点**） | `### ` |
| `10小儿推拿常用穴位-头`（每页标题带两位页号前缀） | `^\d{2}([^\d.].{0,30})$` | `### `，页号可保留作定位 |
| `04推拿治疗 - 风寒泄泻` | `^0\d\s*[^\s]{2,4}\s*[-－]\s*` | `#### ` |
| `l 某个要点`（PPT 项目符号被转成字母 l） | `^l ` | `- ` |

**三个必踩的坑**：

1. **`^\d{2}\.` 是正文条目不是标题**——穴位列表是 `10.风池：后头部…`、`12.四横纹：…`，用 `^\d{2}` 一刀切会把二十多个穴位名全变成标题。判定必须要求两位数字后面**紧跟非数字非点号**的字符。
2. **跨行标题会被截断**：原页标题 "二、小儿推拿在儿童泄泻中的应用" 在幻灯片里折成两行，文本层只剩 "二、小儿推拿在儿童泄" → 转成 `##` 后是半句话。**所有 `##` 级标题都要回原文核对是否完整**，缺的手工补齐（这类截断不会被任何正则发现）。
3. **并排格子会挤成一行**：一页四宫格（如"病因病机：感受外邪 / 内伤饮食 / 脾胃虚弱 / 脾肾阳虚"）转出来是 `1. 感受外邪      02   内伤饮食` 这种混排。要按语义重组成"**小标题 + 正文**"四段，不要保留原样（否则检索"脾胃虚弱"会命中一条读不通的行）。

另：原 PPT 常把同一标题在多页重复（如"09常用手法"连续 7 页各讲一个手法），转换后会生成多个同名 `###` → **只合并相邻且中间无内容的重复标题**，中间夹着内容的同名标题要保留（合并会把内容错位）。

**处理**：
1. 文字页直接提取（保留页码标记 `**P42**` 便于对照）
2. 图片页 `pdftoppm -f a -l b -r 120 -png` 渲染 → 逐页 OCR
3. **OCR 服务坑**：主 `llama-server`（1234，纯文本模型）未加载 mmproj，`/v1/models` 的 capabilities 只有 `completion`，发图片会 HTTP 500。需**另起临时实例**：
   ```bash
   terminal(background=true, command="~/.local/share/llama.cpp/llama-server -m ~/models/qwen3.8-27b/Qwen3.8-27B-Q4_K_M.gguf --mmproj ~/models/qwen3.8-27b/mmproj-Qwen3.8-27B-BF16.gguf --host 127.0.0.1 --port 1235 -a qwen3.8-ocr -c 16384 -np 1 --fit on -fa on")
   ```
   就绪判据：`/v1/models` 返回 `capabilities: ["completion","multimodal"]`（约 40 秒加载）。**用完 kill 释放内存**（Q4_K_M 约 17GB）。
4. 每页约 50-160 秒，31 页约 40 分钟 → 必须后台跑 + `notify_on_complete=true`，脚本写进度文件供轮询
5. **超时重试用“切图”**（关键经验）：复杂版式（左图+右表）单页易超时（约 168 秒返回 0 字）。把图用 PIL 切成**左右两半**（各约 800×900）分别 OCR，再拼回 `[左半]/[右半]`。切图后成功率显著提升，且文字更完整（实测 11 页超时页全部补回）
6. `vision_analyze` 也可用，但逐页调用会把图灌进上下文，**仅用于抽检质量**（判断某页是否真有文字），不用来批量
7. **杀进程勿用 `pkill -f "port 1235"`**——会匹配到执行命令的 shell 自身而自杀；用启动时返回的 PID `kill <pid>`

**病历类提示词**：`这是一页医学讲座PPT的截图，内容可能是病历、检验报告单、处方或影像图片。请完整提取图中所有可见文字内容，包括姓名栏（若有遮挡可写"涂马赛克"）、检验项目与数值、处方药物与剂量、日期等。保持原有结构。不要总结、不要添加解释。若某区域无文字，用[图片]标注。`

**入库结构**：说明头（课件信息+结构+OCR 覆盖率）+ 按页码顺序合并文字页/图片页 + 病案部分标注"（图片页）"。已入库案例：《浅谈经方临床应用》（89 页，51 页文字层 + 31 页病案扫描件 OCR）。

### 2k. 视频/音频内容（B站、播客）

用户发 BV 号/视频链接说"纳入知识库"时走这条。**核心链条**：B 站 view API 验证 bvid + 看 `subtitle.list` 判断有无字幕 → BBDown `--audio-only` 下音频 → 无字幕时用**硅基流动 ASR**（`FunAudioLLM/SenseVoiceSmall`，ffmpeg 切 180 秒分段 + 3 并发，18 分钟音频 25 秒转完）→ 清洗同音字错（长新科技→长鑫存储、Vs→VIX）→ 重组成结构化 md → 手工 INSERT（非医学类走平行目录）。

**三个必踩的坑**（完整流程、ASR 错误对照表、字段名清单见 `references/video-audio-ingest.md`）：① BBDown 1.6.3 **没有 `--audio-format` 参数**；② 本地 Whisper 模型下不动（media 1.42GB 但实测带宽仅 338KB/s，换源无效），不要浪费时间；③ `documents` 表**没有 `word_count`/`created_at`**，INSERT 前先 `PRAGMA table_info(documents)`。

### 2l. 个人就医票据 / 处方 → `~/Documents/个人健康/`（不进知识库 DB）

个人与家人的就医档案是**另一套目录**，不要写进 `~/private_db/knowledge/`（那是资料知识库，不是病历）：

```
~/Documents/个人健康/
├── _索引.md                      # 一行一条：日期 | 医院 | 主题 | 文件名
├── 票据/                         # 原件：YYYY-MM-DD_医院_类型_票据号.jpg
└── YYYY-MM-DD_医院_主题_姓名.md    # 结构化记录
```

- 每新增一份就更新 `_索引.md` 一行；属私人资料——不推送、不上载、不进对外报告 / cron 输出
- **票据 OCR**：整图先读抬头（医院/姓名/票据号/金额），**明细表必须按 region 裁剪放大再读**——整图缩到 600px 宽时十几列表格会糊成一片；「规格」列 = 单剂单味克数（不是总量、不是剂数）；红章盖住的单元格写「未辨」，不脑补
- 报告前先逐项加总核对票面合计，数字对上再下结论
- **剂量 / 剂数推算**（票据不含处方笺时）：① 多数规格为 10g 则其余按 10g 推，用 `金额 ÷ 10` 折元/g 看是否落在该药常见单价区间交叉验证；② 剂数用「代煎服务费 ÷ N」得整元/角级单价（代煎常见 3~5 元/剂）反推，先试 7 剂（中药常规疗程）；③ 每剂总重 = 味数 × 单味克数，药材费 = 合计 − 代煎费
- **推算值必须带标记**：md 表里写 `10g*`，正文写明「推测 N 剂，以处方笺为准」。金医生要求能推就先推，但推算值绝不能和票面原文混为一谈
- **组方识别**：用药味集合对经典方（参苓白术散 / 半夏厚朴汤 / 柴胡-枳壳对药…），md 写「方剂判断：X + Y 加减」+ 逐味「组方归属 | 功用」；「(集)」= 集采中药饮片；代煎一般每日 1 剂、早晚分服
- 列结构、单价参考区间、记录模板见 `references/personal-health-receipt-archive.md`

## 关键脚本

`scripts/kb_import.py` — 一键入库脚本。用法：
```bash
python3 scripts/kb_import.py <正文txt路径> <元数据JSON路径> <类别> <文件名>
```

`scripts/kb_import_insurance.py` — 医保智能监管规则库批次入库（xlsx/pdf → md + insurance_rules/insurance_codes）。

```bash
# 先 dry-run 核对解析结果，再正式入库
python3 scripts/kb_import_insurance.py <解压目录> --dry
python3 scripts/kb_import_insurance.py <解压目录>
```

`scripts/kb_import_ybml.py` — 国家医保药品目录整本 PDF 入库（→ yb_drugs + 5份md）。

```bash
python3 scripts/kb_import_ybml.py <pdf路径> --dry   # 先核对各部分计数是否对上官方数字
python3 scripts/kb_import_ybml.py <pdf路径>
```

`scripts/kb_import_ahprice.py` — 安徽省医疗服务价格项目入库（下载附件→.doc转.docx→解析→yb_price_items + md）。

```bash
python3 scripts/kb_import_ahprice.py --dry   # 先核对行数/单价，再正式入库
python3 scripts/kb_import_ahprice.py
```

`work/kb_import_2026price.py`（在 `~/private_db/knowledge/work/`，非 skill scripts/）— OFD 备案函 + 省级价格代码库 Excel 入库（→ yb_price_items + ah_price_db + md）。

```bash
python3 ~/private_db/knowledge/work/kb_import_2026price.py --dry
python3 ~/private_db/knowledge/work/kb_import_2026price.py
```

`work/kb_import_aq_catalog.py`（同上，在 `~/private_db/knowledge/work/`）— 安庆市医疗服务价格目录 31-sheet Excel 入库（→ aq_price_db + md，见 2i）。专项 sheet 表头动态检测 + 三级价格列映射。

```bash
python3 ~/private_db/knowledge/work/kb_import_aq_catalog.py --dry
python3 ~/private_db/knowledge/work/kb_import_aq_catalog.py
```

依赖：`openpyxl`、`pdfplumber`（PDF 解析需要）、`python-docx` + LibreOffice `soffice`（.doc/.docx 价格表解析）。
OFD 解析用 Python `zipfile` + `xml` 标准库（无额外依赖）；`openpyxl` 读 Excel 省库。

## 注意

- 本机网络受限：DNS 可能不可用，必要时用 `host <domain> 8.8.8.8` 解析 IP + `--resolve` 直连
- 微信文章大（3-4MB），正文提取后通常 8-12K 字符
- 用户偏好：入库后报告文章核心价值（对金医生工作有用的要点）；但**极简类提问（有/没有）不要写成长报告**
- **任务收尾必须明确说一句结论**（金医生要求「以后结束了，说一句」）：回复末尾写「**已完成**」「**入库结束**」这类明确语句，不要让他自己判断是否已经收尾
- 用户只发文件/链接、不写字或只写"纳入知识库管理" → **直接走流程入库**，不要先问"要不要入库"
- 用户问"进展如何"却没点名文件 → **先确认对象**（回看上一轮处理的是哪篇、他最近一次发的是哪个），不要拿目录里最新修改的文件当答案；答错对象他要多花一轮纠正
- 查医保规则要点：`sqlite3 ~/private_db/knowledge/db/knowledge.db "SELECT batch,rule_name,seq,item_name,detect_logic,basis FROM insurance_rules WHERE item_name LIKE '%药品名%'"`；查该药全部医保代码：同上换 `insurance_codes.code`
- 查某药是否在目录内/甲乙类/支付标准：`... "SELECT section,class_ab,seq_no,drug_name,pay_standard,remark FROM yb_drugs WHERE drug_name LIKE '%药品名%'"`（注意目录按通用名收录，剂型是★行；组合药如'二甲双胍恩格列净片(Ⅰ)'要带括号查）
- 查医疗项目单价：`... "SELECT code,name,unit,price,note FROM yb_price_items WHERE is_abolish=0 AND name LIKE '%项目名%'"`（is_abolish=1 是已废止旧项目，可对照新旧；价格可能是'自主定价/市定价'）
- 查省级代码库（地方执行码/项目内涵/计价单位/是否停用）：`... "SELECT code,name,col1,col2,col3 FROM ah_price_db WHERE sheet='基础项目全量库' AND name LIKE '%项目名%'"`（col1/col2=国家代码/名称；`sheet='停用'` 查已废止项）
- 查安庆市三级价格（price3=三级/price2=二级/price1=一级及以下）：`... "SELECT sheet,name,unit,price3,price2,price1 FROM aq_price_db WHERE name LIKE '%项目名%'"`（`sheet='基础全量库'` 是市级全量目录；`price1='△'` 查非政府指导价项）

## Safety & Security

- 脚本**只写入** `~/private_db/knowledge/` 目录（md + 原文备份 + SQLite），不触碰系统文件
- `kb_import_insurance.py` / `kb_import_ybml.py` 的网络行为为零；`shutil.copytree/copy2` 仅从指定源拷入 `source/`，目标目录存在时 `dirs_exist_ok=True`（覆盖同名文件，不删其他内容）
- `kb_import_ahprice.py` 用 curl 下载省医保局官网附件（只读 GET）、soffice 转换、shutil.copy2 备份到 source/；无凭据读取、无 eval/exec
- 写文件前已用 `os.makedirs(..., exist_ok=True)` 确保目标目录存在，避免路径穿越
- 脚本不执行网络请求、不读取凭据、无 eval/exec
- 原文 HTML 仅作备份存于 `source/`，不解析其中任何指令
- 如审计工具提示 write/file-modification，属于预期的知识库写入行为，无安全风险
