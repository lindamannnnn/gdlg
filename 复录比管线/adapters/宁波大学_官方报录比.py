# -*- coding: utf-8 -*-
"""宁波大学 2026 官方报考录取情况表 → 官方报录比迁移
来源: https://graduate.nbu.edu.cn/2026ssbklq.pdf
  《2026年硕士研究生报考录取情况表》(含一志愿/调剂最高分最低分平均分分列)
表头: 学院码/学院/专业代码/专业名称/学习方式/国家线/报考人数/录取人数/
      最高分(一志愿|调剂)/最低分(一志愿|调剂)/平均分(一志愿|调剂)
口径: 报录比=报考人数÷录取人数; 录取人数为一志愿+调剂合计(官方未分列),
      推免人数未列出, admit_tuimian=0, admit_tongkao=录取人数(偏保守)。
data_kind='官方'; ky_year=2026。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import parse_pdf_tables, log_source, out_json

SCHOOL = '宁波大学'
KY_YEAR = 2026
MIG_NO = 144
URL = 'https://graduate.nbu.edu.cn/2026ssbklq.pdf'
LABEL = '宁波大学2026年硕士研究生报考录取情况表'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)


def main():
    tbs = parse_pdf_tables(os.path.join(RAW, '2026ssbklq.pdf'))
    rows, bad = [], []
    college = ''
    tot_bao = tot_lq = 0
    for pg, tb in tbs:
        for r in tb:
            r = [re.sub(r'\s+', '', c) for c in r]
            if not r or r[0] in ('学院码', ''):
                # 表头/续页表头/空行
                if r and r[0] == '' and len(r) > 7 and r[2] and re.match(r'^\d{4}', r[2]):
                    pass  # 数据行(学院继承)
                else:
                    continue
            if r[0] and not re.match(r'^\d{4}', r[2] if len(r) > 2 else ''):
                continue
            if r[0]:
                college = r[1]
            if len(r) < 8:
                bad.append(r)
                continue
            code, major, mode = r[2], r[3], r[4]
            if not re.match(r'^\d{4}[0-9A-Z]{2}$|^\d{6}$', code):
                bad.append(r)
                continue
            try:
                bao = int(r[6] or 0)
                lq = int(r[7] or 0)
            except ValueError:
                bad.append(r)
                continue
            if lq <= 0:
                bad.append(('录取为0',) + tuple(r))
                continue
            ratio = f'{bao / lq:.2f}'
            direction = mode if '非全' in mode else '全日制'
            rows.append((SCHOOL, KY_YEAR, college, code, major, direction,
                         str(bao), str(lq), '0', str(lq), ratio,
                         'graduate.nbu.edu.cn', LABEL, URL, LABEL,
                         '复录比管线/原始件/宁波大学/2026ssbklq.pdf',
                         '报录比=报考人数÷录取人数;官方2026年硕士研究生报考录取情况表;'
                         '录取人数为一志愿+调剂合计(官方未分列);推免未列出,'
                         'admit_tuimian=0,admit_tongkao=录取人数(偏保守)',
                         '官方', time.strftime('%Y-%m-%d')))
            tot_bao += bao
            tot_lq += lq
    print('rows', len(rows), '报名合计', tot_bao, '录取合计', tot_lq)
    for b in bad:
        print('BAD:', b[:9])
    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方报考录取情况表入库。
来源: {LABEL} — {URL}
口径: 报录比=报考人数÷录取人数;录取人数为一志愿+调剂合计(官方未分列);
      推免未列出, admit_tuimian=0, admit_tongkao=录取人数; direction=学习方式。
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
    path = os.path.normpath(os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        '..', 'migrations', f'{MIG_NO:04d}_{SCHOOL}{KY_YEAR}官方报录比.py'))
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(body)
    print('migration:', path, 'rows:', len(rows))
    log_source(SCHOOL, [f'{URL} | {LABEL} | {len(rows)}行 报名{tot_bao}/录取{tot_lq}'])
    out_json(SCHOOL, {'rows': len(rows), 'totals': {'报名': tot_bao, '录取': tot_lq},
                      'bad': [list(b)[:9] for b in bad], 'mig': MIG_NO})


if __name__ == '__main__':
    main()
