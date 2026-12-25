# -*- coding: utf-8 -*-
"""
分数线数据构建：历年 xlsx → 数据/fenshu.sqlite

数据源（2017—2025 共 9 年，三种表结构）：
  2025考研复试分数线/2025年…复试分数线.xlsx      32 列（含国家线差值/院校标签）
  历年考研复试分数线/2024年…复试分数线.xlsx      32 列（同上）
  历年考研复试分数线/2023研究生复试分数线.xlsx   23 列
  历年考研复试分数线/20-22研究生复试分数线.xlsx  23 列
  历年考研复试分数线/17-20研究生复试分数线.xlsx  13 列
招生计划：2025考研复试分数线/2025年…招生计划.xlsx（关联招生人数）

统一表 lines：
  year, school, school_type, college, major, code, degree_type,
  total, pol, eng, sub1, sub2, diff, region,
  is985, is211, is_dbl, is_self, ab, note
辅助表 seats：year, school, college, code, seats
辅助表 national：year, ab, total（从含差值记录反推当年国家线，便于趋势灰柱）
"""
import os
import re
import sqlite3
from collections import defaultdict

import openpyxl

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "数据", "fenshu.sqlite")

FILES_32 = [
    ("2025考研复试分数线/2025年全国高等院校硕士研究生复试分数线.xlsx", 2025),
    ("历年考研复试分数线/2024年全国高等院校硕士研究生复试分数线.xlsx", 2024),
]
FILES_23 = [
    "历年考研复试分数线/2023研究生复试分数线.xlsx",
    "历年考研复试分数线/20-22研究生复试分数线.xlsx",
]
FILES_13 = ["历年考研复试分数线/17-20研究生复试分数线.xlsx"]
FILE_SEATS = "2025考研复试分数线/2025年全国高等院校硕士研究生的招生计划.xlsx"

DEG = {"专硕": "专硕", "学硕": "学硕", "专业型硕士": "专硕", "学术型硕士": "学硕",
       "专业学位": "专硕", "学术学位": "学硕"}


def yn(v):
    return 1 if str(v or "").strip() in ("是", "Y", "1", "985", "211") else 0


def to_int(v):
    if v is None: return None
    m = re.match(r"^-?\d+", str(v).strip())
    return int(m.group(0)) if m else None


def read_rows(path, limit=None):
    wb = openpyxl.load_workbook(os.path.join(ROOT, path), read_only=True)
    ws = wb.worksheets[0]
    rows = []
    hdr = None
    for i, row in enumerate(ws.iter_rows(values_only=True)):
        if i == 0:
            hdr = row
            continue
        d = dict(zip(hdr, row))
        rows.append(d)
        if limit and len(rows) >= limit:
            break
    wb.close()
    return rows


def norm_32(path, year):
    out = []
    for d in read_rows(path):
        out.append(dict(
            year=year,
            school=(d.get("院校名称") or "").strip(),
            school_type=d.get("院校类型") or "",
            college=(d.get("招生院系") or "").strip(),
            major=(d.get("专业名称") or "").strip(),
            code=str(d.get("代码") or "").strip(),
            degree_type=DEG.get((d.get("专硕/学硕") or "").strip(), ""),
            total=to_int(d.get("总分")),
            pol=to_int(d.get("政治")), eng=to_int(d.get("外语")),
            sub1=to_int(d.get("专业课一")), sub2=to_int(d.get("专业课二")),
            diff=to_int(d.get("总分与国家线差值")),
            region=d.get("所在地") or "",
            is985=yn(d.get("985")), is211=yn(d.get("211")), is_dbl=yn(d.get("双一流")),
            is_self=yn(d.get("自划线")),
            ab=d.get("AB区") or "",
            note=d.get("备注") or "",
        ))
    return out


def norm_23(path):
    out = []
    for d in read_rows(path):
        y = to_int(d.get("年份"))
        if not y:
            continue
        out.append(dict(
            year=y,
            school=(d.get("学校") or d.get("院校名称") or "").strip(),
            school_type="",
            college=(d.get("招生院系") or d.get("院系名称") or "").strip(),
            major=(d.get("专业名称") or "").strip(),
            code=str(d.get("专业代码") or "").strip(),
            degree_type=DEG.get((d.get("硕士类型") or "").strip(), ""),
            total=to_int(d.get("总分")),
            pol=to_int(d.get("政治")), eng=to_int(d.get("英语")),
            sub1=to_int(d.get("专业课一")), sub2=to_int(d.get("专业课二")),
            diff=None,
            region=d.get("学校省份") or d.get("所在地") or "",
            is985=0, is211=0, is_dbl=0, is_self=0,
            ab="",
            note=d.get("备注") or "",
        ))
    return out


def norm_13(path):
    out = []
    for d in read_rows(path):
        y = to_int(d.get("年份"))
        if not y:
            continue
        out.append(dict(
            year=y,
            school=(d.get("学校名称") or "").strip(),
            school_type="",
            college=(d.get("院系名称") or "").strip(),
            major=(d.get("专业名称") or "").strip(),
            code=str(d.get("专业代码") or "").strip(),
            degree_type="",
            total=to_int(d.get("总分")),
            pol=to_int(d.get("政治__管综")), eng=to_int(d.get("外语")),
            sub1=to_int(d.get("业务课_一")), sub2=to_int(d.get("业务课_二")),
            diff=None,
            region="",
            is985=0, is211=0, is_dbl=0, is_self=0,
            ab="",
            note="",
        ))
    return out


def load_seats():
    """2025 招生计划 → {(school, college, code6): seats}（全日制为主，聚合求和）"""
    if not os.path.exists(os.path.join(ROOT, FILE_SEATS)):
        return {}
    agg = defaultdict(int)
    for d in read_rows(FILE_SEATS):
        school = (d.get("院校名称") or "").strip()
        college = (d.get("所属院系") or "").strip()
        code = str(d.get("专业代码") or "").strip()[:6]
        n = to_int(d.get("招生人数"))
        if school and n:
            agg[(school, college, code)] += n
    return agg


def main():
    os.makedirs(os.path.join(ROOT, "数据"), exist_ok=True)
    if os.path.exists(OUT):
        os.remove(OUT)
    db = sqlite3.connect(OUT)
    cur = db.cursor()
    cur.execute("""CREATE TABLE lines(
        id INTEGER PRIMARY KEY,
        year INT, school TEXT, school_type TEXT, college TEXT, major TEXT, code TEXT,
        degree_type TEXT, total INT, pol INT, eng INT, sub1 INT, sub2 INT, diff INT,
        region TEXT, is985 INT, is211 INT, is_dbl INT, is_self INT, ab TEXT, note TEXT)""")
    cur.execute("CREATE INDEX ix1 ON lines(year)")
    cur.execute("CREATE INDEX ix2 ON lines(school)")
    cur.execute("CREATE INDEX ix3 ON lines(major)")
    cur.execute("CREATE INDEX ix4 ON lines(code)")
    cur.execute("CREATE INDEX ix5 ON lines(region)")

    report = {}
    nat = {}

    for path, year in FILES_32:
        rows = norm_32(path, year)
        for r in rows:
            if r["diff"] is not None and r["total"] is not None and r["ab"]:
                nat.setdefault((year, r["ab"]), r["total"] - r["diff"])
        report[os.path.basename(path)] = len(rows)
        cur.executemany("""INSERT INTO lines(year,school,school_type,college,major,code,degree_type,
            total,pol,eng,sub1,sub2,diff,region,is985,is211,is_dbl,is_self,ab,note)
            VALUES(:year,:school,:school_type,:college,:major,:code,:degree_type,
            :total,:pol,:eng,:sub1,:sub2,:diff,:region,:is985,:is211,:is_dbl,:is_self,:ab,:note)""", rows)

    for path in FILES_23:
        rows = norm_23(path)
        report[os.path.basename(path)] = len(rows)
        cur.executemany("""INSERT INTO lines(year,school,school_type,college,major,code,degree_type,
            total,pol,eng,sub1,sub2,diff,region,is985,is211,is_dbl,is_self,ab,note)
            VALUES(:year,:school,:school_type,:college,:major,:code,:degree_type,
            :total,:pol,:eng,:sub1,:sub2,:diff,:region,:is985,:is211,:is_dbl,:is_self,:ab,:note)""", rows)

    for path in FILES_13:
        rows = norm_13(path)
        report[os.path.basename(path)] = len(rows)
        cur.executemany("""INSERT INTO lines(year,school,school_type,college,major,code,degree_type,
            total,pol,eng,sub1,sub2,diff,region,is985,is211,is_dbl,is_self,ab,note)
            VALUES(:year,:school,:school_type,:college,:major,:code,:degree_type,
            :total,:pol,:eng,:sub1,:sub2,:diff,:region,:is985,:is211,:is_dbl,:is_self,:ab,:note)""", rows)

    cur.execute("CREATE TABLE national(year INT, ab TEXT, total INT)")
    cur.executemany("INSERT INTO national VALUES(?,?,?)",
                    [(y, ab, t) for (y, ab), t in sorted(nat.items())])

    # 招生人数（2025）
    seats = load_seats()
    cur.execute("CREATE TABLE seats(year INT, school TEXT, college TEXT, code TEXT, seats INT)")
    cur.executemany("INSERT INTO seats VALUES(2025,?,?,?,?)",
                    [(s, c, k, n) for (s, c, k), n in seats.items()])
    cur.execute("CREATE INDEX ix_seats ON seats(school, college, code)")

    db.commit()
    total_rows = cur.execute("SELECT COUNT(*) FROM lines").fetchone()[0]
    years = cur.execute("SELECT year, COUNT(*) FROM lines GROUP BY year ORDER BY year").fetchall()
    schools = cur.execute("SELECT COUNT(DISTINCT school) FROM lines").fetchone()[0]
    majors = cur.execute("SELECT COUNT(DISTINCT major) FROM lines").fetchone()[0]
    db.close()

    print("=== fenshu.sqlite 构建完成 ===")
    for k, v in report.items():
        print(f"  {k}: {v} 行")
    print(f"  合计入库: {total_rows} 行 | 学校 {schools} 所 | 专业 {majors} 个 | 招生人数 {len(seats)} 条")
    print(f"  分年: {years}")
    print(f"  国家线反推: {dict(nat)}")
    print(f"  文件: {OUT} ({os.path.getsize(OUT)//1048576} MB)")


if __name__ == "__main__":
    main()
