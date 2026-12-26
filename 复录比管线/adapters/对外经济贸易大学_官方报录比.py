# -*- coding: utf-8 -*-
"""对外经济贸易大学 2026 报名录取情况统计表 → 官方报录比迁移
来源: https://schpa.uibe.edu.cn/MPAjy/zspy/0db37e2525bc4442a42ad45c335ec483.htm
表头: 学院代码及名称/专业代码及名称/统考报考/统考录取/推免录取/总录取 (87行)
口径: 报录比=统考报考÷统考录取; data_kind='官方'; ky_year=2026(2025-12初试届)
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import html_tables, next_mig_no

SCHOOL = '对外经济贸易大学'
KY_YEAR = 2026
URL = 'https://schpa.uibe.edu.cn/MPAjy/zspy/0db37e2525bc4442a42ad45c335ec483.htm'
LABEL = '对外经济贸易大学2026年硕士研究生报名录取情况统计表'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)

PAIR = re.compile(r'^\((\w+)\)\s*(.+)$')


def main():
    t = open(os.path.join(RAW, 'baolu_tongji_2026.html'), encoding='utf-8',
             errors='ignore').read()
    tb = html_tables(t)[0]
    rows, bad = [], []
    for r in tb[1:]:
        r = [re.sub(r'\s+', '', c) for c in r]
        if len(r) < 6 or not r[0]:
            continue
        mc, mm = PAIR.match(r[0]), PAIR.match(r[1])
        if not (mc and mm):
            if r[0] == '总计' and r[1] == '总计':
                bad.append(('TOTAL',) + tuple(r))
            else:
                bad.append(r)
            continue
        college, code, major = mc.group(2), mm.group(1), mm.group(2)
        try:
            bao, tk, tm, zong = (int(r[2]), int(r[3]), int(r[4]), int(r[5]))
        except ValueError:
            bad.append(r)
            continue
        if tk + tm != zong:
            bad.append(('合计不符',) + tuple(r))
        direction = '专业学位' if len(code) == 6 and code[2] == '5' else '学术学位'
        ratio = f'{bao / tk:.2f}' if tk else ''
        rows.append((SCHOOL, KY_YEAR, college, code, major, direction,
                     str(bao), str(zong), str(tm), str(tk), ratio,
                     'schpa.uibe.edu.cn', LABEL,
                     URL, LABEL, '对外经济贸易大学/原始件/baolu_tongji_2026.html',
                     '报录比=统考报考÷统考录取；官方2026年硕士研究生报名录取情况统计表'
                     '(学院代码及名称/专业代码及名称/统考报考/统考录取/推免录取/总录取),'
                     '2026-12-16发布；admit_total=总录取,admit_tuimian=推免录取,'
                     'admit_tongkao=统考录取',
                     '官方', time.strftime('%Y-%m-%d')))
    print('rows', len(rows), 'bad', bad)
    totals = [b for b in bad if b[0] == 'TOTAL']
    others = [b for b in bad if b[0] != 'TOTAL']
    assert len(others) == 0
    if totals:
        _, _, _, tb, tk, tm, tz = totals[0]
        assert sum(int(r[6]) for r in rows) == int(tb), '报考合计不符'
        assert sum(int(r[9]) for r in rows) == int(tk), '统考录取合计不符'
        assert sum(int(r[8]) for r in rows) == int(tm), '推免合计不符'
        assert sum(int(r[7]) for r in rows) == int(tz), '总录取合计不符'
        print(f'总计勾稽通过: 报考{tb}/统考录取{tk}/推免{tm}/总{tz}')
    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {{mig_no:04d}}：{SCHOOL} {KY_YEAR} 官方报名录取情况统计表入库。
来源: {LABEL} — {URL}
口径: 报录比=统考报考÷统考录取；apply_cnt=统考报考, admit_total=总录取,
      admit_tuimian=推免录取, admit_tongkao=统考录取；direction 按专业代码第3位=5判专硕。
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [{chr(10).join(lines)}]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='{SCHOOL}' AND ky_year={KY_YEAR} AND data_kind='官方'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[{SCHOOL}]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='{SCHOOL}' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
'''
    no = next_mig_no()
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                        '..', 'migrations', f'{no:04d}_{SCHOOL}{KY_YEAR}官方报录比.py')
    path = os.path.normpath(path)
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(body.replace('{mig_no:04d}', f'{no:04d}'))
    print('migration:', path)


if __name__ == '__main__':
    main()
