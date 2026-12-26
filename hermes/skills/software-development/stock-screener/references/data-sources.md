# A股数据源API参考

## 腾讯行情 API (qt.gtimg.cn) — ✅ 可用

```bash
# 批量查询，最多约200只/次
curl 'https://qt.gtimg.cn/q=sh600519,sz002039,sz301392' -H 'User-Agent: Mozilla/5.0'
```

### 返回格式

每行一条，`~` 分隔，`v_{code}="51~name~code~..."`

| 索引 | 字段 | 单位 | 示例(002039) |
|------|------|------|-------------|
| 3 | 现价 | 元 | 18.78 |
| 4 | 昨收 | 元 | 19.03 |
| 5 | 今开 | 元 | 19.16 |
| 6 | 成交量 | 手 | 72161 |
| 29 | 时间戳 | yyyyMMddHHmmss | 20260626161421 |
| 30 | 涨跌额 | 元 | -0.25 |
| 31 | 涨跌幅 | % | -1.31 |
| 32 | 最高 | 元 | 19.31 |
| 33 | 最低 | 元 | 18.70 |
| 38 | 换手率 | % | 1.69 |
| 39 | 市盈率 | — | 12.60 |
| 44 | **流通市值** | **亿** | **80.30** ← 筛选核心字段 |
| 45 | 总市值 | 亿 | 80.30 |
| 46 | **量比** | — | **1.84** ← 筛选核心字段 |

- 编码：gbk
- 分隔：`v_code="..."` — 按 `="` 分割取右侧去 `";`，再按 `~` split
- 空字段为 `""`（两个`~~`相邻）
- 响应包含较多无用字段（买卖盘口等），但解析只需关注上述索引

### 代码前缀规则

- `6` 开头 → `sh`（上交所主板/科创板）
- `0` 开头 → `sz`（深交所主板）
- `3` 开头 → `sz`（深交所创业板，含 300/301）
- `68` 开头 → `sh`（科创板）
- `8`/`4` 开头 → `bj`（北交所，筛选时建议排除）

---

## 新浪股票列表 API (vip.stock.finance.sina.com.cn) — ✅ 可用

```bash
# 上海A股
curl 'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeDataSimple?page=1&num=10000&sort=symbol&asc=1&node=sh_a'
   -H 'User-Agent: Mozilla/5.0' -H 'Referer: https://finance.sina.com.cn/'
```

### 返回格式

```json
[{"code":"600000","name":"浦发银行"},{"code":"600004","name":"白云机场"},...]
```

- 编码：gbk
- 节点：`sh_a`（上海主板+科创）、`sz_a`（深圳主板+创业板）
- 一次最多返回10000只，通常一页就能拿完所有
- 需要清理可能的 JS 注释：`re.sub(r'/\*.*?\*/', '', data)`

### 筛选字段

只返回 `code` 和 `name`，**没有行情数据**。仅用于获取全量代码列表。

---

## 同花顺财务数据 (akshare) — ✅ 可用

```python
import akshare as ak
df = ak.stock_financial_abstract_ths(symbol='301392')
```

### 返回字段示例

| 指标 | 值 |
|------|-----|
| 净资产收益率 (ROE) | 23.65% |
| 每股净资产 | 12.34 |
| 净利润 | 1.23亿 |
| 营业收入 | 5.67亿 |
| 每股收益 | 0.89 |
| 净利率 | 18.5% |
| 毛利率 | 35.2% |

- 速度：~0.3-0.5秒/只
- 无认证要求
- 返回最新的财务报告数据（季报/中报/年报）
- ROE 值带 `%` 符号，需 `float(val.replace('%',''))`

---

## Tushare API — ✅ 可用但有限速

```python
import tushare as ts
pro = ts.pro_api('your_token')
```

### 可用接口

| 接口 | 用途 | 免费版限制 |
|------|------|-----------|
| `pro.daily()` | 历史日K线（趋势/均线） | 200次/天，约1次/秒 |
| `pro.daily_basic(trade_date=..., fields='volume_ratio,circ_mv')` | 基础行情指标 | **⚠️ volume_ratio 返回值为 None（免费版不可用）** |

### 趋势分析代码

```python
def check_trend_tushare(code):
    import tushare as ts
    pro = ts.pro_api()
    ts_code = code + (".SH" if code.startswith('6') else ".SZ")
    df = pro.daily(ts_code=ts_code, start_date='20260501', end_date='20260626')
    if df is None or len(df) < 20:
        return False, 0, "数据不足"
    df = df.sort_values('trade_date')
    closes = df['close'].values

    ma5 = closes[-5:].mean()
    ma10 = closes[-10:].mean()
    ma20 = closes[-20:].mean()
    cur = closes[-1]

    score = 0
    reasons = []
    if cur > ma5: score += 25; reasons.append(f"价>MA5({ma5:.2f})")
    if cur > ma20: score += 25; reasons.append(f"价>MA20({ma20:.2f})")
    if ma5 > ma10 > ma20: score += 30; reasons.append("多头排列")
    if len(closes) >= 5:
        chg5 = (cur/closes[-5]-1)*100
        if chg5 > 0: score += 10; reasons.append(f"5日涨{chg5:.1f}%")

    return score >= 55, score, ' | '.join(reasons)
```

**评分规则：** ≥55 = 上升趋势，≥80 = 强势上升，<55 = 震荡/下跌

---

## 日K线 API（按可靠性排序）

### 1. 腾讯 proxy 域名 — 主力

```bash
curl -sL --connect-timeout 10 --max-time 25 \
  -A "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36" \
  -H 'Referer: https://finance.qq.com/' \
  'https://proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get?param=sh600519,day,,,80,qfq'
```

返回 `{"code":0,"data":{"sh600519":{"qfqday":[["2026-08-20","6.87","6.96","7.07","6.87","732331.00",{},...]]}}}`

`qfqday` 每行：`[日期, 开, 收, 高, 低, 成交量(手), {}, 换手率, 成交额, ...]` —— **收盘是索引 2，成交量是索引 5**。不复权时键回落为 `day`。

### 2. web.ifzq.gtimg.cn — 同格式备用

```bash
curl 'https://web.ifzq.gtimg.cn/appstock/app/fqkline/get?param=sh600519,day,,,80,qfq'
```

结构与上同（`data.<mk+code>.qfqday`）。**两个必要条件**：完整浏览器 UA + `datalen` 写足（≥60）；只写 `,,,` 不写根数、或用简易 UA 会拿到 `param error` / HTTP 501。直连 urllib 用简易 UA 同样 501 —— 用 `curl -sL -A "<完整UA>"` 走 subprocess 最省事。连续请求上百次后会返回**空串**（不是报错），换 proxy 域名或新浪、或稍后重试即可。

### 3. 新浪 — 字段最干净

```bash
curl -sL -A "Mozilla/5.0" -H 'Referer: https://finance.sina.com.cn' \
  'https://money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol=sh600519&scale=240&ma=no&datalen=60'
```

返回 `[{"day","open","high","low","close","volume"}]`，`scale=240` 是日线，`datalen` 为根数。**volume 单位是股**（腾讯是手），跨源混算放量倍数会差 100 倍。

### 4. Tushare `pro.daily()` — 最可靠但需限速

### 不稳定/不可用

| API | 情况 |
|-----|------|
| `q.stock.sohu.com/hisHq` | 偶有数据但频繁空响应，不作主力 |
| `push2.eastmoney.com` | 频繁返回 HTTP 000/空响应，行情和K线都不可靠 |
| `nufm.dfcfw.com` | 302 重定向，无法正常获取 |

---

## 东财 F10 — 股权属性/实际控制人

```bash
curl -sL -A "Mozilla/5.0" -H 'Referer: https://emweb.securities.eastmoney.com/' \
  'https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/PageAjax?code=SH600839'
```

返回键：`sjkzr`（实际控制人）、`sdltgd`（十大流通股东）、`sdgd`（十大股东）、`gdrs`（股东人数）、`xsjj`（限售解禁）等。

- 实际控制人 = `sjkzr[0]['HOLDER_NAME']`
- 第一大流通股东 = `sdltgd[0]['HOLDER_NAME']`
- **`CompanySurvey/PageAjax` 只有工商资料，没有实际控制人**，别用错接口

判定规则（地方国资关键词表、央企排除、间接控股兜底、`None` 值陷阱）见 `references/ownership-and-technicals.md`。

---

## 其他要点（2026-12 核实）

| 项 | 说明 |
|---|---|
| **通达信盘后数据已失效** | 2026-11 核实：`thinclient_drives/E:` 只剩 HermesBackup，导不出盘后数据 → 一律走上面 HTTP 接口 |
| **新浪快照** | `hq.sinajs.cn/list=sh600519` — GBK 编码，**必须带 `Referer: https://finance.sina.com.cn`**，缺 Referer 返回 403 |
| 批量行情 | `qt.gtimg.cn/q=` 一次 100 只以内最稳 |
| 股东户数（筹码集中度） | 东财 F10 `gdrs`：户数 **↓ = 筹码集中（吸筹）**，**↑ = 派发**；结果缓存 7 天，不必每日重抓 |
