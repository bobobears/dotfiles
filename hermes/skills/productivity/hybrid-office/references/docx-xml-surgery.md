# 既有来稿 .docx 的 XML 直改（零版式损失）

适用：用户拿到一份**别人排好版的 .docx**（三号仿宋、首行缩进 2 字、固定行距、大标题加粗），只要求精简字数或改写文字。

不用 python-docx 重建的原因：原稿的字体/字号/缩进/行距往往写在**每个段落的 `pPr/rPr`** 里（styles.xml 里未必有对应样式），重建会变成另一套版式；`replace_text` 又无法整段换写。直接复制原段落的属性模板，版式与原稿完全一致。

## 1. 先看结构与字数

```python
import zipfile, re
src = '/home/bobobears/路径/来稿.docx'
xml = zipfile.ZipFile(src).read('word/document.xml').decode('utf8')
body = xml[xml.index('<w:body>')+8 : xml.index('</w:body>')]
paras = re.findall(r'<w:p\b.*?</w:p>|<w:p\b[^>]*/>', body, flags=re.S)
for i, p in enumerate(paras):
    txt = ''.join(re.findall(r'<w:t[^>]*>(.*?)</w:t>', p))
    print(i, 'BOLD' if '<w:b/>' in p else '-', len(txt), txt[:40])
print(body[body.index('<w:sectPr'):][:400])   # 页边距/纸张，务必保留
```

## 2. 写新稿（工具函数 + 就地替换）

```python
import zipfile, re, shutil
src = '/home/bobobears/路径/来稿.docx'
out = '/home/bobobears/路径/目标目录/来稿.docx'
shutil.copy2(src, '/home/bobobears/路径/来稿_原稿_backup.docx')   # 备份放被提交目录的上一层

texts = [ ... 新段落文本 ... ]        # 标题段单独拎出，正文逐段

z = zipfile.ZipFile(src)
xml = z.read('word/document.xml').decode('utf8')
head = xml[:xml.index('<w:body>')+8]
body = xml[xml.index('<w:body>')+8 : xml.index('</w:body>')]
paras = re.findall(r'<w:p\b.*?</w:p>|<w:p\b[^>]*/>', body, flags=re.S)
sect  = body[body.index('<w:sectPr'):]        # 页边距、分栏原样保留
title, blank = paras[0], paras[1]            # 标题段 + 空行段照抄

# 正文段落属性从原稿某个正文段落抄来：仿宋、sz 30（=三号15pt）、firstLine 600=2字缩进
RPR = ('<w:rPr><w:rFonts w:hint="eastAsia" w:ascii="仿宋" w:hAnsi="仿宋" '
       'w:eastAsia="仿宋" w:cs="仿宋"/><w:sz w:val="30"/><w:szCs w:val="30"/>'
       '<w:lang w:eastAsia="zh-CN"/></w:rPr>')

def mkpara(t):
    t = t.replace('&','&amp;').replace('<','&lt;').replace('>','&gt;')
    return (f'<w:p><w:pPr><w:ind w:firstLine="600" w:firstLineChars="200"/>{RPR}</w:pPr>'
            f'<w:r>{RPR}<w:t>{t}</w:t></w:r></w:p>')

newxml = head + title + blank + ''.join(mkpara(t) for t in texts) + sect + '</w:body></w:document>'
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zo:
    for it in z.infolist():
        data = newxml.encode('utf8') if it.filename == 'word/document.xml' else z.read(it.filename)
        zo.writestr(it, data)
```

要点：
- 其余 zip 条目（styles/fontTable/settings/docProps）必须原样拷贝，不能只写 document.xml。
- 标题段自带 `w:ind firstLine=500` 之类居中效果的写法，照抄即可，不要"修正"成 `<w:jc w:val="center"/>`。
- 带编号的小节标题（"一、以德立身…"）在原稿里通常是**独立段落、不加粗**，新稿按同样形式落地。
- 微信收到的原件是只读（`-r--r--r--`），写目标目录里的新文件即可，别去 chmod 原件。

## 3. 必做的量化校验

```bash
soffice --headless --convert-to txt:Text --outdir /tmp/rq "$OUT"   # 抽文字
soffice --headless --convert-to pdf     --outdir /tmp/rq "$OUT"    # 看页数
pdfinfo /tmp/rq/*.pdf | grep -E 'Pages|Page size'
pdftoppm -r 90 -png -f 1 -l 1 /tmp/rq/*.pdf /tmp/rq/p1            # 渲染首页 → vision_analyze 目检
```

- 字数口径：`len(''.join(text.split()))`，**含标点**（Word「字符数（不计空格）」口径）。
- 交付报「X→Y 字、A→B 页」。
- LibreOffice 缺仿宋会用替代字体渲染成无衬线——这是本机渲染差异，不是文档错误；只要 XML 里字体名仍是仿宋就正确，不要因此去改字体。

## 4. 「1200 字左右」这类目标的压稿手法

- 目标带 1080–1320（±10%）即可，不要死磕整数；到 1260 左右就收。
- 保留大节骨架（导语 + 一至五节 + 不足与方向），**只合并节内的 1、2、3 小点**：去掉小标号，把同类句子连成一段。删整节/删掉某条实质内容是越权。
- 每节压缩约 1/4：删并列形容词、删"相关/进一步/切实"类冗词，保留具体数字、制度名、动作（谁做什么）。
- 改完再跑一遍字数，落在区间外就继续微调（每删一个分句复查一次）。

## 5. 套官方表格模板填字段（提案纸 / 登记表 / 报表类）

模板本身是 `<w:tbl>`：每个字段是单元格里的一个 `<w:p>`，「标签：」和要填的值在同一段。新增内容必须插在该段的 `</w:p>` **之前**：

```python
def fill_field(xml, label_run, value_runs):
    i = xml.find(label_run)              # 如 '>案由：</w:t></w:r>'
    assert i >= 0
    end = xml.find('</w:p>', i)          # 同一段的段落结束标签
    return xml[:end] + value_runs + xml[end:]
```

- **`<w:r>` 只能待在 `<w:p>` 里**。把 run 直接塞进 `<w:tc>`（即写在 `</w:p>` 之后）Word/LibreOffice 会静默丢掉：XML 里文字俱在、渲染出来是空白栏。症状是转出的 txt 里只有「案由：」后面一个字没有 → 一定是 run 放错了层，不是内容没写。
- 「（\ \ \ 类）」这类**用空格占位的填空**，把那串空格所在的 `<w:t>` 替换成类别名即可（保留两边的「（」「类）」）。
- 模板已有的段名（基本现状／问题分析／对策建议）本身就是段内标签：正文直接写在**紧跟标签的下一段**（把模板留的空段整段换掉），不要再加「一、基本情况」之类小标题，否则渲染出重复标题。
- 字段值 run 的字体字号照抄同段标签（`sz 28`/`32`），正文段 `firstLine=640`（三号 2 字）。
- **不要在同一个路径上边读边写**：`z = zipfile.ZipFile(p)` 之后再 `zipfile.ZipFile(p, 'w')` 会先把文件截断，随后读条目报 `BadZipFile: Truncated file header`，且原件已被破坏。目标写到另一路径（模板保持不动），或先把条目全部读进内存再写；写坏了就整段脚本从原件模板重跑，不要在坏文件上继续补丁。
