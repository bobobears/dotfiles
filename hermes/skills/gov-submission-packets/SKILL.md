---
name: gov-submission-packets
description: "Use when 核对/打包政务报送材料。对照清单出缺口表、找齐文件、zip 发送。"
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [报送材料, 人大, 考察, 核对清单, zip, 公文, 政务]
    related_skills: [hybrid-office, pdf-tools, ocr-and-documents]
---

# 政务/人大报送材料包：核对 → 补齐 → 打包

## When to Use（触发条件）

- 用户给一个报送目录（人大考察材料、代表候选人材料、上级考核材料、上报卫健/财政的材料包）要求「检索 / 核对 / 打包 / 发给考察组」
- 用户提到「清单」「收回材料」「岗位考察」「现实表现材料」「人选登记表」

人大代表候选人考察材料的完整清单口径见 [references/renda-kaocha-checklist.md](references/renda-kaocha-checklist.md)。

## 标准流程

### 1. 定位目录（别信口述的目录名）

用户口述的目录名常与真实不一致。先用 `read_file` 列父目录 / `search_files(target='files')` 按关键词匹配，**不要因为精确名不存在就报「没有目录」**：

```bash
find ~/下载 -maxdepth 3 -type d -iname '*材料*' -o -maxdepth 3 -type d -iname '*人大*'
```

### 2. 读清单（.wps / .doc / .docx 都走 soffice）

```bash
soffice --headless --convert-to txt:Text --outdir /tmp/rq "/home/bobobears/路径/考察组收回材料清单.wps"
```

坑：
- **路径里的 `~` 在双引号内不展开**，soffice 会报 `source file could not be loaded`。必须写 `/home/bobobears/...` 绝对路径。
- 转换要几秒，别用默认短超时；若上一次 soffice 还挂着会静默失败，必要时加 `-env:UserInstallation=file:///tmp/lo_tmp` 换独立配置目录。
- 转出的 txt 带 BOM（`\ufeff`），读取时用 `encoding='utf-8', errors='ignore'`。

### 3. 逐项核对 → 出缺口表

把清单的「纸质版 / 电子版」分别做成两列表格，绝不能只答「文件齐了」：

| 清单要求 | 现状 |
|---|---|
| ① 人选登记表 | ✓ 有。但「主要表现」栏写**「无」**，职务级别空，推荐单位意见未签章 |
| ⑥ 个人现实表现材料 1200 字左右 | ✗ 缺 |

核对要**读进文件内容**，不只是数文件个数：

- **登记表 / 表格类 .doc**：转 txt 看空栏（写「无」等同未填）、未签章、无照片；顺便看学历学位栏 —— 填「学位：无」时就不必再要学位证书。
- **证件照**：用 PIL 校验硬指标，别靠肉眼估

```python
from PIL import Image; import os
im = Image.open(f); print(im.size, 'ratio %.3f' % (im.size[0]/im.size[1]), '%.0fKB' % (os.path.getsize(f)/1024))
```

  硬指标：宽高比 4:5 = 0.8、JPG 格式、≤5MB、文件名=人选姓名；底色（淡蓝）、正装领带、免冠正面这类**定性的用 vision_analyze 目检**。比例不对时给两种改法：补边（保高度）或裁高度，并说明裁掉哪一段。
- **意见类文件**（廉洁自律结论性意见等）：看是否要求「党组书记 + 纪检组长」双签字 —— 只有单位名+日期也算缺签字栏。
- **字数要求**（「1200 字左右」）：转 txt 后程序计数，不心算

```python
len(''.join(text.split()))
```

### 4. 用户说「我记得有」→ 扩展搜索，别守着已查目录

用户对「缺」提出异议时，按这个顺序再搜（通常就在微信归档里）：

```bash
find ~ -maxdepth 8 \( -iname '*现实表现*' -o -iname '*表现*材料*' \) 2>/dev/null
find ~ -maxdepth 5 -type f -newermt '<近几天>' \( -name '*.doc' -o -name '*.docx' -o -name '*.wps' -o -name '*.pdf' \) | grep -v '.hermes\|cache\|node_modules'
```

**微信收到的文件统一落在 `~/文档/xwechat_files/wxid_*/msg/file/YYYY-MM/`**，权限是只读（`-r--r--r--`）。找到后若要入包，先 `cp` 到提交目录再打包。

### 5. 打包并回传

```bash
cd /home/bobobears/下载/<工作目录> && rm -f <目录名>.zip && zip -r -q <目录名>.zip <目录名> && ls -la <目录名>.zip && unzip -l <目录名>.zip
```

- ZIP 放在**被压缩目录的上一层**，否则自包含；`unzip -l` 核对条目数再回复。
- 发文件用 `MEDIA:/绝对路径`。
- 回复体给「路径 + 大小 + 覆盖了哪几件」，不贴文件清单全文。

### 5.1 用户返稿「修改并重新打包」

- 改包内 .docx（精简字数/改文字）走 hybrid-office 技能的 XML 直改路线（该技能 references 下的「既有来稿 docx 的 XML 直改」），保住原作者版式；改完直接覆盖包内同名文件
- 原稿备份成「…_原稿N字_backup.docx」放**被压缩目录的上一层**，绝不能进包（否则考察组会收到新旧两稿）
- 重跑同一条 zip 命令（`rm -f` 再 zip），`unzip -l` 确认条目数不变、单文件大小变化符合预期
- 回复给「X→Y 字、A→B 页 + 包内 N 个文件」，并重申上轮未处理的缺口选项（照片比例、签字栏等），不重讲一遍全量核对

### 6. 结尾给下一步选项

缺口条目后面直接列可执行选项（① 照片裁 4:5 ② 加签字栏 ③ 起草现实表现材料），让用户点单，不要反问「需要吗」后停住。

## 改文件：保留原格式的做法（无 python-docx 时）

改动用户已有的 .doc/.docx，**必须复用原段落的 pPr/rPr，不要重新建文档**（字体/行距/网格全丢）：

- **用标准库直改 `word/document.xml`**（零版式损失、不装库）：`zipfile` 读 `word/document.xml` → 正则抽 `<w:p>` → 取一个正文段的 `<w:pPr>`与 `<w:rPr>` 当模板 → 拼新段落 → 只替换 document.xml 重写 zip（其余条目原样 copy），标题段与 `<w:sectPr>` 原样保留。
- 抽文字用 `<w:t(?:\s[^>]*)?>(.*?)</w:t>`，写 `<w:t[^>]*>` 会把 `<w:tbl>` 之类也吃进去。
- **老 .doc**：`soffice --convert-to docx` 改完再 `soffice --convert-to "doc:MS Word 97"` 转回。转出来的 txt 可能是 GBK/UTF-8 不定，**别开 `text=True`**（会 UnicodeDecodeError），读 bytes 自行解码。
- **压字数**（「1200字左右」）：保留小标题体系但把每节 3 个小点合成一段，删的是修饰语不是事；改完 `soffice --convert-to txt` 数 `len(''.join(t.split()))` 验证，别心算。
- **照片宽高比 4:5（0.8）**：优先**只裁底部**（保头顶留白，头顶留白先测：`np.where(diff.any(1))[0].min()`）。居中裁会削掉头顶，**不要用补边**（肩部本就顶到画幅边缘，补背景会出竖硬边）。
- **廉洁自律结论性意见**：模板末尾注「需加盖党委（党组）印章，并由党委书记（或主要负责同志）+ 纪委监委派驻纪检监察组组长（纪委书记）签字」→ 只有单位名+日期算缺签字栏，要在日期下补两行签字行（仿用日期段的 pPr，firstLine 改小到 1000 左右，原 5440 会把长标签顶出行）。
- 改完**必渲染验证**：`soffice --convert-to pdf` + `pdftoppm -png` + `vision_analyze` 目检重叠/越界。
- 原稿备份放 `.backup/`（隐藏目录）或上一级，**别把备份塞进提交目录**。

## 汇报风格

- 先结论（「目录实际叫 X，共 N 个文件」），再表格，再缺口，最后选项。
- 缺口用 ✗ 醒目标出并写清缺什么，不写「基本齐全」。
- 需要用户拿主意的细节（如现实表现材料 2017 字 vs 要求 1200 字）要明说落差百分比，不要替用户拍板删稿。
