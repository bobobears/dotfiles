# 股权属性判定 + 技术形态口径

选股时「国资控股/央企/民营」「MACD 突破」「突然放量」这几种条件都没有现成字段，必须自己算。本文件是口径与实现。

---

## 一、实际控制人（东财 F10）

### 唯一能拿到实控人的接口

```python
mkt = 'SH' if code.startswith('6') else 'SZ'
url = f'https://emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/PageAjax?code={mkt}{code}'
# headers 必带：Referer: https://emweb.securities.eastmoney.com/
```

| 键 | 内容 |
|----|------|
| `sjkzr` | **实际控制人**，取 `[0]['HOLDER_NAME']` |
| `sdltgd` | 十大流通股东，`[0]['HOLDER_NAME']` = 第一大流通股东 |
| `sdgd` | 十大股东 |
| `gdrs` | 股东人数 |

**`CompanySurvey/PageAjax` 没有实际控制人** —— 它只有 `jbzl`（法人、注册地、经营范围）和 `fxxg`（发行相关）。想筛股权属性时别在这个接口上浪费时间。

### 三个取值陷阱

1. **字段存在但值为 `None`** —— 不是键缺失，是值空。`d['sjkzr'][0]['HOLDER_NAME']` 会抛 `TypeError: argument of type 'NoneType' is not iterable`。一律写 `(x.get('HOLDER_NAME') or '')`。
2. **自然人实控人直接给姓名**（"问泽鸿""李东生""王耀海,马秀慧"）—— 不含任何机构关键词，天然落到民营，不用特殊处理。
3. **上市公司可能真的没有实控人**（如海信家电、先进数通），`sjkzr` 为空数组。此时不能直接判民营，要回看第一大股东。

### 地方国资判定规则

```python
LOCAL_GZ = ['国有资产监督管理委员会', '国有资产监督管理局', '国资委',
            '国有资产管理', '国有资产监督', '人民政府', '财政局',
            '国有资产经营', '国有资本']
CENTRAL = ['国务院国有资产监督管理委员会']   # 央企，要排除

is_local = any(k in ctrl for k in LOCAL_GZ) and not any(k in ctrl for k in CENTRAL)
```

**关键词必须覆盖变体**：只写"国有资产监督管理委员会"会漏掉"国有资产**监督管理局**"（长春新区用这个）、"**人民政府**国有资产监督管理委员会"（济宁市）、"国有资产经营公司"。漏一个变体就少一只股票，而且**不会报错，只是静默筛掉**。

**层级要分清**："绵阳市国有资产监督管理委员会""济宁市人民政府国有资产监督管理委员会""长春新区国有资产监督管理局" = 地方国资；"国务院国有资产监督管理委员会" = 央企。筛"地方"时央企必须剔除，两者混在一张表里对用户没有意义。

**间接控股要人工兜底**：东财 `sjkzr` 缺失但实际是地方国资的（例：海信家电第一大股东青岛海信空调 → 海信集团 → 青岛市国资委），关键词匹配永远命中不了。做法是维护一条小的白名单常量，并在输出里**写明推断路径**（"青岛市国资委（经海信集团/青岛海信空调）"），不要假装是接口直接给出的。

### 顺序（性能）

每只一次请求，20 只约 10 秒。所以**只在技术面已筛选出的几十只上做**。对 5000 只全查会跑几十分钟。

---

## 二、MACD 计算与「突破」口径

用户说"突破 MACD 均线"时，实际指的是 **MACD 金叉（DIF 上穿 DEA）**。实现按标准参数 12/26/9：

```python
def ema(vals, n):
    k = 2.0 / (n + 1)
    out = [vals[0]]
    for v in vals[1:]:
        out.append(v * k + out[-1] * (1 - k))
    return out

e12, e26 = ema(closes, 12), ema(closes, 26)
dif  = [a - b for a, b in zip(e12, e26)]
dea  = ema(dif, 9)
hist = [(a - b) * 2 for a, b in zip(dif, dea)]   # 柱状（MACD 值）
```

**金叉判定**（最近 1–3 日内发生，且今日仍保持）：

```python
for back in range(0, 4):
    i = len(dif) - 1 - back
    if i < 1: break
    if dif[i] > dea[i] and dif[i-1] <= dea[i-1]:
        cross_days = back          # 0 = 今日金叉
        break
if cross_days is None or dif[-1] <= dea[-1]:
    continue                       # 没金叉，或金叉后又死叉
```

**必须补一句「零轴位置」**：`DIF > 0` 是零轴上方金叉（强势），`DIF < 0` 是零轴下方金叉（**弱市修复性反弹**）。弱市里筛出来的结果往往全部是水下金叉——不说明这一点，用户会以为是买入信号。

**「零轴附近」必须归一化再判定，不能用 DIF 绝对值**：DIF 的量纲跟股价走，5 元股的 DIF 0.1 相当于 2%，200 元股的 DIF 0.1 只有 0.05%，绝对值跨股票完全不可比。统一用 `dif_n = DIF / 收盘价 × 100`：

| `dif_n` | 含义 | 用途 |
|---------|------|------|
| ≤ 1.5% | **零轴附近** | 最适合埋伏——DIF 刚从水下翻上来或刚站上零轴 |
| 1.5%–3% | 零轴偏外 | 动能已启动一截，可跟但不算「附近」 |
| > 3% | 远离零轴 | 不满足「零轴附近」条件 |

**阈值不要放宽到 3% 以上**：全市场处于低位时几乎所有票的 DIF 都贴着零轴，放到 3% 会让这个条件完全失去筛选力（一次筛出十几只，等于没筛）。同理 DEA 也用同一分母归一化，便于判断 DIF/DEA 间距。

涨幅参考：柱值 `(DIF-DEA)*2` 越大动能越强；同一批候选里按它排序比按涨幅排更有意义。

---

## 三、「本周放量」口径

**相对区间一律以 K 线最后一根的日期为准**，不要用会话开始日期或记忆里的日期推算。早上开盘前、跨周末、节假日都会让“本周”的实际交易日数不等于 5。

```python
wk   = [b for b in bars if b[0] >= 本周一日期]   # 通常 1-4 个交易日
base = bars[len(bars) - len(wk) - 1][1]        # 本周前一根的收盘
wk_chg = (cur / base - 1) * 100

avg_wk   = sum(vols[-len(wk):]) / len(wk)
avg_prev = sum(vols[-len(wk)-20:-len(wk)]) / 20
ratio    = avg_wk / avg_prev                    # ≥1.5 算“突然放量”
```

**成交量单位不能跨源混算**：腾讯是**手**、新浪是**股**，差 100 倍。一旦某个候选回退到新浪取 K 线，它的放量倍数就会和其他候选不在一个量级，排序直接失真。同一批结果必须同源。

---

## 四、完整流水线骨架

```python
# Step1 新浪批量拿代码（~5200 只，10 秒）
codes, names = get_all_codes()

# Step2 腾讯 qt.gtimg.cn 批量行情（100 只/请求，~53 次，15 秒）
#        字段：3=现价 32=涨跌幅 38=换手 44=流通市值 49=量比（索引务必实测校准）
quotes = tx_batch(codes)
cand = [q for q in quotes
        if q['vol_ratio'] >= 1.5 and q['circ_mv'] >= 20
        and 'ST' not in q['name'] and '退' not in q['name']]
# 5223 只 → 约 265 只

# Step3 逐只取 80 根日K → MACD 金叉 + 本周放量
#        ★ 用 ThreadPoolExecutor(max_workers=12) 并发，别串行
#          实测：3043 只 37 秒；串行 + sleep 0.2 要 12 分钟以上
#          单只超时 curl --max-time 15，失败返回 None 不抛异常
hits = [r for r in cand if macd_cross(r) and wk_vol_ratio(r) >= 1.5]
# 约 14 只

# Step4 只对 hits 查东财 F10 实控人
final = [r for r in hits if is_local_gz(get_ctrl(r['code']))]
# 约 4 只
```

**每步都把结果落盘**（`/tmp/step2.json`、`step3.json`…）：任何一步被限流或超时，不用从头重跑。腾讯 K 线在连续请求上百次后会开始返回空串，脚本里对空响应直接 `continue` 跳过而不是抛异常。

### 并发取 K 线的写法

串行取 K 线是这类筛选最大的时间浪费。腾讯 K 线接口对并发相当宽容，12 路并发实测稳定（3043 只 37 秒）。要点：

```python
from concurrent.futures import ThreadPoolExecutor, as_completed

def one(item):
    try:
        s = fetch(f"...{sym},day,,,45,")      # curl --max-time 15
        if not s.strip(): return None         # 空响应直接跳过，别 json.loads
        d = json.loads(s)
        rows = d['data'][sym].get('day')
        if not rows or len(rows) < 30: return None
        return {...}
    except Exception:
        return None                           # 限流/超时一律 None，不中断整批

with ThreadPoolExecutor(max_workers=12) as ex:
    futs = [ex.submit(one, x) for x in batch]
    for f in as_completed(futs):
        r = f.result()
        if r: out.append(r)
```

不要给每个请求 sleep——并发下再 sleep 就是自废武功。限流问题由「失败返回 None + 分批重跑」兜底，不靠降速。

---

## 五、输出时必须交代的

1. **口径表**（全市场样本数 → 各步剩余数 → 最终数），用一行漏斗呈现，用户才能判断筛选严不严
2. **零轴位置**（这一批是不是全是水下金叉）
3. **当日大盘状态**（指数在什么位置），逆势放量的持续性存疑要说出来
4. **本周涨幅已经多大**——涨了 15% 后再筛出来是“追高”，不是“埋伏”
5. 股权属性只能说明大股东不会跑、退市风险低，**不代表股价有支撑**

---

## 六、筹码集中度（股东户数）

「筹码集中」没有现成字段，用**股东户数**代理：户数减少=人少了、货被少数人拿走（吸筹），户数增加=散户在接（派发）。同一个 `ShareholderResearch/PageAjax` 接口的 `gdrs` 键就带着，不用额外请求。

| 键 | 含义 |
|----|------|
| `END_DATE` | 报告期 |
| `HOLDER_TOTAL_NUM` | 股东户数 |
| `TOTAL_NUM_RATIO` | **当季户数环比变化率（%）** |
| `HOLD_FOCUS` | 官方集中度标签（非常分散/较分散/较集中）|
| `AVG_HOLD_AMT` | 户均持股市值 |
| `HOLD_RATIO_TOTAL` | 十大股东持股占比 |

### 判定与打分

```python
GZ = 0
try: rv = float(gd[0].get('TOTAL_NUM_RATIO'))
except Exception: rv = None

if streak >= 3:            GZ += 2      # 户数连降 ≥3 季
elif streak >= 1:          GZ += 1      # 连降 1~2 季
if rv is not None:
    if   rv <= -10:        GZ += 2      # 单季急降 ≥10%
    elif rv <= -3:         GZ += 1
    elif rv >= 15:         GZ -= 2      # 单季暴增 ≥15% → 派发
    elif rv >= 8:          GZ -= 1
if '集中' in (x.get('HOLD_FOCUS') or '') and GZ >= 0:
    GZ += 1
```

`streak` = 从最新一期往回数、`TOTAL_NUM_RATIO < 0` 连续出现了几期。用它判断「持续吸筹」比看单季变化可靠得多。

### ★ 最重要的坑：标签是存量，环比是当季

`HOLD_FOCUS` 说「较集中」只代表**历史累计**的股权结构，`TOTAL_NUM_RATIO` 才是**这一季刚发生的事**。两者会公然矛盾：实测有票标着「较集中」而当季户数 **+23.2%**——老股东在卖、散户在接，正处在派发中。

**判定必须以 `TOTAL_NUM_RATIO` 为主、`HOLD_FOCUS` 只作弱加分（+1）**，反过来会被标签骗。这条在「放量上涨」的票上尤其致命：放量+收阳+贴零轴看起来完美，一查筹码才发现是派发，加进筹码条件立刻现出原形。

### 报告期可能比季报新

部分公司做**不定期披露**，`END_DATE` 会出现 `2026-11-10` 这种非季末日期。这是好事（数据更新鲜），但输出时必须**逐行打印报告期**——不同股票的筹码数据可能差一个季度以上，混在一张表里比较会误导。

### 缓存

股东户数是季报级数据，不会天天变。做每日监控时缓存 7 天（`~/.dsa/chip_cache.json` 之类），否则每天白打一遍请求：

```python
if c and now - c.get('_ts', 0) < 7*86400:
    return c           # 命中缓存
# ... 请求成功后写回 c['_ts'] = now
```

### 用它的正确姿势

- **当必要条件，不当加分项**：筹码派发（`rv >= +15%`）时，量价再好也直接降级为「不追」。单靠量价+MACD 会在弱市里挑出一堆「放量上涨但股东在跑」的票。
- **滞后性要交代**：股东户数最快也是季度数据，它是「筹码结构」参考，不是买卖时点信号。别用它单独择时。
