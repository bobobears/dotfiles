# 视频/音频内容入库（B站、播客）

用户发 BV 号或视频链接说"纳入知识库"时走这条。核心难点是**无字幕时怎么拿到可靠文本**。

## 1. 验证 + 拿元信息

```bash
curl -sL -A "<完整浏览器UA>" -H "Referer: https://www.bilibili.com/" \
  "https://api.bilibili.com/x/web-interface/view?bvid=BV1xxxxxxxxx"
```

返回 `data` 里的 `title / owner.name / duration(秒) / pubdate / stat / pages[]`；**关键是 `data.subtitle.list`**：
- `list: []` → **无字幕**，必须自己转写（最常见）
- 非空 → 直接有 CC 字幕，下载即可

> 校验 BV 号真假只需看 `code`（0 = 存在）；返回 `code: -400` / `-404` 说明号不对，先问用户而不是继续找。

## 2. 下载音频（BBDown）

```bash
export PATH="$PATH:$HOME/.local/bin"   # BBDown 在 ~/.local/bin，默认不在 PATH
BBDown BV1xxxxxxxxx --audio-only       # 仅音频流
BBDown BV1xxxxxxxxx --sub-only         # 探字幕（输出"总计 0" = 真没有）
```

**坑**：BBDown 1.6.3 **没有 `--audio-format` 参数**，写了会报 `Unrecognized command or argument`；音频格式由默认流程决定（m4a）。未登录也能下（部分清晰度受限，音频够用）。

## 3. 转写：用云 ASR，不要本地 Whisper

**本地 Whisper 的模型下载在本机不可行**：medium 是 1.42GB，而 `openaipublic.azureedge.net` 与 `hf-mirror.com` 实测都只有 **338 KB/s**（同为出口带宽问题，换源无效），要 1-2 小时；本地只有 `tiny` 时中文专业术语识别质量不够。

**走硅基流动 ASR**（key 在 `~/dsa/.env` 的 `LLM_SILICONFLOW_API_KEY`）：

```python
# POST {base}/audio/transcriptions   base = https://api.siliconflow.cn/v1
# multipart/form-data: model=FunAudioLLM/SenseVoiceSmall, file=@xxx.m4a
```

**分段并行流程**：

```bash
ffmpeg -y -i full.m4a -f segment -segment_time 180 -c copy seg/p%03d.m4a
```

然后 `ThreadPoolExecutor(max_workers=3)` 并行提交，按段名排序拼接。

**实测：18分48秒音频切 7 段，并行提交 25 秒跑完，5650 字，准确率很高。** 不要一次性传整段长篇（易超时/超限）。

## 4. 转写稿必须清洗后才能入库

SenseVoice 对**专有名词、英文缩写、单位**系统性识别错误，**必须对照上下文逐项修正**；不修正的词条日后检索不到：

| 识别错 | 正确 | 类型 |
|--------|------|------|
| 长新科技 / 长薪 | 长鑫存储 | 企业名 |
| 恐慌指数 Vs | VIX | 英文缩写 |
| 钠指 | 纳指 | 同音 |
| 美盎斯 | 美元/盎司 | 单位 |
| 韩国宗指 | 韩国综指 | 简称 |
| 宽级 | 宽基 | 同音 |
| B险资产 | 避险资产 | 同音 |

另：ASR 会插入表情符号（😡/😊）和碎句（"最近一。只拿着股票"），按语义重组成完整句。

## 5. 整理成结构化文档（不是丢口语稿）

音频转写稿是口语，直接存价值低。**按内容重组成：核心结论 / 背景 / 分论点逐节（带数据）/ 可复用框架表格 / 操作要点**。保留作者全部数据和观点，但去掉口语转场；**末尾必须标注"仅供交流，不构成投资建议"**（原文有声明时照录）。

## 6. 入库

- **`documents` 表实际字段只有**：`id, title, type, source, url, published, journal, doi, authors, tags, keywords, category, file_path, imported_at`。**没有 `word_count`、`created_at`**——写 INSERT 前先 `PRAGMA table_info(documents)` 确认，不要凭印象拼列名（会报 `no column named word_count`）。
- `kb_import.py` 把文件固定写到 `medical/{category}`，**非医学科目（investment 等）不要用它**，直接手工 `INSERT` 到平行目录。
- **原文备份三件都要存**：音频（m4a）+ 原始 ASR 转写 txt，文件名带 BV 号（如 `BV1xxx_标题（音频）.m4a`），存 `source/`。
- 查重按 `WHERE url LIKE '%BV1xxx%'`，不按标题。

## 已入库案例

B 站《A股跌到3500点，现在能买了吗？5个指标打分》（18分48秒 → 5650 字口语稿 → 11.7KB 结构化 md，id=147，category=investment）。
