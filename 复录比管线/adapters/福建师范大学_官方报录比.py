# -*- coding: utf-8 -*-
"""福建师范大学 2026 官方报录比(路线d, MIG_NO=79)
来源: https://yjsy.fjnu.edu.cn/d8/54/c17840a448596/page.htm
  《福建师范大学2026年硕士研究生招生录取情况统计表》(2026-07-10发布)
表头: 学院/专业/统考报名人数/录取人数/其中推免/其中一志愿/其中调剂/备注
备注(官方): 联培/少干/士兵专项不纳入报名及录取统计;一志愿录取为不含推免生的
  原报考专业录取;调剂录取含校内及院内调剂;"*"专业为非全日制。
口径: 报录比=统考报名人数÷一志愿录取(=统考录取,已剔除推免与调剂);
      admit_total=录取人数, admit_tuimian=其中推免, admit_tongkao=其中一志愿。
data_kind='官方'; ky_year=2026。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, html_tables, log_source, out_json

SCHOOL = '福建师范大学'
KY_YEAR = 2026
MIG_NO = 79
URL = 'https://yjsy.fjnu.edu.cn/d8/54/c17840a448596/page.htm'
LABEL = '福建师范大学2026年硕士研究生招生录取情况统计表'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)


def main():
    page = os.path.join(RAW, 'baolu_2026_page.html')
    if not os.path.exists(page):
        save_raw(SCHOOL, 'baolu_2026_page.html', fetch(URL))
    t = open(page, encoding='utf-8', errors='ignore').read()
    tables = html_tables(t)
    tb = max(tables, key=len)
    rows, problems = [], []
    college = ''
    tot_bao = tot_tm = tot_lq = tot_yzy = 0
    for r in tb:
        r = [re.sub(r'\s+', '', c or '') for c in r]
        joined = ''.join(r)
        if '统考报名人数' in joined or not joined:
            continue
        # 学院列rowspan进位: 形如 005教育学院
        if re.match(r'^\d{3}\D', r[0]):
            college = re.sub(r'^\d{3}', '', r[0])
            f = r[1:]
        elif r[0] == '' or r[0].startswith('备注'):
            f = r[1:] if r[0] == '' else r
            if r[0].startswith('备注'):
                continue
        else:
            f = r
        f = [x for x in f if x != ''] if len([x for x in f if x != '']) >= 7 else f
        if len(f) < 6:
            problems.append(f'短行跳过: {r}')
            continue
        major_raw = f[0]
        m = re.match(r'^(\d[0-9A-Z]{5})(.+)$', major_raw)
        if not m:
            problems.append(f'无专业代码行跳过: {r}')
            continue
        code, major = m.group(1), m.group(2)
        nonfull = '*' in major
        major = major.replace('*', '')
        major = re.sub(r'[（(]专业学位[）)]', '', major)
        direction = '非全日制' if nonfull else '全日制'
        try:
            bao, lq, tm, yzy = int(f[1] or 0), int(f[2] or 0), int(f[3] or 0), int(f[4] or 0)
        except (ValueError, IndexError):
            problems.append(f'数字解析失败: {r}')
            continue
        if yzy <= 0:
            problems.append(f'一志愿录取=0(全调剂/零录取),剔组: {college} {code} {major} {direction} 报名{bao} 录取{lq} 推免{tm} 调剂{f[5] if len(f) > 5 else "?"}')
            continue
        if yzy > bao:
            problems.append(f'一志愿录取>报名(异常),剔组: {college} {code} {major} 报名{bao} 一志愿{yzy}')
            continue
        ratio = f'{bao / yzy:.2f}'
        rows.append((SCHOOL, KY_YEAR, college, code, major, direction,
                     str(bao), str(lq), str(tm), str(yzy), ratio,
                     'yjsy.fjnu.edu.cn', LABEL, URL, LABEL,
                     '复录比管线/原始件/福建师范大学/baolu_2026_page.html',
                     '报录比=统考报名人数÷一志愿录取(不含推免生的原报考专业录取);'
                     '官方2026年硕士研究生招生录取情况统计表(2026-07-10);'
                     '联培/少干/士兵专项不纳入统计;admit_total=录取人数,'
                     'admit_tuimian=其中推免,admit_tongkao=其中一志愿',
                     '官方', time.strftime('%Y-%m-%d')))
        tot_bao += bao; tot_tm += tm; tot_lq += lq; tot_yzy += yzy
    print('rows', len(rows), f'报名{tot_bao}/录取{tot_lq}/推免{tot_tm}/一志愿{tot_yzy}')
    for p in problems:
        print('PROBLEM:', p)
    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方招生录取情况统计表入库。
来源: {LABEL} — {URL}
口径: 报录比=统考报名人数÷一志愿录取(不含推免生,调剂已剔除);
      apply_cnt=统考报名人数, admit_total=录取人数, admit_tuimian=其中推免,
      admit_tongkao=其中一志愿; direction: "*"专业为非全日制。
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
    with open(path, 'w', encoding='utf-8', newline='\n') as fp:
        fp.write(body)
    print('migration:', path, 'rows:', len(rows))
    log_source(SCHOOL, [f'{URL} | {LABEL} | {len(rows)}行 报名{tot_bao}/录取{tot_lq}/推免{tot_tm}/一志愿{tot_yzy}'])
    out_json(SCHOOL, {'rows': len(rows), 'problems': problems,
                      'totals': {'报名': tot_bao, '录取': tot_lq, '推免': tot_tm, '一志愿': tot_yzy},
                      'mig': MIG_NO})


if __name__ == '__main__':
    main()
