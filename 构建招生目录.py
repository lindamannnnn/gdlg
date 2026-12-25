# -*- coding: utf-8 -*-
"""
招生目录 xlsx(研招网官方快照) -> 数据/zsml.sqlite
源文件: 全国择校择专业数据库/全国择校择专业数据库/
  04-硕士研究生招生目录(2024).xlsx  (~17.4万行, 27列)
  22年.xlsx / 23年.xlsx            (同构则一并入库, year 区分)
表:
  majors(zydm, zymc, mldm, mlmc, yjxkdm, yjxkmc, xwlx, year)
  schools(dwdm, dwmc, prov, yjsy, zhx, bs, syl, year)
  rels(zydm, dwdm, xwlx, year)              专业-单位关系(含评估/双一流标记)
  plans(dwdm, zydm, yxsdm, yjfxdm, xxfs, km*, year 等全字段)
用法: python 构建招生目录.py
"""
import os, re, sys, json, zipfile, sqlite3, time

BASE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(BASE, "全国择校择专业数据库", "全国择校择专业数据库")
DB = os.path.join(BASE, "数据", "zsml.sqlite")

FILES = [
    ("04-硕士研究生招生目录(2024).xlsx", 2024),
    ("23年.xlsx", 2023),
    ("22年.xlsx", 2022),
]

RE_CODE_NAME = re.compile(r"^\(([^)]+)\)(.*)$")

def split_code_name(s):
    m = RE_CODE_NAME.match((s or "").strip())
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return "", (s or "").strip()

def load_xlsx(path):
    """无第三方依赖的 xlsx 解析: 返回行迭代器(每行 27 列 list)"""
    z = zipfile.ZipFile(path)
    ss_xml = z.read("xl/sharedStrings.xml").decode("utf-8", "ignore")
    strings = re.findall(r"<t[^>]*>([^<]*)</t>|<t/>", ss_xml)
    sheet = z.read("xl/worksheets/sheet1.xml").decode("utf-8", "ignore")
    for m in re.finditer(r'<row[^>]*>(.*?)</row>', sheet, re.S):
        cells = re.findall(r'<c r="([A-Z]+)\d+"(?:[^>]*?t="([^"]*)")?[^>]*?>(?:<v>([^<]*)</v>)?|<c r="([A-Z]+)\d+"(?:[^>]*?t="([^"]*)")?[^>]*?/>', m.group(1))
        row = {}
        for col, t, v, col2, t2 in cells:
            c = col or col2
            tt = t or t2
            if tt == "s" and v:
                row[c] = strings[int(v)]
            elif v:
                row[c] = v
            else:
                row[c] = ""
        if row:
            yield row

COLS = ["A","B","C","D","E","F","G","H","I","J","K","L","M","N","O","P","Q","R","S","T","U","V","W","X","Y","Z","AA"]

def norm_row(r):
    return [r.get(c, "") for c in COLS]

def main():
    if os.path.exists(DB):
        os.remove(DB)
    db = sqlite3.connect(DB)
    db.execute("PRAGMA journal_mode=WAL")
    db.executescript("""
    CREATE TABLE majors(
      zydm TEXT, zymc TEXT, mldm TEXT, mlmc TEXT, yjxkdm TEXT, yjxkmc TEXT,
      xwlx TEXT, year INTEGER, PRIMARY KEY(zydm, year));
    CREATE TABLE schools(
      dwdm TEXT, dwmc TEXT, prov TEXT, yjsy TEXT, zhx TEXT, bs TEXT, syl TEXT,
      year INTEGER, PRIMARY KEY(dwdm, year));
    CREATE TABLE rels(
      zydm TEXT, dwdm TEXT, xwlx TEXT, pjxg TEXT, year INTEGER,
      PRIMARY KEY(zydm, dwdm, year));
    CREATE TABLE plans(
      dwdm TEXT, dwmc TEXT, prov TEXT,
      zydm TEXT, zymc TEXT, mldm TEXT, mlmc TEXT, yjxkdm TEXT, yjxkmc TEXT, xwlx TEXT,
      yxsdm TEXT, yxsmc TEXT, yjfxdm TEXT, yjfxmc TEXT, zdjs TEXT,
      ksfs TEXT, seats TEXT, xxfs TEXT, tyst TEXT, bz TEXT, url TEXT,
      km1 TEXT, km2 TEXT, km3 TEXT, km4 TEXT,
      pjxg TEXT, year INTEGER);
    CREATE INDEX idx_plans_dwdm ON plans(dwdm, year);
    CREATE INDEX idx_plans_zydm ON plans(zydm, year);
    CREATE INDEX idx_plans_prov ON plans(prov, year);
    CREATE INDEX idx_rels_dwdm ON rels(dwdm, year);
    """)
    db.commit()

    for fname, year in FILES:
        path = os.path.join(SRC, fname)
        if not os.path.exists(path):
            print(f"[跳过] {fname} 不存在", flush=True)
            continue
        t0 = time.time()
        n = 0
        majors_seen, schools_seen, rels_seen = set(), set(), set()
        rows_iter = load_xlsx(path)
        header = norm_row(next(rows_iter))
        if header[0] != "门类代码":
            print(f"[警告] {fname} 表头不符: {header[:6]}", flush=True)
            continue
        batch = []
        for r in rows_iter:
            v = norm_row(r)
            (mldm, mlmc, yjxkdm, yjxkmc, xwlx_raw, zy, yjfx, dw, prov_raw,
             yjsy, zhx, bs, bszy, pjxg, sylxk, ksfs, yxs, xxfs, zdjs,
             seats, tyst, url, bz, km1, km2, km3, km4) = v
            zydm, zymc = split_code_name(zy)
            dwdm, dwmc = split_code_name(dw)
            _, prov = split_code_name(prov_raw)
            yxsdm, yxsmc = split_code_name(yxs)
            yjfxdm, yjfxmc = split_code_name(yjfx)
            if not zydm or not dwdm:
                continue
            xwlx = "zyxw" if xwlx_raw == "专硕" else "xs"
            mk = (zydm, year)
            if mk not in majors_seen:
                majors_seen.add(mk)
                batch.append(("m", (zydm, zymc, mldm, mlmc, yjxkdm, yjxkmc, xwlx, year)))
            sk = (dwdm, year)
            if sk not in schools_seen:
                schools_seen.add(sk)
                batch.append(("s", (dwdm, dwmc, prov,
                                    "1" if yjsy == "是" else "",
                                    "1" if zhx == "是" else "",
                                    "1" if bs == "是" else "",
                                    "1" if sylxk.strip() else "", year)))
            rk = (zydm, dwdm, year)
            if rk not in rels_seen:
                rels_seen.add(rk)
                batch.append(("r", (zydm, dwdm, xwlx, pjxg, year)))
            batch.append(("p", (dwdm, dwmc, prov, zydm, zymc, mldm, mlmc, yjxkdm, yjxkmc, xwlx,
                                yxsdm, yxsmc, yjfxdm, yjfxmc, zdjs, ksfs, seats, xxfs, tyst, bz, url,
                                km1, km2, km3, km4, pjxg, year)))
            n += 1
            if len(batch) >= 3000:
                flush(db, batch); batch = []
        if batch:
            flush(db, batch)
        print(f"[完成] {fname}: {n} 行, 专业 {len(majors_seen)}, 单位 {len(schools_seen)}, "
              f"关系 {len(rels_seen)}, 耗时 {time.time()-t0:.0f}s", flush=True)
    db.commit()
    db.close()
    print("全部完成 ->", DB, flush=True)

def flush(db, batch):
    for kind, val in batch:
        if kind == "m":
            db.execute("INSERT OR REPLACE INTO majors VALUES(?,?,?,?,?,?,?,?)", val)
        elif kind == "s":
            db.execute("INSERT OR REPLACE INTO schools VALUES(?,?,?,?,?,?,?,?)", val)
        elif kind == "r":
            db.execute("INSERT OR REPLACE INTO rels VALUES(?,?,?,?,?)", val)
        else:
            db.execute("INSERT INTO plans VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", val)
    db.commit()

if __name__ == "__main__":
    main()
