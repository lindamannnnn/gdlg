# -*- coding: utf-8 -*-
"""中国地质大学(武汉) 2026 复试分数线及报录比(官方PDF) → 官方报录比迁移
来源页: https://yz.cug.edu.cn/page/detail/PVKZRL/700/63668
      (首页→信息公开→往年分数→2026年硕士研究生招生考试复试分数线及报录比, 2025-09-25发布)
PDF:  https://img.zhinengdayi.com/imgServer/PVKZRL/2026-10-13/1k4pfpnpu.pdf
表头: 代码|招生单位|专业代码|专业名称|政治|外语|业务课一|业务课二|总分|报录比(统考报考数/统考录取数)
口径: 报录比=统考报考÷统考录取; admit_total=admit_tongkao(官方未给总录取/推免分列),
      admit_tuimian=0(未知); data_kind='官方'; ky_year=2026(2025-12初试届)
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, parse_pdf_tables

SCHOOL = '中国地质大学(武汉)'
CODE = '10491'
KY_YEAR = 2026
MIG_NO = 93
ARTICLE_URL = 'https://yz.cug.edu.cn/page/detail/PVKZRL/700/63668'
PDF_URL = 'https://img.zhinengdayi.com/imgServer/PVKZRL/2026-10-13/1k4pfpnpu.pdf'
LABEL = '中国地质大学(武汉)2026年硕士研究生招生考试复试分数线及报录比'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', '中国地质大学武汉')
PDF = os.path.join(RAW, '2026复试分数线及报录比.pdf')

PAIR = re.compile(r'^\s*(\d+)\s*/\s*(\d+)\s*$')


def main():
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(PDF):
        open(PDF, 'wb').write(fetch(PDF_URL))
    tbs = parse_pdf_tables(PDF)  # list[(page_no, table)]
    rows, bad = [], []
    for _pno, tb in tbs:
        for r in tb:
            r = [re.sub(r'\s+', '', c) for c in r]
            if len(r) < 10 or not re.match(r'^\d{3}$', r[0]):
                continue  # 表头/说明行
            college, code, major = r[1], r[2], r[3]
            m = PAIR.match(r[9])
            if not m:
                bad.append(r)
                continue
            bao, tk = int(m.group(1)), int(m.group(2))
            direction = '专业学位' if len(code) == 6 and code[2] == '5' else '学术学位'
            ratio = f'{bao / tk:.2f}' if tk else ''
            rows.append((SCHOOL, KY_YEAR, college, code, major, direction,
                         str(bao), str(tk), '0', str(tk), ratio,
                         'yz.cug.edu.cn', LABEL,
                         ARTICLE_URL, LABEL,
                         '中国地质大学武汉/原始件/2026复试分数线及报录比.pdf',
                         '报录比=统考报考÷统考录取；官方《2026年硕士研究生招生考试复试分数线及报录比》PDF'
                         '(2025-09-25发布于研招网"往年分数"栏目),'
                         '官方仅给统考口径: admit_total=admit_tongkao=统考录取数, admit_tuimian=0(未分列);'
                         'direction按专业代码第3位=5判专硕',
                         '官方', time.strftime('%Y-%m-%d')))
    print('rows', len(rows), 'bad', len(bad))
    for b in bad[:10]:
        print('BAD:', b)
    assert len(rows) >= 50, '行数异常'
    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方复试分数线及报录比入库。
来源: {LABEL} — {ARTICLE_URL}
口径: 报录比=统考报考÷统考录取；apply_cnt=统考报考, admit_total=admit_tongkao=统考录取,
      admit_tuimian=0(官方未分列)；direction 按专业代码第3位=5判专硕。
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
    path = os.path.normpath(os.path.join(RAW, '..', '..', '..', 'migrations',
                                         f'{MIG_NO:04d}_{SCHOOL}{KY_YEAR}官方报录比.py'))
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(body)
    print('migration:', path)


if __name__ == '__main__':
    main()
