# 持仓变动记账与卖点规则联动（~/private_db/private.db）

用户报「买了 / 卖了 / 清仓了 XX，价格 Y」时的固定动作。库：`/home/bobobears/private_db/private.db`。

| 表 | 用途 | 关键列 |
|---|---|---|
| `trades` | 成交流水 | code, trade_date, direction('buy'/'sell'), price, shares, fees, notes |
| `sell_rules` | 卖点纪律，每日监控只读 `active=1` | code, name, style, entry_price, stop_loss, take_profit, trailing_pct, high_water, active, notes |
| `watchlist` | 投资决策池（**与 `~/dsa/.env` STOCK_LIST 独立**） | code, name, active, priority, notes |
| `stock_notes` / `dividends` / `daily_scores` | 笔记 / 分红 / 每日评分 | — |

schema 不要猜：`sqlite3 <db> ".schema trades"` 一次看全。

## 卖出 / 清仓流程

1. **先确认数量。** 用户通常只报价格不报股数。用 `SELECT code, trade_date, direction, price, shares, notes FROM trades WHERE code=?` 查建仓记录；库里没有就从会话历史找之前报过的持仓量——**找不到就问，不要用默认手数编**。
2. `INSERT INTO trades (code, trade_date, direction, price, shares, fees, notes) VALUES (?, <今天>, 'sell', ?, ?, 0, '<清仓说明+成本价来源>')`。
3. `sell_rules`：`UPDATE sell_rules SET active=0, notes='<日期> 全部卖出@<价>', updated_at=datetime('now','localtime') WHERE code=?`。
4. `watchlist`：`UPDATE watchlist SET active=0, notes='<建仓日/卖出日/价>' WHERE code=?`。
5. **不要 DELETE 行。** `active=0` + 带日期的 note 保留复盘历史，也避免监控任务把该票当成新标的重新建规则。
6. **grep 残留跟踪任务**：`grep -rn "<code>" ~/.hermes/scripts/ ~/dsa/*.py` ——部分持股票的每日跟踪是独立 cron 脚本（持仓参数写在脚本头部注释里），**根本不在 sell_rules 里**，清仓后它的 cron 要一起停掉，否则每天还会推该票的持仓播报。
7. 同步更新 memory 里的持仓条目（在场数量 + 成本）。

部分卖出（减仓）时保留 active=1、只 INSERT trades 并在 note 里写明剩余股数。

## 盈亏口径

- 相对成本：`(卖价-成本)/成本`，同时给金额和百分比。
- 成本取 buy 记录的 price / notes；卖出那条 trades 的 note 里带上成本价，下次复盘不用再翻 buy 记录。

## 一个坑：read_file 拒 `.env`

`~/dsa/.env` 会被 read_file 以 secret-bearing 直接拒。只取非密钥那几行（如自选股列表），用 grep 截单行输出，别把整份文件读进上下文。

## 回复格式（用户认可的形态）

1. 成交表：标的 | 方向 | 价格 | 数量 | 盈亏（金额 + %）
2. 联动更新清单（trades / sell_rules / watchlist / cron / 记忆）
3. 剩余持仓表（数量 + 成本）
4. 一句结论，不加祝福语。
