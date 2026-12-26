# HRMS 运行时行为规则（从记忆库迁入，2026-12-21）

## 手动值优先原则（薪酬模块核心规则）

基本工资、四项补助（行政/岗位/技能/工龄）、社保、公积金一旦手动修改，**新建工资表沿用上月手动值，不重新自动计算**。

- 结算考勤时**不覆盖** `deduct_social` / `deduct_housing` / `deduct_other` 字段
- 这是用户明确要求的业务规则：手动修改 = 该字段进入"手动管辖"状态

## 病/事假日工资基数

```
日工资基数 = (基本工资 + 岗位补助 + 技能补助 + 工龄补助 + 行政补助 + 特殊补助) / 21.75
```

- `deduct_*_day = 0` 时按比例扣：事假全额 / 病假 30%
- `deduct_*_day > 0` 时为固定金额（直接扣该值）

## 返聘人员不计工龄

`employment_type = '返聘'` 时 `allow_seniority = 0`，无论 hire_date 是多少。

## 考勤结算取整陷阱

`api_batch_settle_attendance` 用 `round(float()*rate, 2)` 而非 `int()`，避免 0.5 次外勤津贴被截断为 0。

## 工资表固定排序

27 人工资表的固定排序由 `employees.display_order` 字段决定，名单见库内 `SELECT employee_id, name, display_order FROM employees ORDER BY display_order`。

## 门诊排班 cron

- cron ID: `6c05ac36dc6f`，每月 20 号 10:00 生成**下月**排班表 → 微信推送
- 脚本: `monthly_schedule_gen.py`
- Python: `hrms/venv/bin/python`
- 输出: `~/下载/门诊排班/`
- 用户偏好：先看效果再决定（不自动执行）
