#!/usr/bin/env python3
"""在管患者.xlsx ↔ ~/smd_db/smd.db 只读比对。
用法: ~/hrms/venv/bin/python compare_xlsx_to_db.py <在管患者.xlsx>
只读，不写库。输出三张清单：Excel有库无/库在册Excel无/字段差异。
"""
import sys, sqlite3, re
import openpyxl

XLSX = sys.argv[1] if len(sys.argv) > 1 else input("xlsx路径: ")
DB = "/home/bobobears/smd_db/smd.db"
PREFIXES = ["安徽省安庆市迎江区", "安徽省安庆市", "安庆市迎江区"]
DIAG_KW = ["精神分裂", "双相", "情感", "发育迟滞", "癫痫", "偏执", "分裂情感",
           "强迫", "抑郁", "躁狂", "神经症", "脑损害"]

def a_tail_differs(a, b):
    """地址比末8字（详略差异不算），短于8字则全串比。"""
    if len(a) >= 8 and len(b) >= 8:
        return a[-8:] != b[-8:]
    return a != b

def norm_addr(a):
    if not a:
        return ""
    a = str(a).strip()
    for p in PREFIXES:
        if a.startswith(p):
            return a[len(p):]
    return a

def norm_phone(p):
    return re.sub(r"[\s-]", "", str(p or "").strip())

def norm_gender(g):
    g = str(g or "").strip()
    return {"男性": "男", "女性": "女"}.get(g, g)

wb = openpyxl.load_workbook(XLSX, data_only=True)
ws = wb.active
headers = [str(c.value).strip() if c.value else "" for c in ws[1]]
print("表头:", headers)
rows = [dict(zip(headers, list(r))) for r in ws.iter_rows(min_row=2, values_only=True)
        if any(v is not None and str(v).strip() for v in r)]
print("Excel 行数:", len(rows))

conn = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
conn.row_factory = sqlite3.Row
cur = conn.cursor()
cur.execute("SELECT * FROM patients WHERE status='在册'")
db_rows = [dict(r) for r in cur.fetchall()]
cur.execute("SELECT * FROM patients WHERE status IN ('已转出','转出')")
db_out = [dict(r) for r in cur.fetchall()]
print("DB 在册:", len(db_rows), " 已转出:", len(db_out))

by_id = {r["id_card"]: r for r in db_rows if r.get("id_card")}
by_name = {r["name"]: r for r in db_rows if r.get("name")}

xlsx_only, mismatches = [], []
for i, xr in enumerate(rows, 1):
    name = str(xr.get("患者姓名") or "").strip()
    idc = str(xr.get("证件号") or "").strip()
    rec = by_id.get(idc) or by_name.get(name)
    if not rec:
        hit = [o for o in db_out if o.get("id_card") == idc or o.get("name") == name]
        xlsx_only.append((i, name, idc, f"DB已{hit[0]['status']}" if hit else "DB无此记录"))
        continue
    d = []
    if name and rec["name"] and name != rec["name"]:
        d.append(f"姓名 Excel={name} DB={rec['name']}")
    xg = norm_gender(xr.get("性别"))
    if xg and rec.get("gender") and xg != rec["gender"]:
        d.append(f"性别 Excel={xg} DB={rec['gender']}")
    xd, dd = str(xr.get("目前诊断") or "").strip(), str(rec.get("diagnosis") or "").strip()
    if xd and dd and dd not in xd and xd not in dd and not any(k in xd and k in dd for k in DIAG_KW):
        d.append(f"诊断 Excel={xd} DB={dd}")
    xgu, dgu = str(xr.get("监护人姓名") or "").strip(), str(rec.get("guardian_name") or "").strip()
    if xgu and dgu and xgu != dgu:
        d.append(f"监护人 Excel={xgu}{'(=患者本人)' if xgu == name else ''} DB={dgu}")
    xp, dp = norm_phone(xr.get("监护人电话")), norm_phone(rec.get("phone"))
    if xp and dp and xp != dp:
        d.append(f"电话 Excel={xp} DB={dp}")
    for label, col in [("现住址", "cur_addr"), ("户籍地址", "hukou_addr")]:
        xa, da = norm_addr(xr.get("现住址详细地址" if col == "cur_addr" else "户籍详细地址")), norm_addr(rec.get(col))
        if xa and da and a_tail_differs(xa, da):
            d.append(f"{label} Excel={xa} DB={da}")
    if d:
        mismatches.append((i, name, rec["seq_no"], d))

names = {str(r.get("患者姓名") or "").strip() for r in rows}
ids = {str(r.get("证件号") or "").strip() for r in rows}
db_only = [r for r in db_rows if r["name"] not in names and str(r.get("id_card") or "") not in ids]

print(f"\n[1] Excel有/库无或已转出: {len(xlsx_only)}")
for x in xlsx_only: print("  ", x)
print(f"\n[2] 库在册/Excel无: {len(db_only)}")
for r in db_only: print(f"   seq{r['seq_no']} {r['name']} {r.get('id_card','')}")
print(f"\n[3] 字段差异: {len(mismatches)}")
for i, name, seq, d in mismatches:
    print(f"  行{i} {name}(seq{seq}):")
    for x in d: print("     -", x)
conn.close()
