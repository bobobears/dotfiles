---
name: stock-screener
description: "Use when screening A-share stocks by volume/trend/ownership."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [a-share, stock-screening, finance, chinese-stocks, tushare]
    related_skills: [daily-stock-analysis, plan]
---

# A股量化选股筛选器

## Overview

筛选 A 股是用户在投资场景中的高频需求。本技能封装了从**获取全量股票 → 提取行情 → 叠加财务/技术指标 → 输出推荐**的完整流水线，基于四大数据源组合工作：

| 数据源 | 用途 | 特点 |
|--------|------|------|
| **新浪财经** `vip.stock.finance.sina.com.cn` | 获取全A股代码列表 | 快，无需认证，一次获取~5000只 |
| **腾讯行情** `qt.gtimg.cn` | 实时行情（价/量/市值/量比） | 快，批量查询，100只/请求 |
| **Tushare Pro** | 历史日K线（趋势/均线判断） | 免费版限速（1次/分钟，200次/天） |
| **同花顺** (akshare) `stock_financial_abstract_ths` | 财务指标（ROE/净利率等） | 无认证，逐只查询 |

## When to Use

- 用户要求推荐/筛选/搜索 A 股
- 条件包含：流通市值、换手率、量比、ROE、PE、趋势（均线/涨跌幅）
- 用户要求按财务指标 + 技术形态综合选股
- 用户说"帮我看看XX条件有哪些股票"

**不适合使用：**
- 单只股票详细分析（用 `daily-stock-analysis`）
- 需要实时成交明细/Level2数据（数据源不支持）

## Data Source Details

### 1️⃣ 新浪 — 获取全量股票代码

```python
import urllib.request, json, re

def get_all_stock_codes():
    """获取沪深全部A股代码"""
    codes, names = [], {}
    for node in ['sh_a', 'sz_a']:
        page = 1
        while True:
            url = f"https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/Market_Center.getHQNodeDataSimple?page={page}&num=10000&sort=symbol&asc=1&node={node}&symbol=&_s_r_a=page"
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://finance.sina.com.cn/'})
            data = urllib.request.urlopen(req, timeout=15).read().decode('gbk')
            if not data or data == 'null': break
            stocks = json.loads(re.sub(r'/\*.*?\*/', '', data, flags=re.DOTALL))
            if not stocks: break
            for s in stocks:
                c = s.get('code', '')
                n = s.get('name', '')
                if c and not c.startswith('8'):
                    codes.append(c)
                    names[c] = n
            if len(stocks) < 10000: break
            page += 1
    return codes, names
```

- 返回格式：`[{"code":"600519","name":"贵州茅台"}, ...]`
- 使用 `gbk` 编码解码，可能有 JS 注释需 regex 清理
- 过滤北交所代码（`8` 开头）和 ST 股

### 2️⃣ 腾讯行情 — 批量实时行情

```python
def get_tencent_batch(codes):
    """批量获取实时行情（100只/批）"""
    results = []
    for i in range(0, len(codes), 100):
        batch = codes[i:i+100]
        qs = ','.join([f"sh{c}" if c.startswith('6') else f"sz{c}" for c in batch])
        req = urllib.request.Request(f"https://qt.gtimg.cn/q={qs}",
            headers={'User-Agent': 'Mozilla/5.0', 'Referer': 'https://finance.qq.com/'})
        text = urllib.request.urlopen(req, timeout=30).read().decode('gbk')
        for line in text.strip().split(';'):
            parts = line.split('="')[1].rstrip('";').split('~')
            if len(parts) < 50: continue
            results.append({
                'code': parts[2],
                'name': parts[1],
                'price': float(parts[3]) if parts[3] else 0,
                'pct': float(parts[32]) if len(parts)>32 and parts[32] else 0,      # 涨跌幅%
                'circ_mv': float(parts[44]) if len(parts)>44 and parts[44] else 0,   # 流通市值(亿)
                'vol_ratio': float(parts[49]) if len(parts)>49 and parts[49] else 0, # 量比
            })
        time.sleep(0.2)
    return results
```

**关键字段索引（腾讯API `~` 分隔）：**
| 索引 | 字段 | 单位 |
|------|------|------|
| 3 | 现价 | 元 |
| 4 | 昨收 | 元 |
| 5 | 今开 | 元 |
| 29 | 时间戳 | yyyyMMddHHmmss |
| 32 | **涨跌幅** | % |
| 38 | 换手率 | % |
| 44 | 流通市值 | 亿 |
| 49 | **量比** | — |

**索引必须实测校准，不要照抄任何一份表**：字段位会随接口版本漂。取到数后先打印一只股票的整行，用「涨跌幅」和「流通市值」跟 K 线或行情页交叉核对——这两项最容易验证，对上了其余索引才可信。索引错位不会报错，只会静默算出垃圾值。

### 3️⃣ Tushare — 历史K线（趋势/均线）

```python
import tushare as ts
pro = ts.pro_api('your_token')

def get_kline(code):
    """获取日K线，用于均线/趋势分析"""
    ts_code = code + (".SH" if code.startswith('6') else ".SZ")
    df = pro.daily(ts_code=ts_code, start_date='20260501', end_date='20260626')
    df = df.sort_values('trade_date').reset_index(drop=True)
    return df
```

**趋势判断指标：**
- 价 > MA5 (+25分)
- 价 > MA20 (+25分)
- MA5 > MA10 > MA20（多头排列，+30分）
- MA10 方向向上 (+10分)
- 5日上涨 (+10分)
- 总分 ≥ 55 → "上升趋势"，≥ 80 → "强势上升"

**限速说明：** 免费版 Tushare 200次/天，每次调用需间隔 1 秒以上

### 4️⃣ 同花顺 — ROE 财务指标

```python
import akshare as ak
df = ak.stock_financial_abstract_ths(symbol='600519')
roe = df['净资产收益率'].iloc[0]  # 最新一期ROE
```

返回包含 25+ 财务指标：净利润、营收、每股收益、净利率、毛利率、**净资产收益率（ROE）**、资产负债率等。

### 5️⃣ 东财 F10 — 实际控制人/股权属性（筛"国资/央企/民营"必用）

```python
# mkt = 'SH' if code.startswith('6') else 'SZ'
url = f'https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/PageAjax?code={mkt}{code}'
# headers 必须带 Referer: https://emweb.securities.eastmoney.com/
ctrl = (d['sjkzr'][0].get('HOLDER_NAME') or '')    # 实际控制人
 top1 = (d['sdltgd'][0].get('HOLDER_NAME') or '')  # 第一大流通股东
```

**`CompanySurvey/PageAjax` 只给工商基本资料（法人/注册地/经营范围），没有实际控制人字段**；`sjkzr` 只在 `ShareholderResearch` 里有。关键词表、央企排除、间接控股判定见 `references/ownership-and-technicals.md`。

## Filtering Pipeline

```
全量股票(~5000只)
  │
  ├─ Step 1: 新浪获取代码列表
  │
  ├─ Step 2: 腾讯批量行情 → circ_mv, vol_ratio, pct
  │
  ├─ Step 3: 粗筛 (市值+量比+涨跌幅)
  │
  ├─ Step 4: 同花顺获取 ROE
  │         (只查粗筛后的前30-50只，避免超时)
  │
  ├─ Step 5: 日K线 → 均线/MACD/放量 技术形态
  │         (只查粗筛后的几十到几百只)
  │
  ├─ Step 6: 东财F10 → 实际控制人/股权属性
  │         (只查技术面已通过的，最慢，务必最后)
  │
  └─ Step 7: 输出最终推荐
```

**顺序原则（决定总耗时）**：批量行情最便宜（5223 只约 53 次请求、15 秒内完成）→ 日K线每只一次（分钟级）→ 东财F10 每只一次且限速敏感（最慢）。所以**先用批量行情把候选压到几百只以内，再逐只取K线，最后只对技术面已通过的几十只查股权属性**。

### 常用筛选阈值

```python
# 用户配置的筛选条件
conditions = {
    'circ_mv_min': 50,       # 流通市值下限(亿)
    'circ_mv_max': 100,      # 流通市值上限(亿)
    'vol_ratio_min': 1.5,    # 量比下限
    'roe_min': 10.0,         # ROE下限(%)
    'pct_today_min': 0,      # 今日涨幅下限(0=上涨)
    'exclude_st': True,      # 排除ST股
}
```

## Common Pitfalls

1. **腾讯行情API没有ROE：** 必须用同花顺或Tushare另查财务数据，不能指望行情API给出ROE
2. **Tushare限速：** 免费版 `daily` API 有频率限制（约1次/秒）。对前30只候选股逐一查K线，每次延迟1秒以上
3. **同花顺耗时：** `stock_financial_abstract_ths` 每次约 0.3-0.5 秒，50只要15-25秒。建议只查前30只候选股
4. **新浪加解密：** 返回 `gbk` 编码，需解码。偶尔返回带 JS 注释的数据，需用 `re.sub(r'/\\*.*?\\*/', '', data)` 清理
5. **腾讯 stock 代码前缀：** `6` 开头 → `sh`，`0`/`3` 开头 → `sz`，`8`/`4` 开头 → `bj`（北交所）
6. **千股批量：** 腾讯API单次可查100只，~5000只需52次请求，总耗时约15秒
7. **ST过滤：** ST股量比可能异常高(几百)，必须在筛选前过滤掉
8. **测试日无数据：** 周末/节假日Tushare日线无数据。用 `is_trade_date=pro.trade_cal(start_date=...)` 检查
9. **Tushare `daily_basic` 无量比：** 免费版 Tushare 调用 `daily_basic(volume_ratio=True)` 返回的 `volume_ratio` 字段全部为 `None`。量比数据不能从 Tushare 获取，必须用腾讯API（`qt.gtimg.cn` 字段[49]）作为来源
10. **日K线走腾讯 proxy 域名 + 完整 UA：** `proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get?param=sh600519,day,,,80,qfq` 最稳，返回 `data.<mk+code>.qfqday`，每行 `[日期,开,收,高,低,成交量(手),{},换手,额]`。`web.ifzq.gtimg.cn/appstock/app/fqkline/get` 同格式可用，但**必须带完整浏览器 UA 且 datalen 写足（≥60）**；用简易 UA 直连 urllib 会 HTTP 501，连续请求上百次后返回空串。**用 `curl -sL -A "<完整浏览器UA>" -H 'Referer: https://finance.qq.com/'` 走 subprocess，比 urllib 少踩两类坑**
11. **新浪日K线作备用源，注意成交量单位：** `money.finance.sina.com.cn/quotes_service/api/json_v2.php/CN_MarketData.getKLineData?symbol=sh600519&scale=240&ma=no&datalen=60` 返回 `[{day,open,high,low,close,volume}]`。**新浪 volume 单位是股、腾讯是手**，跨源混算放量倍数会差 100 倍。`q.stock.sohu.com/hisHq` 频繁空响应，不要作主力
12. **股权属性核查放最后：** 东财 F10 每只一次请求且最慢，只在技术面已筛选出的几十只上做；顺序反了会跑几个小时（详见 `references/ownership-and-technicals.md`）
13. **验证「某类股票在这个时段有行情」这类假设，必须落到个股，绝不能用指数：** 指数是几百只票的加权，一两只票的年底脉冲会被彻底稀释，只能得出「无超额收益」的错误结论——而且这个错误结论看起来极有说服力。正确做法是取用户点名的个股逐年算「期间最高涨幅」与「峰值日期」，而不是「期末收盘涨跌」。方法详见 `references/seasonal-pattern-verification.md`
14. **逐只取数一律并发，串行会把分钟级任务拖成小时级：** 日K线和东财F10都是「每只一次 HTTP」，串行约 0.3~0.5 秒/只，3000 只就要 20~30 分钟；`ThreadPoolExecutor(max_workers=10~12)` 下 3043 只 K 线约 **37 秒**、71 只 F10 约 **10 秒**。三个配套要求：① 每个 worker 内部自己 try/except 并返回 `None`，**绝不让异常冒出**——一个坏票会中断整批；② 用 `as_completed` 收集后统一排序，不依赖提交顺序；③ 分批跑并**每批落盘一个 JSON**（如 `/tmp/k_0_1000.json`），超时或中断时已完成的部分不丢。并发别超过 12——20+ 会开始出现空响应。
15. **筛选链路必须按「成本从低到高」串起来，且每步都把候选数压掉一个数量级：** 实测一条可用链路是 5223 只 →（批量行情：市值/量比/涨跌，15s）→ 3000 只 →（并发日K：区间涨幅/量能/MACD，40s）→ 71 只 →（并发F10：实控人）→ 15 只。**反过来先查股权属性会跑几小时**。每步都把中间结果写 JSON 到 `/tmp`，出错时能从断点重跑而不必重头来。
16. **量价条件必须配一个「谁在买」的条件，否则会挑出一堆派发股：** MACD+放量+收阳全部满足只说明「有人在动」，不说明「有人在吸」。加一层筹码条件（股东户数环比下降）后，实测能直接把「放量上涨但股东户数暴增」的票剃掉——那一批里被剔的几只涨幅、量能、零轴位置全部合格。筹码口径见 `references/ownership-and-technicals.md` 第六节。

## 持有票每日单独跟踪（用户报持仓成本时）

**持有票的跟踪 ≠ 选股。** 用户报了「持有 N 股 @ 成本 X」并要求「每日重点跟踪」时，是持仓监控任务，不是筛选任务——选股问「该不该买」，持仓跟踪问「现在该怎么办」，输出形态完全不同：

1. **脚本头部放持仓参数块**：股数、成本、关键位（压力/支撑/止损，跟用户确认一次后写死成常量，走势变了再更新）。盈亏直接相对成本算，不跟指数比。
2. **报告结构固定五段**：持仓卡片（股数/成本/现价/浮动盈亏元+百分比）→ 量价MACD（DIF占价、金叉死叉、量比、均线）→ 筹码（股东户数环比+报告期）→ 关键位 → **操作提示**（突破/跌破/量能预警/止盈窗口，每条对应一个具体动作，不写「建议关注」这种废话）。
3. **关键位是操作提示的锚**：压力/支撑/止损位来自用户确认或前期平台，提示逻辑全部挂在它们上面（破压力看下一目标、破支撑减仓、破止损清仓）。没有关键位的「每日跟踪」只是一份行情播报。
4. **建仓日/成本价写进脚本注释**，未来会话改脚本时不会丢。
5. cron 配置同下节 `no_agent` 模式，schedule 用 `5 15 * * 1-5`（收盘后）。

> 完整参考实现（三佳科技，`~/.hermes/scripts/sanji_daily_track.py`）：持仓参数块 + 五段报告 + 腾讯K线MACD + 东财F10筹码(缓存7天) + 关键位操作提示，可直接复制改代码/成本/关键位复用。

## 把筛选结果变成每日监控

用户筛完常常会说「每天收盘后跑一下这些票」。用 Hermes cron 的 `no_agent` 模式（纯脚本，不走 LLM，秒级且几乎零成本）：

```python
cronjob_manage(action='create', name='<任务名>', schedule='30 15 * * 1-5',
               script='<脚本名>.py', workdir='/home/bobobears/dsa',
               no_agent=True, deliver='origin', wrap_response='off')
```

- **脚本必须放在 `~/.hermes/scripts/`**，`script` 只填文件名；传绝对路径或 `dsa/` 下的路径会被拒。
- **软链会被判定为路径穿越而拒绝**——只能把文件**复制**过去（修改后记得反向同步一份到工作目录）。
- `no_agent: True` 下 **stdout 原样投递，空输出=什么都不发**。利用这一点做「无信号不打扰」。
- **年度季节性任务加日期守卫**，不要指望 cron 表达式能表达「11/1–12/10」这种跳月区间：cron 写 `30 15 * 11,12 1-5`（11–12 月全部工作日），脚本内部卡窗口，窗外直接 `return` 静默：
  ```python
  today = datetime.now().strftime('%Y-%m-%d')
  if not ('11-01' <= today[5:] <= '12-10'): return
  ```
- **写年份要取当下，不能写死**：`f'{datetime.now().year}-11-01'`。写死 `'2026-11'` 到明年就静默失效，而且不会报错。
- **慢变数据（股东户数等季报级指标）加缓存**，别每天重打一遍请求。
- **用户说「单独跟踪」= 从大盘监控里拆出个股级 cron，不要继续用大盘脚本**：大盘脚本输出十几只票的汇总表，对「我手里这只怎么办」没有针对性；单独跟踪脚本只盯一只，报告围绕持仓成本+关键位+操作提示展开（见上节）。大盘监控脚本可以保留不动，两者并行跑不冲突。

## Verification Checklist

- [ ] 获取了正确的股票数量（沪深A股约5000只）
- [ ] 流通市值字段单位确认是"亿"（腾讯API返回就是亿）
- [ ] ROE单位确认是百分比（同花顺返回带 % 符号需 strip）
- [ ] 趋势评分逻辑检查无误（分值权重合理）
- [ ] 排除了北交所(8开头)和ST股
- [ ] 量比>1.5 不是异常值（排除日线第一次交易的股）
- [ ] 所有API调用有足够的 time.sleep 防限速
- [ ] **用 K 线最后一根的日期确认"今天"是哪天**——“本周”这类相对区间一律以此为准，不要凭会话开始日期或记忆推算
- [ ] 股权属性关键词已覆盖变体（"国有资产监督管理局"等）、已排除国务院国资委（央企）
- [ ] 放量倍数在同一数据源内计算（新浪股 / 腾讯手 不可混用）
- [ ] 输出格式清晰，每只股附带推荐理由

## One-Shot Recipe: 完整选股脚本

将 `/tmp/screener_ultimate.py` 内容作为完整参考脚本。核心调用流程：

```bash
cd /path/to/project && source venv/bin/activate && python3 /tmp/screener_ultimate.py
```

如需修改筛选条件，编辑脚本头部的 `conditions` 字典即可。

> 📖 所有API的返回格式、字段索引、响应示例详见 `references/data-sources.md`
> 📖 股权属性判定规则、MACD/放量口径与完整流水线骨架详见 `references/ownership-and-technicals.md`
> 📖 季节性/行为模式假设的验证方法（个股粒度、期间最高涨幅、峰值日期）详见 `references/seasonal-pattern-verification.md`
