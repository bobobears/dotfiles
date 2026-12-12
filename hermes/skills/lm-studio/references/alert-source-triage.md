# 告警来源分诊：「飞书反复提示内存下降」类报告

用户报告"反复收到内存告警"时的取证顺序。核心原则：**先证明告警到底是不是 mem-guard 发的**，再谈内存为什么低——消息来源和内存水位是两个独立问题，混在一起会查错方向。

## 分诊三步

### 1. 证伪/证实 mem-guard 推送（最快）

mem-guard 的飞书消息有固定格式（含【】、`--json` 返回 message_id），且每次推送/干预都会写日志：

```bash
# 有推送/干预记录吗？（推送文案含【】；干预=终止/停止 llama/恢复）
grep -nE "【|推送失败|终止|停止 llama|恢复" ~/.hermes/logs/mem-guard.log | tail -30

# 级别分布（OK/WARN 只记日志不推送，只有 CRIT/DANGER/恢复才推）
grep "$(date +%Y-%m-%d)" ~/.hermes/logs/mem-guard.log | awk '{print $3}' | sort | uniq -c

# 是否真的停过本地模型（stopped_llama>0 说明到过 CRIT）
cat ~/.hermes/state/mem-guard.state
```

**判读**：日志里只有 OK/WARN 行 + state 文件 `stopped_llama=0` + 无任何【】行 ⇒ mem-guard 今天零推送。此时告警一定来自别处，进入第 2 步。注意 WARN 行自述"（低于 55GiB，未达极限值，不推送）"——用户看到的"反复提示"若措辞与此不符，基本可排除。

### 2. 找真正的飞书消息来源：cron executions.db

```bash
python3 - <<'EOF'
import sqlite3
conn = sqlite3.connect('/home/bobobears/.hermes/cron/executions.db')
for r in conn.execute('''SELECT e.id, e.job_id, e.status, e.started_at, e.finished_at, e.delivery_outcome, e.error
                         FROM executions e ORDER BY e.started_at DESC LIMIT 15'''):
    print(r)
EOF
```

`delivery_outcome='delivered'` + 时间窗与用户报告吻合的就是嫌疑任务。然后读该任务的最终输出文件看它实际发了什么：

```bash
ls -lt ~/.hermes/cron/output/<job_id>_*.txt | head -3   # 文件名含 job_id 前缀 + 完成时间戳
```

**易误认来源**：股票日报（cron `c1da698090bf`，每天 09:00）输出 5000+ 字报告，以「🚨 卖点纪律预警」等红色警报开头，推送到飞书后在客户端显示为多条气泡——措辞和图标容易被误认为系统级告警。分诊时先核时间戳（09:00–09:15）与报告头部。

### 3. 内存水位本身：基线 vs 泄漏的区分

```bash
free -h                                   # MemAvailable 是否贴着 WARN 阈值（55GiB）
grep -E "MemTotal|MemAvailable|Cached|SReclaimable|AnonPages|Mapped" /proc/meminfo
ps -eo pid=,rss=,comm= --sort=-rss | head -8   # 大头是谁（llama-server 常驻 ~11GiB 属正常）
ps -o lstart=,etime= -p <llama_pid>          # llama-server 启动时间：长期未重启且水位稳定 = 基线，不是泄漏
```

**判读规则**：
- MemAvailable 在阈值 ±1GiB 间高频抖动（日志里 avail 只有两个离散取值）= **阈值骑线**，日常基线本身就贴着 WARN 线，不是故障。处置：调 WARN 阈值（如 55→50GiB），不动 CRIT/DANGER。
- 可用量单调下移 + 最大进程 RSS 随时间阶梯上升 = 真泄漏，按进程取证。
- GB10 上 `Cached/SReclaimable` 很大（几十 GiB 文件缓存）属正常，MemAvailable 已扣除可回收部分，别把 buff/cache 当成"被占满"。

## 坑

- **别拿 mem-guard.log 的采样值当真实内存曲线**：它按 GiB 取整、65s 间隔，只能看趋势不能看抖动细节；精细判断用 `/proc/meminfo` 多时间点采样。
- **cron 输出文件 ≠ 飞书消息原文**：文件里可能有 `[...N more characters truncated]` 截断标记，飞书实际收到的是完整报告；判断"发没发"看 executions.db 的 `delivery_outcome`，判断"发了什么"看输出文件头部（截断只影响尾部）。
- **`hermes send` 不经 agent.log**：mem-guard 和 cron 的飞书推送走 `hermes send --to feishu --quiet`，不产生 agent.log 的 turn_context 记录——在 agent.log 里找不到推送痕迹是正常的，不代表没发。
- **gateway.log 的 feishu 行是事件回调（收到消息），不是发送记录**：`feishu event received` 是入站；出站推送只留痕在 cron 输出文件 / mem-guard.log / `hermes send` 自身日志，gateway.log 里 grep 不到。
