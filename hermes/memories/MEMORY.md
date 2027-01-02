LAN 192.168.31.0/24(路由.1,Dell.113,本机.149)；局域网端口 HRMS 8000、会议通知 8077、dsh-web 3080。systemd ExecStartPre pkill -f 自杀陷阱见 skill hermes-agent；改/etc/hosts用pkexec sed -i
§
新技能安全审计规则：创建/安装新技能后必须用 security-audit 的 audit_skills.py 审计，确认无 HIGH/MEDIUM 才交付（批量入库场景用户也会要求）。
§
DM策略pairing。微信渠道enabled=true(2026-11-12『解除微信托管』=解除监管+停18:00简报,非断渠道;日报cron已删)。微信DM走DeepSeek(2026-12-21改,channel_overrides o9cq803n@im.wechat→deepseek/deepseek-v4-flash)。cron通知走飞书
§
A股行情/股东数据源见 skill stock-screener references/data-sources.md（腾讯K线 proxy.finance.qq.com、qt.gtimg 批量、新浪、东财F10 实控人sjkzr/股东户数gdrs；东财push2限流不可用；通达信盘后数据已失效）
§
HRMS admin: admin/admin123；db=/home/bobobears/hrms/db/hrms.db；service=~/.config/systemd/user/hrms.service。孤儿uvicorn占8000时 systemctl stop 杀不掉PPID=1，需 kill <pid> 再 restart。薪酬/考勤/排序/排班规则见 skill hrms-module-architecture references/runtime-behavior-rules.md
§
本地模型=DaisyRose-27B-Q8_0(视觉,~/models/daisyrose-27b,id daisyrose-27b@q8_0,别名qwen3.8-27b@q8_0)。模型路由(2026-12-21死机后)：主对话=本地DaisyRose；自我改进/微信DM/压缩/cron=DeepSeek(deepseek-flash)。本地不跑长上下文后台任务(90K tokens曾打爆内存硬挂)。参数与运维见 skill lm-studio
§
用户偏好：先看效果再决定。门诊排班cron 6c05ac36dc6f(每月20号10:00生成下月表，脚本monthly_schedule_gen.py，输出~/下载/门诊排班/根目录)。**推送渠道=微信**(2026-12-22确认恢复：12/20曾因iLink会话未就绪delivery_failed标黄，2026-12-21微信DM改DeepSeek后用户要求改回微信；2027年1月表曾误存2027/子目录致find_prev_schedule找不到，已移回根目录)。精神障碍管理2027计划节点提醒 cron 8eeb56af07f8(每日09:00 no_agent，脚本~/.hermes/scripts/smd_2027_reminders.py，推微信个人，7天预备期+当天，空输出静默；季度随访3/6/9/12月14日，2026-12-22从20号调整)。详见 skill smd-patient-db「2027年度单项工作计划节点提醒」节
§
重型精神障碍患者库:~/smd_db/(smd.db+smd.py+make_table.py)，2026-08-25建库，在册112人(2026-12-24周小马seq_no=116新增,原111)；非在册4人=3已转出+1转出(王玉宝status值非标准)。新增/改信息/导出/两套序号/四表必填(5/6/7/8)全部见 skill smd-patient-db。只用本地模型
§
公卫工作量统计表：~/private_db/knowledge/medical/工作量统计/YYYY年M月公卫工作量统计表.xlsx，同步至~/下载/精神障碍管理/YYYY/YYYY.M/（有年份目录层）。列与录入规则见 skill medical-guideline-kb + smd-patient-db
§
Hermes web 后端=tavily(密钥在.env)，firecrawl 作 keyless 兜底；排障见 skill: hermes-web-search-backend
§
企微机器人显示名『大卫』(config system_prompt自称大卫，企微后台改名)。群chatid=wr7Gw1CwAAEFxK5lWVLCSXk6NC-rnVKg(华中路中心,单位办公群仅办公事务,禁股票/私人话题)。群规矩写platforms.wecom.channel_overrides.<群id>.system_prompt(网关层)。group_policy=allowlist仅bobobears;群内只收@被动回复,主动推送需另建webhook
§
桌面=xrdp DISPLAY :10(2560x1440单屏)；fcitx4由systemd用户单元 fcitx-ime.service 常驻(勿在网关内启动)。fcitx 输入法失效：fcitx 可能比 Xorg :10 先启动(差几十秒)→日志 FATAL xim.c:134 X11 未初始化，systemd 仍 active 但 X 连接死、打不出中文；诊断对比 ps -o lstart fcitx 与 Xorg :10 启动时间，修复 systemctl --user restart fcitx-ime.service，验证 XIM_SERVERS=@server=fcitx(xprop -root)。推送失败先查hosts(open.feishu.cn已改真实DNS勿pin;weixin/deepseek仍固定)；网关重启会中断cron需补跑，且网关内重启报无效，需外部终端/注销重登恢复
§
本机GB10统一内存121GiB(CPU/GPU共用)，nvidia-smi报N/A；内存耗尽加载30GB模型→NVRM NV_ERR_NO_MEMORY→整机硬挂。llama-server.service(user) 127.0.0.1:1234 载DaisyRose-27B(~/models/daisyrose-27b)；mem-guard.timer WARN<55G/CRIT<30G/DANGER<10G(~/.local/bin/mem-guard.sh)。llama-run.sh预检<55G、--mmproj视觉、prompt cache~7.5G基线54-55G 详见 skill lm-studio
§
记忆规范：更新时精化而非覆盖，变更留旧值→新值+原因+日期；stale条目主动标记。周度consolidation cron周六17:30。任务结束须明说结论
§
华中路街道社区卫生服务中心（金医生单位，公文落款/资金拨付申请用）：全称『安庆市迎江区华中路街道社区卫生服务中心』，账号34001685808053007634，开户行建行安庆华中路支行
§
知识库入库工作流偏好：先出待入库清单→用户确认→批量执行，不自动入库（2026-11-03 用户纠正）
§
DSA(~/dsa)须 env -u PYTHONPATH ./venv/bin/python；含db的heredoc被拦→写scratch脚本。其余坑(ETF 159xxx前缀sz/512710补数/卖点表sell_rules)见 skill daily-stock-analysis references/hermes-runtime-quirks.md
§
个人健康资料：~/Documents/个人健康/（票据/存原图 + 按日期 md + _索引.md）；票据只记单味规格不推算剂数
§
随访表输出目录：金医生指定保存到 ~/下载/精神障碍管理/2026/2026.12/随访记录/随访记录表2/（2026-12-24确认），一直沿用直到他明确说进入新目录。默认值口径(2026-12-21定稿)：随访形式2/对象2/危险性0/症状第12格=12(其他 无)/社会功能全2/危险行为第7格=7(无)/关锁1/住院0/实验室1/依从1/不良反应1/疗效3/转诊1-1/康复措施1+4/分类3(稳定)。详见 skill smd-patient-db
§
持仓(2026-12-31)：三佳科技1900股已清仓@19.45(成本25.27)；军工ETF 512710已清仓@0.563(成本0.60)。现持：159819 AI ETF 47400份@1.329、515080红利 10000份@1.552、510500中证500 1700份@6.38、002966苏州银行500股(负成本)。自选股池=~/dsa/.env STOCK_LIST