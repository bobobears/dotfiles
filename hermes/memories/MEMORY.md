LAN 192.168.31.0/24, 路由 .1, Dell .113, 本机 .149。局域网端口：HRMS 8000、会议通知 8077、dsh-web 3080(token从journal取)。systemd陷阱：ExecStartPre 里 pkill -f "xxx" 会匹配到执行它的 sh -c 自身命令行致自杀重启循环，用 pgrep -x <进程名> -f 精确匹配。改/etc/hosts用pkexec sed -i
§
新技能安全审计规则：创建/安装任何新技能后，必须用 security-audit 的 audit_skills.py 审计该技能（批量入库等场景用户也会主动要求），确认无 HIGH/MEDIUM 问题才交付。
§
三者DM策略均pairing。WeCom自建应用回调需公网HTTPS; 日志查 logs/gateway.log。微信渠道启用中(enabled=true；旧值false→true：2026-11-12用户澄清『解除微信托管』=解除监管+停发18:00简报,非断开渠道；日报cron f61b57775a68已删)；cron通知统一走飞书
§
通达信盘后数据已失效(2026-11核实thinclient_drives/E:仅剩HermesBackup)。行情改用：腾讯K线 proxy.finance.qq.com/ifzqgtimg/appstock/app/newfqkline/get?param={sh|sz}{code},day,,,N, （不复权2000根≈8年，qfq前复权仅~640根）；批量行情 qt.gtimg.cn 100只/请求；新浪 hq.sinajs.cn(GBK需Referer)；东财F10实控人 emweb.securities.eastmoney.com/PC_HSF10/ShareholderResearch/PageAjax?code={SH|SZ}{code} 取sjkzr[0].HOLDER_NAME；东财push2限流不可用
§
salary_basics: 8分类41条。加班一般50/节日100/春节160元/天。公积金按行政级5档(正职7500~无级别2500)
§
HRMS admin 账号密码: admin / admin123（SHA256 哈希存于 db/hrms.db users 表）。数据库路径: /home/bobobears/hrms/db/hrms.db（非 backend/employees.db，后者为空文件）。systemd user service 位于 ~/.config/systemd/user/hrms.service，已修复 User= 指令问题。
§
本地模型=DaisyRose-27B-Q8_0(RadixArk开源,基于Qwen3.8-27B RL微调,视觉,~/models/daisyrose-27b/29GB；旧Qwen3.8保留)。id daisyrose-27b@q8_0,别名含qwen3.8-27b@q8_0(DSA fallback有效)；11-24上下文64K→128K：llama -c 393216(-np 3,slot 131072)+Hermes context_length 131072；118K tokens实测201s通过。cron固定deepseek-flash，改provider不影响cron
§
HRMS薪酬:手动修改优先——基本工资、四项补助(行政/岗位/技能/工龄)、社保、公积金一旦手动改,新建工资表沿用上月手动值不重算;结算考勤不覆盖deduct_social/deduct_housing/deduct_other。病/事假日工资基数=(基本工资+岗位+技能+工龄+行政+特殊补助)/21.75;deduct_*_day=0按比例(事假全额/病假30%),>0为固定金额
§
HRMS 返聘人员不计工龄：employment_type='返聘' 时 allow_seniority=0。
§
HRMS考勤结算：api_batch_settle_attendance 用 round(float()*rate,2) 非 int()，避免0.5次外勤被截断为0
§
HRMS 工资表固定排序(27人)由 employees.display_order 字段决定，名单见库内
§
用户偏好：先看效果再决定。门诊排班cron 6c05ac36dc6f（每月20号10:00生成**下月**表→微信，12/20→2027-01表，脚本monthly_schedule_gen.py，hrms/venv python，输出~/下载/门诊排班/）
§
GGUF/大模型下载走ModelScope：文件列表 /api/v1/models/{repo}/repo/files?Revision=master&Recursive=true，直链 /models/{repo}/resolve/master/{文件}。aria2c加UA；预分配大小会假装完成，须sha256验证
§
GitHub Releases 镜像：ghproxy.com 超时不可用，ghfast.top 可用且快
§
重型精神障碍患者库:~/smd_db/(smd.db+smd.py),建库2026-08-25(首批105人),现112在册(seq_no最大115)。新增先查change_log同姓同名防重,再INSERT patients(seq_no=max+1)+change_log留痕。seq_no管理序号,花名册呈现号导出重编勿混;.bak在~/下载/精神障碍管理/。只用本地模型。导出新增行格式统一纳入外边框(make_table.py base_row回退)。国标14表已建库(forms_schema.py);每新增对象必填四表:5知情同意/6基本信息/7补充表/8随访记录,smd.py forms核查
§
公卫工作量统计表：~/private_db/knowledge/medical/工作量统计/YYYY年M月公卫工作量统计表.xlsx，录入后同步~/下载/精神障碍管理/YYYY.M/同名文件。列：序号|时间|姓名|档案录入(份)|电话访视(次)|上门访视(次)|其他；新增患者记"其他"列"新增N份"，不编造未汇报条目
§
Hermes web 后端=tavily(密钥在.env)，firecrawl 作 keyless 兜底；排障见 skill: hermes-web-search-backend
§
企微机器人显示名『大卫』(config system_prompt自称大卫，企微后台改名)。群chatid=wr7Gw1CwAAEFxK5lWVLCSXk6NC-rnVKg(华中路中心,单位办公群仅办公事务,禁股票/私人话题)。群规矩写platforms.wecom.channel_overrides.<群id>.system_prompt(网关层)。group_policy=allowlist仅bobobears;群内只收@被动回复,主动推送需另建webhook
§
本机桌面=xrdp DISPLAY :10(2560x1440，单屏)。输入法 fcitx4 由 systemd 用户单元 fcitx-ime.service 常驻，勿在网关内启动(网关重启即丢)。推送失败先查hosts(open.feishu.cn已改真实DNS勿pin;weixin/deepseek仍固定);网关重启会中断运行中cron,修完手动补跑;网关内下发重启报无效,需注销重登恢复
§
本机GB10统一内存121GiB(CPU/GPU共用)，nvidia-smi报N/A。内存耗尽加载30GB模型→NVRM NV_ERR_NO_MEMORY→整机硬挂。llama-server.service(user) 127.0.0.1:1234 加载DaisyRose-27B(~/models/daisyrose-27b)，llama-run.sh预检<55G拒载，--mmproj支持vision_analyze。mem-guard.timer按WARN<55G/CRIT<30G/DANGER<10G分级，脚本~/.local/bin/mem-guard.sh。详见skill lm-studio
§
记忆规范：更新时精化而非覆盖，变更留旧值→新值+原因+日期；stale条目主动标记。周度consolidation cron周六17:30。任务结束须明说结论
§
华中路街道社区卫生服务中心（金医生单位，公文落款/资金拨付申请用）：全称『安庆市迎江区华中路街道社区卫生服务中心』，账号34001685808053007634，开户行建行安庆华中路支行
§
知识库入库工作流偏好：先出待入库清单→用户确认→批量执行，不自动入库（2026-11-03 用户纠正）
§
【年度任务】每年11/1-12/10工作日15:30跑「地方国资年底冲量监控」cron 56d413f4c297(no_agent,~/.hermes/scripts/gz_dec_monitor.py=dsa同名同步)，监15只地方国资，判据=DIF占价≤1.5%+3日/20日量≥1.3+收阳+11月未大涨+筹码集中(东财F10 gdrs股东户数：↓=吸筹↑=派发，缓存7天)。逻辑(实证)：地方国资委每地选1-2只票年底做差价补小额缺口(非减持)。红旗/黔源/海信8年24样本18个(75%)期间最高涨幅>5%(均值+19/+9.5/+17.5%)，收涨仅62.5%、峰值集中12/13-12/31→卖点12月中下旬。历史8/8：国风新材(合肥,+33.7%)、皖通高速(安徽,+17.2%)。安徽/合肥系命中最高。指数级分析不适用
