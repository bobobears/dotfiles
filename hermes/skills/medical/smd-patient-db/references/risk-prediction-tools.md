# 风险预判计算器（江苏列线图 + FoVOx）：模型、映射、坑

用户问「六级评估表只能反映当下，有没有能预判趋势/危险性的量表」→ 指向本文件三个工具（列线图/FoVOx/库内自建打分表）。
只说「用现有数据打分」→ 直接用模型 3 的 `risk_assessment.py`。
六大类诊断的危险等级排序 → `diagnosis-risk-ranking.md`。
六级（0–5 级，国家规范）是**当前状态分级 + 应急处置依据**，本质回溯性；预测要用别的工具（见对话结论：BVC/DASA 24h、HCR-20 V3 6 月、FoVOx 1–2 年、江苏列线图社区 1–3 年、复发的 ESS 早期预警征兆）。

## 交付物（均在 ~/smd_db/）

| 文件 | 作用 |
|---|---|
| `risk_calc.py` | 离线计算脚本：`list` / `demo` / `single '<json>'` / `batch [--out DIR] [--summary-only]`。只读 smd.db（`file:...?mode=ro`），不写库、不联网；batch 的 stdout 只打汇总（不打姓名），逐人结果写 CSV |
| `risk_calculator.html` | 单页离线计算器（纯前端，无 CDN），两个标签页，选完即出分/区间/分层；含「与 smd.db 字段对照」折叠表 |
| 批量输出 | `~/下载/精神障碍管理/YYYY/YYYY.M/风险预判_江苏列线图_YYYYMMDD.csv`（含姓名，仅本机） |

## 模型 1：江苏社区列线图（Wang KZ 等, Sci Rep 2025;15:663）

28 000 例江苏社区在册严重精神障碍，肇事肇祸发生率 7.15%，**13 个评分项**（论文摘要写 11 个风险因素，表 4 实际 13 项），AUC 0.688，2022–23 年 2680 例验证 AUC 0.708（准确性 79.4%、敏感性 76.7%、特异性 83.6%）。

| 项 | 类别→分值 | smd.db 字段 |
|---|---|---|
| 性别 | 男 64 / 女 0 | patients.gender |
| 年龄 | ≤44→27；45–59→50；≥60→0 | patients.birth_date |
| 病程 | ≤14 年 25；15–27 年 5；≥28 年 0 | report_cards/info_supplement.first_onset_date |
| 文化程度 | 高中及以下 56；大专及以上 0 | report_cards.education / personal_info.education |
| 职业 | 无业 43；在职或退休 0 | report_cards.employment / personal_info.occupation |
| 低保 | 是 44 / 否 0 | info_supplement.economic_status=1 |
| 诊断 | 精神分裂症 24 / 非 0 | patients.diagnosis（含「精神分裂」） |
| 主要症状数 | >1 项 100；0–1 项 0 | info_supplement.past_main_symptoms / 最近一次随访 current_symptoms |
| 年精神科就诊次数 | ≥1 次 99；0 次 0 | follow_up_records form_type=1（门诊）近 12 个月计数 |
| 参加社区管理 | 不同意/未参加 76；参加 0（论文正文写 73，表 4 为 76，按表 4） | patients.status + remark 含「拒绝」 |
| 残疾人证 | 有 12 / 无 0 | info_supplement.disability_cert / personal_info.disability |
| 延误诊断 | <2 月 0；2–12 月 20；>12 月 33 | confirmed_date − first_onset_date |
| 参加社区康复 | 未参加 83；参加 0 | info_supplement.community_rehab |

总分满分 709。表 5 的 7 个锚点（72→1%、287→5%、385→10%、491→20%、562→30%、620→40%、673→50%）线性拟合得
**logit(p) = -5.141487 + 0.00764226 × 总分**（残差 <0.001），脚本/HTML 里就用这两个常数，改模型时重拟合。

⚠️ 论文自身有不一致：表 3 的部分 β 方向与「风险因素」叙述相反（如「同意参加社区管理」β=+0.577、OR 1.78；「参加社区康复」β=+0.632），部分 OR 与 β 不匹配（症状>1：β 0.764 但 OR 1.654）。**按原文表 4 分值实现**，对外只能说「相对高低提示」，不要当个体预测。

## 模型 2：FoVOx（Wolf A 等, Eur Psychiatry 2018;47:1-8）

12 项，系数取官方 oxrisk.com 页面（注：官方注明原文 Appendix 表 6 把性别与年龄系数写反了）：

| 项 | 系数 | smd.db 字段 |
|---|---|---|
| 女性 | -0.8407 | patients.gender |
| 年龄（出院时，每岁） | -0.0299 | patients.birth_date |
| 既往暴力犯罪 | +1.1682 | offense_records / report_cards.past_dangerous_behavior |
| 既往严重暴力犯罪 | -0.4480 | offense_records（严重程度） |
| 诊断：精神分裂谱系 0 / 双相 0.5994 / 单相抑郁 0.2867 / 焦虑 0.1142 / 其他 0.304 | — | patients.diagnosis |
| 物质使用障碍（住院/出院时） | -0.1188 | **库内无字段** |
| 酒精使用障碍 | +0.2288 | **库内无字段** |
| 人格障碍 | +0.3052 | patients.diagnosis（含人格障碍） |
| 入院前就业 | -0.578 | report_cards.employment / personal_info.occupation |
| 既往住院 ≥5 次 | -0.4676 | discharge_records 计数 / report_cards.past_hospitalization_count |
| 终生物质使用障碍 | +0.7964 | **库内无字段**（规则：物质使用障碍=有 → 此项必为有） |
| 住院时长 ≥12 月 | -0.4576 | discharge_records admission→discharge |

风险换算（**取自官方页面计算器 JS 的公式，已核对**）：`风险 = 1 − S0^exp(lp)`，S0(12 月)=0.9280、S0(24 月)=0.8762；
分层：<5% 低、5–20% 中、≥20% 高。原研究 AUC 0.77，24 月 5% 切点敏感性 96%/特异性 21%/PPV 19%。
⚠️ 建模人群是瑞典司法精神病院出院患者，中国 330 例验证也是司法精神病院人群 → 社区在册人群只能「参考」。

## 缺失值处理（两模型一致）

未知项不猜、不填默认：**下限 = 未知项取最有利解，上限 = 取最不利解**（FoVOx 年龄缺失时下限按 60 岁、上限按 18 岁）。缺失多时区间会很宽，这是真实数据缺口，不是 bug。

## 已知数据缺口（提高精度只能靠补录）

- 江苏 13 项里只有 5 项能从库内算出来（性别、年龄、诊断、在册状态、年就诊次数/症状数偶有）；实测 112 名在册**平均缺 8.8/13 项**。
- 缺的都能在国标表里补：report_cards（education/employment/first_onset_date/confirmed_date/past_dangerous_behavior/past_hospitalization_count）、personal_info（education/occupation）、info_supplement（economic_status/disability_cert/community_rehab/past_main_symptoms）。四表目前几乎全空（个人基本信息/补充表 0 行，报告卡 9 行但字段全空）。
- FoVOx 缺物质使用、酒精两项，库内**根本没有对应字段**，永远只能给区间。

## 用法备忘

```bash
cd ~/smd_db
python3 risk_calc.py list                      # 条目+分值/系数
python3 risk_calc.py demo                      # 3 个虚构案例自检
python3 risk_calc.py single '{"gender":"male","age":"45_59","sz":"yes"}'
python3 risk_calc.py batch --summary-only      # 只看汇总（在册人数/缺失覆盖/分层）
python3 risk_calc.py batch                     # 写 CSV 到 ~/下载/精神障碍管理/2026/2026.12/
```
HTML 单页：`~/smd_db/risk_calculator.html`（可 `desktop_preview(action="open", url=...)` 直接看）。改系数时**两个文件都要改**（py 和 html 各存一份常数），改完跑一次 `demo` 对比 HTML 输出是否一致。

## 交叉验证（改完必做）

Node 可离线验 HTML 里的纯函数：提取 `<script>` 文本、去掉 `if (typeof document !== 'undefined') init();` 后 `eval`，``calcJiangsu``/``calcFoVOx`` 的数值必须与 `risk_calc.py demo` 逐位一致（曾用 node 核对 697→54.62%、lp 0.956→17.67%、case3 区间 1.65–56.88%）。

## 模型 3：库内字段自建打分表（`risk_assessment.py`）

用户问「能不能用现有数据生成一份打分表评估危险性」→ 用 `~/smd_db/risk_assessment.py`（只读库，纯 Python，无外部模型）。
**只在江苏列线图 13 项全空时才退到这个**：它的输入全是库内已有的现成字段，当天就能出全库结果。

输出：`~/下载/精神障碍管理/YYYY/YYYY.M/危险性评估打分表_YYYYMMDD.csv`（含姓名，仅本机），列 = 序号/姓名/性别/年龄/诊断/总分/风险层/各项得分明细。

| # | 项 | 分值 | 取字段 |
|---|---|---|---|
| 1 | 危险性等级 | 0级 0 / 1级 20 / 2–3级 35 / 4–5级 50 | patients.risk_level |
| 2 | 弱监护 | 弱监护 15 / 正常 0 | patients.guardianship |
| 3 | 红色标记 | 红色 10 / 黄色 0 | patients.color_type |
| 4 | 诊断 | 精神分裂 8 / 偏执性 8 / 双相躁狂 6 / 癫痫 5 / 发育迟滞(伴发) 4 / 其他 2 | patients.diagnosis（关键词匹配，不靠等值） |
| 5 | 男性 | 男 5 | patients.gender |
| 6 | 年龄段 | <45 5 / 45–59 3 / ≥60 0 | patients.birth_date |
| 7 | 应急处置记录 | 有 20 | emergency_records 存在性 |
| 8 | 公安警情线索 | 有 10 | clue_records 存在性（见下方错位坑） |
| 9 | 长期住院 | 有 5 | patients.remark 含「长期住院」 |
| 10 | 无诊断证明 | 无 5 | patients.has_cert = 0（NULL 视为有，见 SKILL.md 字段约定） |

满分 53，分层：≥31 高（红）/ 21–30 中高（橙）/ 11–20 中低（黄）/ 0–10 低（绿）。

**报告口径**（金医生要的是能扫一眼的清单，不是模型报告）：
1. 先给分层人数表，再给高风险名单表（姓名/性别/年龄/诊断/分数/主要风险因子），按分数降序。
2. **必须点出体系局限**：这是静态快照不是预测模型；没暴力前史、没依从性、没妄想内容三个动态因子——想真能预判，最该补的字段就是这三个。
3. **必须点出权重不合理处**：唯一有实际肇事肇祸/应急处置记录的人（如周明星 34 分，排第 20）分数会低于一群只有「弱监护+红色」的未出事者。这是「事件权重偏低」的结构问题，报结论时明说，并问是否调高处置记录权重。

### 三个踩坑

- **`clue_records.patient_id` 可能存的是公安警情表的序号，不是 `patients.id`**（`number` 列与 `patient_id` 同值、又刚好撞上某个真实 id 时，join 会静默把线索算到别人头上）。核对办法：join 后比对 `clue_records.name == patients.name`，不一致就按姓名重绑，别信 patient_id。本库的吴健平就是活例（clue_records.patient_id = 28 = 警情表序号），所以他的公安线索分没算进去。
- **库内数据撑不起诊断排序**：在册 112 人里 `risk_level` 108 人是 0 级、4 人是 1 级，`offense_records` 0 行。金医生问「六大类危险程度怎么排」，答案只能引文献（见 `diagnosis-risk-ranking.md`），不要拿库内数据做统计推断——样本量差一个数量级。
- **`follow_up_records` 里 `form_type` / `risk_level` / 症状等字段大量为空**（实测 19 条里 17 条 form_type=NULL）：想用随访字段做动态风险因子前先 `SELECT COUNT(*)` 看空值率，别把空当 0。

## 红线

- 涉 ~/smd_db/ 的操作按 skill 顶部红线：**必须本地模型**。在远程会话（deepseek 等）里做这类任务时，只写代码、只跑脚本，**stdout 只打汇总计数**，绝不把姓名/诊断/联系方式打印出来；批量 CSV 只落本机磁盘。
- 计算器结果不得作为对患者的限制、标注或告知内容，只用于随访资源分配与「多看一眼」。
