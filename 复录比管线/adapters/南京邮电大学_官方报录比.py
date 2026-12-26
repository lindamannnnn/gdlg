# -*- coding: utf-8 -*-
"""南京邮电大学 2026 官方报考录取情况表 → 官方报录比迁移
来源: https://yzb.njupt.edu.cn/2026/0529/c7813a302875/page.htm
  《2026年各学院硕士研究生分专业复试分数线及报考录取情况表》(2026-06-11发布,81行)
表头: 学院代码/学院名称/专业代码/专业名称/学位类型/学习形式/报名人数/达国家线人数/
      学校复试分数线/推免生人数/士兵计划人数/立功免初试人数/录取人数
口径: 报录比=报名人数÷统考录取(录取人数−推免生人数);
      录取人数含调剂录取(如非全日制录取>达线),未剔除,偏保守;
      admit_total=录取人数, admit_tuimian=推免生人数, admit_tongkao=录取−推免。
data_kind='官方'; ky_year=2026。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import html_tables

SCHOOL = '南京邮电大学'
KY_YEAR = 2026
MIG_NO = 72
URL = 'https://yzb.njupt.edu.cn/2026/0529/c7813a302875/page.htm'
LABEL = '南京邮电大学2026年各学院硕士研究生分专业复试分数线及报考录取情况表'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)


def main():
    t = open(os.path.join(RAW, 'baolu_2026_page.html'), encoding='utf-8',
             errors='ignore').read()
    tb = html_tables(t)[0]
    rows, bad = [], []
    college = ''
    tot_bao = tot_tm = tot_lq = 0
    for r in tb[1:]:
        r = [re.sub(r'\s+', '', c) for c in r]
        if not r[0] or r[0].startswith('说明'):
            continue
        if r[0] == '合计数':
            bad.append(('TOTAL',) + tuple(r))
            continue
        if re.fullmatch(r'\d{3}', r[0]):  # 新学院行
            college = r[1]
            f = r[2:]
        else:
            f = r
        if len(f) < 11:
            bad.append(r)
            continue
        code, major, xw, mode = f[0], f[1], f[2], f[3]
        try:
            bao = int(f[4] or 0)
            tm = int(f[7] or 0)
            lq = int(f[10] or 0)
        except ValueError:
            bad.append(r)
            continue
        tk = lq - tm
        if tk <= 0:
            bad.append(('录取<=推免',) + tuple(r))
            continue
        ratio = f'{bao / tk:.2f}' if tk else ''
        direction = mode if '非全' in mode else '全日制'
        rows.append((SCHOOL, KY_YEAR, college, code, major, direction,
                     str(bao), str(lq), str(tm), str(tk), ratio,
                     'yzb.njupt.edu.cn', LABEL, URL, LABEL,
                     '复录比管线/原始件/南京邮电大学/baolu_2026_page.html',
                     '报录比=报名人数÷统考录取(录取人数−推免生人数);官方2026年各学院硕士研究生'
                     '分专业复试分数线及报考录取情况表(2026-06-11);录取人数含调剂录取未剔除,'
                     '士兵计划/立功免初试含在录取人数内;admit_total=录取人数,'
                     'admit_tuimian=推免生人数,admit_tongkao=录取−推免',
                     '官方', time.strftime('%Y-%m-%d')))
        tot_bao += bao
        tot_tm += tm
        tot_lq += lq
    print('rows', len(rows))
    totals = [b for b in bad if b[0] == 'TOTAL']
    others = [b for b in bad if b[0] not in ('TOTAL',)]
    for b in others:
        print('BAD:', b[:8])
    if totals:
        tr = totals[0]
        assert tot_bao == int(tr[7]), f'报名合计不符 {tot_bao}'
        assert tot_tm == int(tr[10]), f'推免合计不符 {tot_tm}'
        assert tot_lq == int(tr[13]), f'录取合计不符 {tot_lq}'
        print(f'总计勾稽通过: 报名{tot_bao}/推免{tot_tm}/录取{tot_lq}')
    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方报考录取情况表入库。
来源: {LABEL} — {URL}
口径: 报录比=报名人数÷统考录取(录取人数−推免生人数);录取人数含调剂未剔除;
      apply_cnt=报名人数, admit_total=录取人数, admit_tuimian=推免生人数,
      admit_tongkao=录取−推免; direction=学习形式。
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
    from pipeline import log_source, out_json
    log_source(SCHOOL, [f'{URL} | {LABEL} | {len(rows)}行 报名{tot_bao}/推免{tot_tm}/录取{tot_lq}'])
    out_json(SCHOOL, {'rows': len(rows), 'totals': {'报名': tot_bao, '推免': tot_tm, '录取': tot_lq},
                      'bad': [list(b)[:9] for b in others], 'mig': MIG_NO})


if __name__ == '__main__':
    main()
