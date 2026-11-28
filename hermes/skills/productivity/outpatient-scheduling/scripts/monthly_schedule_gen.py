#!/usr/bin/env python3
"""
门诊月度排班表生成器（通用版）

用法: python3 monthly_schedule_gen.py <YYYY-MM>
示例: python3 monthly_schedule_gen.py 2027-01

从上一月的排班表读取末月状态，推导本月排班，生成 Excel 到 ~/下载/门诊排班/。
人员固定：二院派遣（姜湛乾）、陈东升、孙闪闪。

规则详见 SKILL.md。
"""
import sys
import calendar
import os
import re
from datetime import date, timedelta
from collections import Counter

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.properties import PageSetupProperties

# ============================================================
# 常量
# ============================================================
ROTATION = ["二院派遣", "陈东升", "孙闪闪"]
WD_CN = ['一', '二', '三', '四', '五', '六', '日']  # Mon=0 .. Sun=6
OUT_DIR = os.path.expanduser("~/下载/门诊排班")


def get_state_from_prev(prev_path, target_year, target_month):
    """从上一月排班表读取月末最后一天的状态。
    返回 dict: {date, week, weekday_idx, early, late, backup, off}
    """
    wb = load_workbook(prev_path)
    ws = wb.active
    last_data = None

    for r in ws.iter_rows(min_row=1, max_row=ws.max_row, values_only=True):
        date_val, wd = r[0], r[1]
        if not date_val:
            continue
        wd_s = str(wd).strip() if wd else ''
        if wd_s in ('一', '二', '三', '四', '五', '六', '日'):
            last_data = {
                'date': str(date_val).strip(),
                'week': wd_s,
                'early': str(r[2]).strip() if r[2] else '',
                'late': str(r[3]).strip() if r[3] else '',
                'backup': str(r[4]).strip() if r[4] else '',
                'off': str(r[5]).strip() if r[5] else '',
            }

    if last_data is None:
        raise ValueError(f"未从 {prev_path} 读取到排班数据")

    # 确定上月最后一天的日期（用于 weekday）
    last_date_str = last_data['date']  # e.g. "11/30" or "10/31"
    parts = last_date_str.split('/')
    if len(parts) == 2:
        m, d = int(parts[0]), int(parts[1])
        if m < target_month:
            yr = target_year
        else:
            yr = target_year - 1
        last_d = date(yr, m, d)
        last_data['weekday_idx'] = last_d.weekday()  # Mon=0
        last_data['actual_date'] = last_d

    # Clean off: '-' means no off person
    if last_data['off'] == '-':
        last_data['off'] = ''

    return last_data


def _non_backup_two(backup_person):
    """返回非备班的两人列表（按 ROTATION 顺序）"""
    return [p for p in ROTATION if p != backup_person]


def gen_schedule(year, month, prev_last_day):
    """推导本月排班。
    prev_last_day: dict from get_state_from_prev
    返回 list of tuples: (date_str, wd_cn, early, late, backup, off, is_weekend)
    """
    first_d = date(year, month, 1)
    first_wd = first_d.weekday()  # Mon=0
    days_in_month = calendar.monthrange(year, month)[1]

    prev_early = prev_last_day['early']
    prev_late = prev_last_day['late']
    prev_backup = prev_last_day['backup']
    prev_off = prev_last_day['off']
    prev_date = prev_last_day['actual_date']  # actual date object

    # --- Determine backup person for the first week of this month ---
    # Monday of the week containing day 1 of this month
    month_week1_monday = first_d - timedelta(days=first_wd)
    # Monday of the week containing prev_last_day
    prev_week_monday = prev_date - timedelta(days=prev_date.weekday())

    # If same natural week → backup person unchanged
    if month_week1_monday == prev_week_monday:
        first_week_backup = prev_backup if prev_backup else ROTATION[0]
    else:
        # Count week boundaries crossed
        # Each Monday after prev_week_monday up to and including month_week1_monday = one rotation step
        weeks_crossed = int((month_week1_monday - prev_week_monday).days / 7)
        prev_idx = ROTATION.index(prev_backup) if prev_backup in ROTATION else 0
        first_week_backup = ROTATION[(prev_idx + weeks_crossed) % 3]

    # --- Day-by-day generation ---
    sched = []
    # State from previous month's last day
    cur_early = prev_early
    cur_late = prev_late
    cur_off = prev_off  # may be '' (e.g. prev was Thu with no off)

    for day in range(1, days_in_month + 1):
        d = date(year, month, day)
        wd = d.weekday()  # Mon=0..Sun=6
        wd_cn = WD_CN[wd]
        date_str = f"{month}/{day}"
        is_weekend = wd >= 4  # Fri=4, Sat=5, Sun=6

        # Determine this day's backup person (only Mon-Thu have backup)
        week_monday = d - timedelta(days=wd)
        w_offset = int((week_monday - month_week1_monday).days / 7)
        if wd <= 3:
            backup_person = ROTATION[(ROTATION.index(first_week_backup) + w_offset) % 3]
        else:
            backup_person = ''  # no backup on Fri/Sat/Sun

        # --- Assign early, late, off based on weekday ---

        if wd == 0:  # Monday
            # 周一早班规则：
            # 1. 上月末（或上周日）晚班人 → 周一早班
            # 2. 如果晚班人 == 本周备班人 → 休班人（或另一非备班人）做周一早班
            # 3. 如果周一早班 == 上周日晚班（连续两天同班）→ 休班人做早班
            if cur_late == backup_person:
                # Rule 2: late person is backup → use off person or the other non-backup
                if cur_off and cur_off != backup_person:
                    early = cur_off
                else:
                    early = [p for p in ROTATION if p != backup_person and p != cur_late][0]
            else:
                early = cur_late  # Rule 1: prev late → Monday early
                # Rule 3: check consecutive same shift
                if early == cur_early:
                    # Same person did early shift two days in a row → switch
                    if cur_off and cur_off != backup_person:
                        early = cur_off
                    else:
                        early = [p for p in ROTATION if p != backup_person and p != cur_late][0]
            # 晚班 = 非备班、非早班的第三人
            late = [p for p in ROTATION if p != backup_person and p != early][0]
            off = ''
            new_backup = backup_person

        elif wd in (1, 2, 3):  # Tue, Wed, Thu
            # 非备班的两人逐日交替: early = yesterday's late, late = yesterday's early
            nb = _non_backup_two(backup_person)
            if cur_early in nb and cur_late in nb:
                early = cur_late
                late = cur_early
            else:
                # Fallback: find the two non-backup people, swap from yesterday
                early = nb[0] if cur_early == nb[1] else (nb[1] if cur_early == nb[0] else nb[0])
                late = nb[1] if early == nb[0] else nb[0]
            off = ''
            new_backup = backup_person

        elif wd == 4:  # Friday
            # 备班人休假, 非备班两人继续交替
            # The backup person this week (from Mon-Thu)
            week_monday_fri = d - timedelta(days=4)
            w_offset_fri = int((week_monday_fri - month_week1_monday).days / 7)
            backup_this_week = ROTATION[(ROTATION.index(first_week_backup) + w_offset_fri) % 3]

            nb = _non_backup_two(backup_this_week)
            if cur_early in nb and cur_late in nb:
                early = cur_late
                late = cur_early
            else:
                early = nb[0] if cur_early == nb[1] else nb[1]
                late = nb[1] if early == nb[0] else nb[0]
            off = backup_this_week  # 备班人周五休
            new_backup = ''

        elif wd == 5:  # Saturday
            # 周五晚班人→周六早班, 周五休班人→周六晚班
            early = cur_late   # 周五晚班人 → 周六早班
            late = cur_off     # 周五休班人 → 周六晚班
            off = [p for p in ROTATION if p != early and p != late][0]
            new_backup = ''

        elif wd == 6:  # Sunday
            # 周六晚班人→周日早班, 周六休班人→周日晚班
            early = cur_late   # 周六晚班人 → 周日早班
            late = cur_off     # 周六休班人 → 周日晚班
            off = [p for p in ROTATION if p != early and p != late][0]
            new_backup = ''

        sched.append((date_str, wd_cn, early, late, new_backup, off, is_weekend))

        # Update state for next day
        cur_early = early
        cur_late = late
        cur_off = off

    return sched


def build_week_groups(sched, year):
    """将排班数据按自然周分组，返回 [(week_monday_date, [items])]"""
    groups = []
    cur_week_start = None
    cur_items = []

    for item in sched:
        date_str, wd_cn = item[0], item[1]
        m, d = int(date_str.split('/')[0]), int(date_str.split('/')[1])
        day_date = date(year, m, d)
        week_monday = day_date - timedelta(days=day_date.weekday())

        if week_monday != cur_week_start:
            if cur_items:
                groups.append((cur_week_start, cur_items))
            cur_week_start = week_monday
            cur_items = [item]
        else:
            cur_items.append(item)
    if cur_items:
        groups.append((cur_week_start, cur_items))

    return groups


def find_prev_schedule(year, month):
    """查找上月排班表文件"""
    pm, py = (month - 1, year) if month > 1 else (12, year - 1)
    candidates = [
        os.path.join(OUT_DIR, f"排班表_{py}年{pm}月.xlsx"),
        os.path.expanduser(f"~/下载/排班表_{py}年{pm}月.xlsx"),
    ]
    for c in candidates:
        if os.path.exists(c):
            return c
    return None


def write_excel(sched, year, month, path):
    """生成 Excel 排班表"""
    days_in_month = calendar.monthrange(year, month)[1]

    wb = Workbook()
    ws = wb.active
    ws.title = "排班表"

    # Styles (与 skill 规范一致：深字浅底，微信预览可见)
    hf = Font(name="微软雅黑", bold=True, size=11, color="1A1A1A")
    hfl = PatternFill("solid", fgColor="D9D9D9")
    wlf = PatternFill("solid", fgColor="D3D1C7")
    dfl = PatternFill("solid", fgColor="F1EFE8")
    wf = PatternFill("solid", fgColor="FAEEDA")
    wdf = PatternFill("solid", fgColor="FAC775")
    ef = Font(name="微软雅黑", bold=True, size=11, color="0C447C")
    lf = Font(name="微软雅黑", bold=True, size=11, color="712B13")
    bf = Font(name="微软雅黑", bold=True, size=11, color="085041")
    offf = Font(name="微软雅黑", bold=True, size=11, color="A32D2D")
    df = Font(name="微软雅黑", bold=True, size=11, color="888780")
    lab = Font(name="微软雅黑", bold=True, size=11, color="2C2C2A")
    nf = Font(name="微软雅黑", size=11, color="444441")
    th = Border(
        left=Side(style="thin", color="B4B2A9"),
        right=Side(style="thin", color="B4B2A9"),
        top=Side(style="thin", color="B4B2A9"),
        bottom=Side(style="thin", color="B4B2A9"),
    )
    ca = Alignment(horizontal="center", vertical="center")
    la = Alignment(horizontal="left", vertical="center")

    # Title
    ws.merge_cells("A1:F1")
    ws["A1"] = f"{year}年{month}月工作排班表（{month}月1日 — {month}月{days_in_month}日）"
    ws["A1"].font = Font(name="微软雅黑", bold=True, size=14, color="2C2C2A")
    ws["A1"].alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[1].height = 32

    # Headers
    headers = ["日期", "星期", "早班\n08:00-14:00", "晚班\n14:00-20:00", "备班\n08:00-12:00\n+14:00-17:30", "休假"]
    ws.row_dimensions[3].height = 58
    for i, h in enumerate(headers, 1):
        c = ws.cell(row=3, column=i, value=h)
        c.font = hf
        c.fill = hfl
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        c.border = th

    # Build week groups for headers
    week_groups = build_week_groups(sched, year)

    # Determine backup person per week (from Mon-Thu items)
    week_backup = {}
    for w_monday, items in week_groups:
        for it in items:
            if it[1] in ('一', '二', '三', '四') and it[4]:
                week_backup[w_monday] = it[4]
                break
        else:
            for it in items:
                if it[1] == '五' and it[5]:
                    week_backup[w_monday] = it[5]
                    break

    # Write schedule with week headers
    row = 4
    week_num = 0
    prev_week_monday = None

    for item in sched:
        date_str, wd_cn, early, late, backup, off_p, is_we = item
        m_val, d_val = int(date_str.split('/')[0]), int(date_str.split('/')[1])
        day_date = date(year, m_val, d_val)
        week_monday = day_date - timedelta(days=day_date.weekday())

        # New week header?
        if week_monday != prev_week_monday:
            week_num += 1
            prev_week_monday = week_monday
            wlabel = week_backup.get(week_monday, "?")

            # Week date range (clamped to show actual dates)
            wk_start = week_monday
            wk_end = week_monday + timedelta(days=6)
            wk_start_label = f"{wk_start.month}/{wk_start.day}"
            wk_end_label = f"{wk_end.month}/{wk_end.day}"

            # Notes
            notes = []
            if week_monday < date(year, month, 1):
                notes.append("跨月延续上月末班次")

            # Count days in this month for this week
            days_this_month = []
            for it in sched:
                mm, dd = int(it[0].split('/')[0]), int(it[0].split('/')[1])
                item_date = date(year, mm, dd)
                if item_date - timedelta(days=item_date.weekday()) == week_monday:
                    days_this_month.append(it)
            if len(days_this_month) < 7:
                last_day_wd = days_this_month[-1][1] if days_this_month else ''
                notes.append(f"仅至周{last_day_wd}")

            note_str = "（" + "，".join(notes) + "）" if notes else ""
            hdr = f"第{week_num}周 ({wk_start_label}-{wk_end_label})  |  备班人员：{wlabel}{note_str}"
            ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=6)
            c = ws.cell(row=row, column=1, value=hdr)
            c.font = lab
            c.fill = wlf
            c.alignment = la
            c.border = th
            for cc in range(2, 7):
                ws.cell(row=row, column=cc).fill = wlf
                ws.cell(row=row, column=cc).border = th
            ws.row_dimensions[row].height = 24
            row += 1

        # Data row
        data = [date_str, wd_cn, early, late, backup if backup else "-", off_p if off_p else "-"]
        for c_idx, val in enumerate(data, 1):
            cell = ws.cell(row=row, column=c_idx, value=val)
            cell.border = th
            cell.alignment = ca
            if c_idx == 1:
                cell.fill = wdf if is_we else dfl
                cell.font = lab
            elif c_idx == 2:
                cell.fill = wf if is_we else dfl
                cell.font = lab
            else:
                if is_we:
                    cell.fill = wf
                # 派遣人员标红底黑字
                rfl = PatternFill("solid", fgColor="FF6666")
                if val == "二院派遣":
                    cell.font = nf
                    cell.fill = rfl
                elif c_idx == 3:
                    cell.font = ef
                elif c_idx == 4:
                    cell.font = lf
                elif c_idx == 5:
                    cell.font = df if val == "-" else bf
                elif c_idx == 6:
                    cell.font = df if val == "-" else offf
        ws.row_dimensions[row].height = 24
        row += 1

    # Column widths
    ws.column_dimensions["A"].width = 10
    ws.column_dimensions["B"].width = 8
    ws.column_dimensions["C"].width = 18
    ws.column_dimensions["D"].width = 18
    ws.column_dimensions["E"].width = 24
    ws.column_dimensions["F"].width = 42

    # Page setup: landscape A4
    ws.page_setup.orientation = 'landscape'
    ws.page_setup.paperSize = ws.PAPERSIZE_A4
    ws.page_setup.fitToWidth = 1
    ws.page_setup.fitToHeight = 0
    ws.sheet_properties.pageSetUpPr = PageSetupProperties(fitToPage=True)
    ws.page_margins.left = 0.3
    ws.page_margins.right = 0.3
    ws.print_title_rows = '3:3'

    wb.save(path)
    return path


def audit_schedule(sched, year, prev_last_day=None):
    """审计排班数据，返回错误列表"""
    errors = []

    # 1. 同日早≠晚
    for item in sched:
        date_str, wd, early, late, backup, off_p, is_we = item
        if early and early == late:
            errors.append(f"[{date_str}] 早班=晚班={early}")

    # 2. 连续两天相同班次（含上月末→本月第1天边界）
    all_items = []
    if prev_last_day:
        all_items.append(('上月末', prev_last_day['week'], prev_last_day['early'], prev_last_day['late']))
    for item in sched:
        all_items.append((item[0], item[1], item[2], item[3]))

    for i in range(1, len(all_items)):
        prev_d, prev_wd, prev_e, prev_l = all_items[i-1]
        cur_d, cur_wd, cur_e, cur_l = all_items[i]
        if prev_e and cur_e and prev_e == cur_e:
            errors.append(f"[{prev_d}→{cur_d}] 连续早班={cur_e}")
        if prev_l and cur_l and prev_l == cur_l:
            errors.append(f"[{prev_d}→{cur_d}] 连续晚班={cur_l}")

    # 3. 休假顺序（六=周五早班人，日=周五晚班人）
    week_items = {}
    for item in sched:
        date_str, wd_cn = item[0], item[1]
        m, d = int(date_str.split('/')[0]), int(date_str.split('/')[1])
        day_date = date(year, m, d)
        week_monday = day_date - timedelta(days=day_date.weekday())
        week_items.setdefault(week_monday, []).append(item)

    for w_mon, items in sorted(week_items.items()):
        fri = next((it for it in items if it[1] == '五'), None)
        sat = next((it for it in items if it[1] == '六'), None)
        sun = next((it for it in items if it[1] == '日'), None)

        if fri and sat and sat[5] and fri[2]:
            if sat[5] != fri[2]:
                errors.append(f"[{sat[0]}(六)] 休假={sat[5]}，应休={fri[2]}（周五早班人）")
        if fri and sun and sun[5] and fri[3]:
            if sun[5] != fri[3]:
                errors.append(f"[{sun[0]}(日)] 休假={sun[5]}，应休={fri[3]}（周五晚班人）")

    # 4. 备班轮换顺序
    backups_in_order = []
    for w_mon, items in sorted(week_items.items()):
        for it in items:
            if it[1] in ('一', '二', '三', '四') and it[4]:
                backups_in_order.append(it[4])
                break
    for i in range(1, len(backups_in_order)):
        prev_idx = ROTATION.index(backups_in_order[i-1])
        expected_next = ROTATION[(prev_idx + 1) % 3]
        if backups_in_order[i] != expected_next:
            errors.append(f"备班轮换错误：{backups_in_order[i-1]} → {backups_in_order[i]}，应为 {expected_next}")

    # 5. 备班覆盖：周一~四有备班，五六日无备班
    for item in sched:
        date_str, wd_cn, early, late, backup, off_p, is_we = item
        if wd_cn in ('一', '二', '三', '四') and not backup:
            errors.append(f"[{date_str}] 周一~周四缺备班")
        if wd_cn in ('五', '六', '日') and backup:
            errors.append(f"[{date_str}] 周五~周日不应有备班，实际={backup}")

    # 6. 早晚班覆盖
    for item in sched:
        if not item[2] or not item[3]:
            errors.append(f"[{item[0]}] 早/晚班缺失")

    return errors


def main():
    if len(sys.argv) < 2:
        print("用法: python3 monthly_schedule_gen.py <YYYY-MM>")
        print("示例: python3 monthly_schedule_gen.py 2027-01")
        sys.exit(1)

    ym = sys.argv[1].strip()
    parts = ym.split('-')
    if len(parts) != 2:
        print(f"❌ 格式错误: {ym}，应为 YYYY-MM")
        sys.exit(1)
    year, month = int(parts[0]), int(parts[1])

    if not (1 <= month <= 12):
        print(f"❌ 月份无效: {month}")
        sys.exit(1)

    os.makedirs(OUT_DIR, exist_ok=True)

    # Find previous month's schedule
    prev_path = find_prev_schedule(year, month)
    if prev_path is None:
        pm, py = (month - 1, year) if month > 1 else (12, year - 1)
        print(f"❌ 找不到上月排班表（{py}年{pm}月），无法推导本月排班")
        print(f"   已查找:")
        print(f"     {os.path.join(OUT_DIR, f'排班表_{py}年{pm}月.xlsx')}")
        print(f"     {os.path.expanduser(f'~/下载/排班表_{py}年{pm}月.xlsx')}")
        sys.exit(1)

    print(f"📖 读取上月排班表: {prev_path}")
    prev_last_day = get_state_from_prev(prev_path, year, month)
    print(f"   上月末: {prev_last_day['date']}({prev_last_day['week']}) "
          f"早={prev_last_day['early']} 晚={prev_last_day['late']} "
          f"备={prev_last_day['backup'] or '无'} 休={prev_last_day['off'] or '无'}")

    # Generate schedule
    sched = gen_schedule(year, month, prev_last_day)
    print(f"📅 推导 {year}年{month}月排班: {len(sched)} 天")

    # Audit
    errors = audit_schedule(sched, year, prev_last_day)
    print(f"\n{'═' * 15} 审计验证 {'═' * 15}")
    if errors:
        print(f"🔴 发现 {len(errors)} 个问题:")
        for e in errors:
            print(f"  {e}")
    else:
        print("✅ 审计全部通过！")
        print("  1. 当日早班≠晚班 ✓")
        print("  2. 连续两天早/晚班不重复（含上月末边界）✓")
        print("  3. 休假顺序正确 ✓")
        print("  4. 备班轮换顺序正确 ✓")
        print("  5. 备班覆盖正确（周一~四有，五六日无）✓")

    # Write Excel
    out_path = os.path.join(OUT_DIR, f"排班表_{year}年{month}月.xlsx")
    if os.path.exists(out_path):
        import time
        bak = out_path + f".bak-{time.strftime('%H%M%S')}"
        os.rename(out_path, bak)
        print(f"📦 已备份旧文件: {bak}")

    write_excel(sched, year, month, out_path)
    print(f"\n✅ 已生成: {out_path}")

    # Print schedule summary
    print(f"\n{'─' * 40}")
    print(f"排班预览:")
    for item in sched:
        date_str, wd, early, late, backup, off_p, is_we = item
        line = f"  {date_str}({wd}) 早:{early} 晚:{late}"
        if backup:
            line += f" 备:{backup}"
        if off_p:
            line += f" 休:{off_p}"
        if is_we:
            line += " 🔸"
        print(line)
    print(f"{'─' * 40}")

    return out_path


if __name__ == '__main__':
    main()