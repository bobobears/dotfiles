#!/usr/bin/env python3
"""
fill_t8_from_template.py — 从金医生编辑的空白模板（含独立填写格单元格）生成表8随访记录 docx。

适用：2026-12-12 版模板（33 行或 35 行，自动检测）。
判断：打开模板后 dump 全部行结构（行数、每行 tc 数、□ 位置）→ 有独立 539dxa 填写格则用本脚本。

⚠️ 康复措施行的□是行内文字流（一个run含□/□/□/□/□），只替换□为全角数字，不加bdr不拆run。

⚠️ add_bdr() 必须兼容 Run 对象和 lxml 元素（本会话踩坑：AttributeError）。

用法：
    ~/hrms/venv/bin/python fill_t8_from_template.py <模板路径> <输出路径> <DATA_JSON>

DATA_JSON 示例（宋敏）：
    '{"name":"宋敏","code8":"508-04158","date":[2026,12,15],"form":2,"target":2,"risk":0,
      "symptoms12":[null,null,null,null,null,null,null,null,null,null,null,12],
      "insight":2,"sleep":2,"diet":2,"life":2,"house":2,"prod":2,"learn":2,"interact":2,
      "danger_marks":[null,null,null,null,null,null,7],"lockup":1,"hospital":0,"lab":1,"adhere":1,"side":1,"effect":3,
      "ref_sug":1,"ref_done":1,
      "rehab":[1,null,null,4,null],
      "d1name":"阿立哌唑10mg","d1dose":"10","d2name":"丙戊酸钠片100mg","d2dose":"100",
      "d1use":"用法:早 0 mg； 中 0 mg；晚 100 mg","d2use":"用法:早 0 mg； 中 0 mg；晚 100 mg",
      "category":3,"next_date":[2027,3,15]}'

解释器：~/hrms/venv/bin/python（含 python-docx + lxml）
"""
import sys, os, json
from docx import Document
from docx.oxml.ns import qn
from lxml import etree

W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'

def fw(s):
    """半角转全角"""
    return ''.join(chr(ord(ch) - 0x30 + 0xFF10) if ch.isdigit() else ch for ch in str(s))

def add_bdr(run_or_el):
    """给 run 加 bdr。兼容 python-docx Run 对象（有 _element）和 lxml 元素。"""
    el = run_or_el._element if hasattr(run_or_el, '_element') else run_or_el
    rPr = el.find(qn('w:rPr'))
    if rPr is None:
        rPr = etree.SubElement(el, qn('w:rPr'))
        el.insert(0, rPr)
    for old in rPr.findall(qn('w:bdr')):
        rPr.remove(old)
    bdr = etree.SubElement(rPr, qn('w:bdr'))
    bdr.set(qn('w:val'), 'single')
    bdr.set(qn('w:sz'), '4')
    bdr.set(qn('w:space'), '0')
    bdr.set(qn('w:color'), 'auto')
    # sz + szCs 必须同时设（只设 sz 会回退到段落默认 21=10.5pt）
    for tag in ('w:sz', 'w:szCs'):
        el2 = rPr.find(qn(tag))
        if el2 is None:
            el2 = etree.SubElement(rPr, qn(tag))
        el2.set(qn('w:val'), '12')

MISSING = []

def _cells(t, row_idx):
    """去重后的 (ci, cell) 列表（合并格只算一次）"""
    seen = set()
    out = []
    for ci, cell in enumerate(t.rows[row_idx].cells):
        key = id(cell._tc)
        if key in seen:
            continue
        seen.add(key)
        out.append((ci, cell))
    return out

def _xml_texts(tc):
    """XML 级遍历 tc 下所有 (r_el, t_el)。
    ⚠️ 不能用 cell.paragraphs / paragraph.runs —— python-docx 只返回 w:p 的直接子 w:r，
    □ 的 run 嵌在 hyperlink / smartTag / 嵌套结构里会整片漏掉且静默失败。"""
    out = []
    for r_el in tc.iter(qn('w:r')):
        for t_el in r_el.iter(qn('w:t')):
            out.append((r_el, t_el))
    return out

def _box_runs(tc):
    """XML 级找含□的 (r_el, t_el)，按文档顺序"""
    return [(r_el, t_el) for r_el, t_el in _xml_texts(tc)
            if t_el.text and '□' in t_el.text]

def fill_box(r_el, t_el, value, bdr=True):
    """把 t_el 里第一个□替换成全角 value，按需加 bdr"""
    t_el.text = t_el.text.replace('□', fw(value), 1)
    if bdr:
        add_bdr(r_el)

def replace_box_in_cell(t, row_idx, cell_idx, value, label):
    """替换该单元格中最后一个□为 value 并加 bdr。cell_idx=-1 表示最后一个 cell。"""
    cells = _cells(t, row_idx)
    ci, cell = cells[-1] if cell_idx == -1 else cells[cell_idx]
    boxes = _box_runs(cell._tc)
    if boxes:
        r_el, t_el = boxes[-1]
        fill_box(r_el, t_el, value)
        print(f'  {label}: {t_el.text!r}')
    else:
        MISSING.append(label)
        print(f'  ⚠️ {label}: 未找到□ (行{row_idx} C{ci})')

def replace_symptoms(t, row_idx, symptoms12):
    """替换目前症状的12个□（symptoms12 列表，None=不填）"""
    # 症状行第12位用半角数字（全角比□宽，且不加 bdr、不拆 run）
    for ci, cell in _cells(t, row_idx):
        for r_el, t_el in _xml_texts(cell._tc):
            if t_el.text and t_el.text.count('□') >= 2 and '/' in t_el.text:
                parts = t_el.text.split('/')
                new_parts = []
                for i, p in enumerate(parts):
                    if i < len(symptoms12) and symptoms12[i] is not None:
                        new_parts.append(str(symptoms12[i]))
                    else:
                        new_parts.append('□')
                t_el.text = '/'.join(new_parts)
                print(f'  目前症状: {t_el.text!r}')
                return
    MISSING.append('目前症状')
    print('  ⚠️ 目前症状: 未找到□串 (行7 P1 可能是图片 run，需重建文字串)')

def replace_danger(t, row_idx, danger_marks):
    """替换危险行为的□（danger_marks 列表，None=不填）。
    35行版有7个□（第7项="无"），33行版有6个□。按□ run序号定位。"""
    for ci, cell in _cells(t, row_idx):
        boxes = _box_runs(cell._tc)
        if not boxes:
            continue
        for i, (r_el, t_el) in enumerate(boxes):
            if i < len(danger_marks) and danger_marks[i] is not None:
                fill_box(r_el, t_el, danger_marks[i])
                print(f'  危险行为[{i}]: {t_el.text!r}')
        return

def replace_rehab(t, row_idx, rehab_marks):
    """替换康复措施的5个□（rehab_marks 列表，None=不填）。
    ⚠️ 康复措施的□是行内文字流（一个run含□/□/□/□/□），
    只替换□为全角数字，不加bdr不拆run（加bdr产生框中框）。"""
    for ci, cell in _cells(t, row_idx):
        if ci != 1:
            continue
        for r_el, t_el in _xml_texts(cell._tc):
            if t_el.text and t_el.text.count('□') >= 4 and '/' in t_el.text:
                parts = t_el.text.split('/')
                new_parts = []
                for i, p in enumerate(parts):
                    if i < len(rehab_marks) and rehab_marks[i] is not None:
                        new_parts.append(fw(rehab_marks[i]))
                    else:
                        new_parts.append('□')
                t_el.text = '/'.join(new_parts)
                # 不加bdr，□字符本身就是方框
                print(f'  康复措施: {t_el.text!r} (无bdr)')
                return
    MISSING.append('康复措施')
    print('  ⚠️ 康复措施: 未找到□串（空白模板行30 P1 需重建 9 run 文字串）')

def replace_referral_33row(t, row_idx, ref_sug, ref_done):
    """33行版转诊：行23合并两行，两个□分属两个段落（P0=建议转诊，P1=已转诊）"""
    for ci, cell in _cells(t, row_idx):
        if ci != 8:  # 转诊填写格在 C8
            continue
        boxes = _box_runs(cell._tc)  # 两个□分属 P0(建议转诊) / P1(已转诊)
        if len(boxes) >= 2:
            fill_box(boxes[0][0], boxes[0][1], ref_sug)
            print(f'  建议转诊: {boxes[0][1].text!r}')
            fill_box(boxes[1][0], boxes[1][1], ref_done)
            print(f'  已转诊: {boxes[1][1].text!r}')
            return
    MISSING.append('转诊')
    print(f'  ⚠️ 转诊: 未找到2个□ (行{row_idx} C8)')

def drug_row(t, row_idx, drug_name, dose):
    """填用药情况行：药名+剂量"""
    seen = set()
    for ci, cell in enumerate(t.rows[row_idx].cells):
        key = id(cell._tc)
        if key in seen:
            continue
        seen.add(key)
        if ci == 1:
            for para in cell.paragraphs:
                runs = para.runs
                # 找"药物N："后面的 run 填药名
                for i, r in enumerate(runs):
                    if '药物' in (r.text or '') and '：' in (r.text or ''):
                        if i + 1 < len(runs):
                            runs[i+1].text = drug_name
                            print(f'  行{row_idx} 药物: {drug_name}')
                        break
        if ci == 4:
            for para in cell.paragraphs:
                runs = para.runs
                # 找"剂量"后面的 run 填剂量
                for i, r in enumerate(runs):
                    if '剂量' in (r.text or ''):
                        if i + 1 < len(runs):
                            runs[i+1].text = f' {dose} '
                            print(f'  行{row_idx} 剂量: {dose}')
                        break

def usage_row(t, row_idx, drug_name, morning, mid, evening):
    """填用药指导行：药名+早/中/晚剂量"""
    seen = set()
    for ci, cell in enumerate(t.rows[row_idx].cells):
        key = id(cell._tc)
        if key in seen:
            continue
        seen.add(key)
        if ci == 1:
            for para in cell.paragraphs:
                runs = para.runs
                for i, r in enumerate(runs):
                    if '药物' in (r.text or '') and '：' in (r.text or ''):
                        if i + 1 < len(runs):
                            runs[i+1].text = drug_name
                            print(f'  行{row_idx} 药物: {drug_name}')
                        break
        if ci == 4:
            for para in cell.paragraphs:
                runs = para.runs
                if len(runs) >= 12:
                    # R0='用法' R1=':早' R2=早剂量 R3='mg' R4='；' R5='' R6='中' R7=中剂量 R8='mg' R9='；晚' R10=晚剂量 R11='mg'
                    runs[2].text = f' {morning} '
                    runs[7].text = f' {mid} '
                    runs[10].text = f' {evening} '
                    print(f'  行{row_idx} 用法: 早{morning}/中{mid}/晚{evening}')

def fill_template(tmpl_path, output_path, data):
    d = Document(tmpl_path)
    t = d.tables[0]
    nrows = len(t.rows)
    print(f'模板行数: {nrows}')

    # 检测模板版本：33行版 vs 35行版
    is_33row = (nrows == 33)
    print(f'模板版本: {"33行版" if is_33row else "35行版"}')

    # P1: 姓名 + 编号
    for child in list(d.element.body):
        if child.tag.endswith('}p'):
            texts = [t2.text or '' for t2 in child.iter(qn('w:t'))]
            full = ''.join(texts)
            if '姓名' in full:
                runs = child.findall(qn('w:r'))
                runs[1].find(qn('w:t')).text = data['name']
                # 编号区：33行版 R4/R6/R8/R10/R12/R14/R16/R18 是□（R9=－）
                # 35行版 R4/R6/R8/R9/R11/R13/R15/R17/R18 是□（R9=－无bdr）
                code8 = data['code8']  # 如 '508-04158'（8位数字，含-）
                code8_fw = fw(code8)   # 全角化
                if is_33row:
                    # 33行版：R4/R6/R8/R10/R12/R14/R16/R18 各一个□
                    code_positions = [4, 6, 8, 10, 12, 14, 16, 18]
                    for i, pos in enumerate(code_positions):
                        if pos < len(runs):
                            r = runs[pos]
                            r.find(qn('w:t')).text = code8_fw[i]
                            add_bdr(r)
                else:
                    # 35行版：R4/R6/R8/R9/R11/R13/R15/R17/R18 各一个字符
                    # R9=－（无bdr），其余是数字（有bdr）
                    code_positions = [4, 6, 8, 11, 13, 15, 17, 18]
                    for i, pos in enumerate(code_positions):
                        if pos < len(runs):
                            r = runs[pos]
                            r.find(qn('w:t')).text = code8_fw[i]
                            add_bdr(r)
                print(f'P1: {data["name"]} 编号{code8}')
                break

    # 行0: 随访日期
    y, m, dd = data['date']
    seen = set()
    for ci, cell in enumerate(t.rows[0].cells):
        key = id(cell._tc)
        if key in seen:
            continue
        seen.add(key)
        if ci == 1:
            for para in cell.paragraphs:
                runs = para.runs
                if len(runs) >= 6:
                    runs[0].text = f'   {y} '
                    runs[2].text = f' {m} '
                    runs[4].text = f' {dd} '
                    print(f'行0: {y}-{m}-{dd}')

    if is_33row:
        # === 33行版行号 ===
        # 行0 随访日期 / 行1 随访形式 / 行2 随访对象 / 行3 失访原因
        # 行4-5 死亡 / 行6 危险性 / 行7 目前症状(12□)
        # 行8-10 自知力/睡眠/饮食 / 行11-15 社会功能
        # 行16 危险行为(6□) / 行17 关锁 / 行18 住院 / 行19 实验室检查
        # 行20-22 依从性/不良反应/疗效
        # 行23 转诊(合并两行，C8有两个□分属两个段落)
        # 行24-26 用药情况 / 行27-29 用药指导
        # 行30 康复措施(5□行内) / 行31 分类 / 行32 下次日期

        replace_box_in_cell(t, 1, -1, fw(data['form']), '随访形式')
        replace_box_in_cell(t, 2, -1, fw(data['target']), '随访对象')
        replace_box_in_cell(t, 6, -1, fw(data['risk']), '危险性')
        replace_symptoms(t, 7, data.get('symptoms12', []))
        replace_box_in_cell(t, 8, -1, fw(data['insight']), '自知力')
        replace_box_in_cell(t, 9, -1, fw(data['sleep']), '睡眠')
        replace_box_in_cell(t, 10, -1, fw(data['diet']), '饮食')
        replace_box_in_cell(t, 11, -1, fw(data['life']), '生活料理')
        replace_box_in_cell(t, 12, -1, fw(data['house']), '家务')
        replace_box_in_cell(t, 13, -1, fw(data['prod']), '生产')
        replace_box_in_cell(t, 14, -1, fw(data['learn']), '学习')
        replace_box_in_cell(t, 15, -1, fw(data['interact']), '交往')
        replace_danger(t, 16, data.get('danger_marks', []))
        replace_box_in_cell(t, 17, -1, fw(data['lockup']), '关锁')
        replace_box_in_cell(t, 18, -1, fw(data['hospital']), '住院')
        replace_box_in_cell(t, 19, -1, fw(data['lab']), '实验室')
        replace_box_in_cell(t, 20, -1, fw(data['adhere']), '依从性')
        replace_box_in_cell(t, 21, -1, fw(data['side']), '不良反应')
        replace_box_in_cell(t, 22, -1, fw(data['effect']), '治疗效果')

        # 转诊：33行版行23合并两行，C8有两个□分属两个段落
        replace_referral_33row(t, 23, data['ref_sug'], data['ref_done'])

        # 用药情况/用药指导（33行版：行24-26用药情况，行27-29用药指导）
        drug_row(t, 24, data['d1name'], data['d1dose'])
        drug_row(t, 25, data.get('d2name', ''), data.get('d2dose', ''))
        usage_row(t, 27, data['d1name'], data.get('d1_morning', '0'), data.get('d1_mid', '0'), data.get('d1_evening', '0'))
        usage_row(t, 28, data.get('d2name', ''), data.get('d2_morning', '0'), data.get('d2_mid', '0'), data.get('d2_evening', '0'))

        # 康复措施（行30，5□行内文字流，不加bdr）
        replace_rehab(t, 30, data.get('rehab', [None]*5))

        # 分类 + 下次日期（33行版：行31分类，行32下次日期）
        replace_box_in_cell(t, 31, -1, fw(data['category']), '分类')
        y, m, dd = data['next_date']
        seen = set()
        for ci, cell in enumerate(t.rows[32].cells):
            key = id(cell._tc)
            if key in seen:
                continue
            seen.add(key)
            if ci == 1:
                for para in cell.paragraphs:
                    runs = para.runs
                    if len(runs) >= 6:
                        runs[0].text = f'   {y} '
                        runs[2].text = f' {m} '
                        runs[4].text = f' {dd} '
                        print(f'行32: {y}-{m}-{dd}')
    else:
        # === 35行版行号（2026-12-12模板）===
        # 行0 随访日期 / 行1 随访形式 / 行2 随访对象 / 行3 失访原因
        # 行4-5 死亡 / 行6 危险性 / 行7 目前症状(12□)
        # 行8-10 自知力/睡眠/饮食 / 行11-15 社会功能
        # 行16 危险行为(7□) / 行17 关锁 / 行18 住院 / 行19 末次出院时间
        # 行20-23 实验室/依从性/不良反应/疗效
        # 行24-25 转诊(两行各一个□)
        # 行26-28 用药情况 / 行29-31 用药指导
        # 行32 康复措施(5□行内) / 行33 分类 / 行34 下次日期

        replace_box_in_cell(t, 1, -1, fw(data['form']), '随访形式')
        replace_box_in_cell(t, 2, -1, fw(data['target']), '随访对象')
        replace_box_in_cell(t, 6, -1, fw(data['risk']), '危险性')
        replace_symptoms(t, 7, data.get('symptoms12', []))
        replace_box_in_cell(t, 8, -1, fw(data['insight']), '自知力')
        replace_box_in_cell(t, 9, -1, fw(data['sleep']), '睡眠')
        replace_box_in_cell(t, 10, -1, fw(data['diet']), '饮食')
        replace_box_in_cell(t, 11, -1, fw(data['life']), '生活料理')
        replace_box_in_cell(t, 12, -1, fw(data['house']), '家务')
        replace_box_in_cell(t, 13, -1, fw(data['prod']), '生产')
        replace_box_in_cell(t, 14, -1, fw(data['learn']), '学习')
        replace_box_in_cell(t, 15, -1, fw(data['interact']), '交往')
        replace_danger(t, 16, data.get('danger_marks', []))
        replace_box_in_cell(t, 17, -1, fw(data['lockup']), '关锁')
        replace_box_in_cell(t, 18, -1, fw(data['hospital']), '住院')
        replace_box_in_cell(t, 20, -1, fw(data['lab']), '实验室')
        replace_box_in_cell(t, 21, -1, fw(data['adhere']), '依从性')
        replace_box_in_cell(t, 22, -1, fw(data['side']), '不良反应')
        replace_box_in_cell(t, 23, -1, fw(data['effect']), '治疗效果')

        # 转诊：35行版行24和行25各有一个独立□
        replace_box_in_cell(t, 24, -1, fw(data['ref_sug']), '建议转诊')
        replace_box_in_cell(t, 25, -1, fw(data['ref_done']), '已转诊')

        # 用药情况/用药指导（35行版：行26-28用药情况，行29-31用药指导）
        drug_row(t, 26, data['d1name'], data['d1dose'])
        drug_row(t, 27, data.get('d2name', ''), data.get('d2dose', ''))
        # 35行版用法行：整段替换
        seen = set()
        for ri, drug_name, usage_str in [(29, data['d1name'], data.get('d1use', '')), (30, data.get('d2name', ''), data.get('d2use', ''))]:
            for ci, cell in enumerate(t.rows[ri].cells):
                key = id(cell._tc)
                if key in seen:
                    continue
                seen.add(key)
                if ci == 1:
                    for para in cell.paragraphs:
                        for r in para.runs:
                            if '药物' in (r.text or '') and '：' in (r.text or ''):
                                r.text = f'{r.text.split("：")[0]}：{drug_name}'
                                print(f'  行{ri} 药物: {drug_name}')
                                break
                if ci == 4:
                    for para in cell.paragraphs:
                        full = ''.join(r.text or '' for r in para.runs)
                        if '用法' in full:
                            para.runs[0].text = usage_str
                            for ri2 in range(1, len(para.runs)):
                                para.runs[ri2].text = ''
                            print(f'  行{ri} 用法: {usage_str!r}')
                            break

        # 康复措施（行32，5□行内文字流，不加bdr）
        replace_rehab(t, 32, data.get('rehab', [None]*5))

        # 分类 + 下次日期（35行版：行33分类，行34下次日期）
        replace_box_in_cell(t, 33, -1, fw(data['category']), '分类')
        y, m, dd = data['next_date']
        seen = set()
        for ci, cell in enumerate(t.rows[34].cells):
            key = id(cell._tc)
            if key in seen:
                continue
            seen.add(key)
            if ci == 1:
                for para in cell.paragraphs:
                    runs = para.runs
                    if len(runs) >= 6:
                        runs[0].text = f'   {y} '
                        runs[2].text = f' {m} '
                        runs[4].text = f' {dd} '
                        print(f'行34: {y}-{m}-{dd}')

    if MISSING:
        print('⚠️ 未填上的字段（未找到□，需查结构）: ' + '、'.join(MISSING))
    else:
        print('✅ 全部字段均已找到并填入')
    d.save(output_path)
    print(f'已保存: {os.path.getsize(output_path)} B')

if __name__ == '__main__':
    if len(sys.argv) < 4:
        print('用法: python fill_t8_from_template.py <模板> <输出> <DATA_JSON>')
        sys.exit(1)
    tmpl = sys.argv[1]
    out = sys.argv[2]
    data = json.loads(sys.argv[3])
    fill_template(tmpl, out, data)
