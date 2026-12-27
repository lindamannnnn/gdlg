# -*- coding: utf-8 -*-
"""南京林业大学 2026 官方「硕士研究生录取情况」统计表 → 官方报录比迁移
来源: https://yz.njfu.edu.cn/lnlqx/20260717/i361995.html (历年录取线栏目, 2026-07-17发布)
表头: 院系名称/专业代码/专业名称/学位类型/报考数/推免录取数/统考录取数/录取总数 (144行, 覆盖全部学院)
口径: 报录比=报考数÷统考录取数; data_kind='官方'; ky_year=2026(2025-12初试届)
学位类型: ''=学术学位, Z=全日制专业学位, FZ=非全日制专业学位
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import html_tables, out_json, log_source

SCHOOL = '南京林业大学'
KY_YEAR = 2026
MIG_NO = 330
URL = 'https://yz.njfu.edu.cn/lnlqx/20260717/i361995.html'
LABEL = '南京林业大学2026年硕士研究生录取情况(官方报考/推免/统考录取统计)'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)

DIR_MAP = {'': '学术学位', 'Z': '全日制专业学位', 'FZ': '非全日制专业学位'}


def main():
    t = open(os.path.join(RAW, 'official_luqu_20260717.html'), encoding='utf-8',
             errors='ignore').read()
    tb = None
    for cand in html_tables(t):
        if cand and '院系名称' in ''.join(cand[0]) and '统考录取数' in ''.join(cand[0]):
            tb = cand
            break
    assert tb is not None, 'official table not found'
    rows, problems = [], []
    college = ''
    for r in tb[1:]:
        r = [re.sub(r'\s+', '', c) for c in r]
        if len(r) not in (7, 8) or not any(r):
            continue
        if len(r) == 8:  # 含院系名称列(每个学院块首行)
            if r[0] and not re.match(r'^\d{4}', r[0]):
                college = r[0]
                r = r[1:]
            else:
                r = r[1:] if re.match(r'^\d{4}', r[0]) else r
        if len(r) != 7:
            problems.append(('列数异常', r))
            continue
        code, major, dtype = r[0], r[1], r[2]
        bao, tm, tk, zong = r[3], r[4], r[5], r[6]
        if not code or not re.match(r'^\d{4}', code):
            problems.append(('跳过非专业行', r))
            continue
        if not tk:
            continue  # 统考录取为空的行(全推免或无数据)不产出
        tk_i = int(tk)
        if tk_i <= 0:
            continue
        tm_i = int(tm) if tm else 0
        zong_i = int(zong) if zong else tk_i + tm_i
        if tk_i + tm_i != zong_i:
            problems.append(f'勾稽不符 {college} {code} {major} 统考{tk_i}+推免{tm_i}!=总{zong_i}')
        bao_i = int(bao) if bao else None
        ratio = f'{bao_i / tk_i:.2f}' if bao_i else ''
        direction = DIR_MAP.get(dtype, dtype)
        rows.append((SCHOOL, KY_YEAR, college, code, major, direction,
                     str(bao_i) if bao_i is not None else '', str(zong_i),
                     str(tm_i), str(tk_i), ratio,
                     'yz.njfu.edu.cn', LABEL,
                     URL, '2026年硕士研究生录取情况',
                     '南京林业大学/原始件/official_luqu_20260717.html',
                     '报录比=报考数÷统考录取数；官方2026年硕士研究生录取情况统计表'
                     '(院系名称/专业代码/专业名称/学位类型/报考数/推免录取数/统考录取数/录取总数),'
                     '2026-07-17发布；报考数含统考报名,统考录取含一志愿+调剂(不拆分);'
                     'admit_total=录取总数,admit_tuimian=推免录取数,admit_tongkao=统考录取数',
                     '官方', time.strftime('%Y-%m-%d')))
    print('rows', len(rows))
    n_bao = sum(int(r[6]) for r in rows if r[6])
    n_tk = sum(int(r[9]) for r in rows)
    n_tm = sum(int(r[8]) for r in rows)
    n_z = sum(int(r[7]) for r in rows)
    print(f'合计: 报考{n_bao} 统考录取{n_tk} 推免{n_tm} 总录取{n_z}')
    if n_tk + n_tm != n_z:
        problems.append(f'全校勾稽差: 统考{n_tk}+推免{n_tm}={n_tk+n_tm} vs 总录取{n_z}(差{n_z-n_tk-n_tm},疑专项计划计入总数)')
    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方报名录取统计入库。
来源: {LABEL} — {URL}
口径: 报录比=报考数÷统考录取数；apply_cnt=报考数, admit_total=录取总数,
      admit_tuimian=推免录取数, admit_tongkao=统考录取数；
      学位类型''=学术学位/Z=全日制专业学位/FZ=非全日制专业学位。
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
    path = os.path.normpath(os.path.join(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__))), '..', 'migrations',
        f'{MIG_NO:04d}_{SCHOOL}{KY_YEAR}官方报录比.py'))
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(body)
    print('migration:', path, len(rows), 'rows')
    log_source(SCHOOL, [
        f'{URL} | 2026年硕士研究生录取情况(官方统计) | 144行,报考/推免/统考录取/录取总数 | data_kind=官方',
        'https://yz.njfu.edu.cn/tzgg/20260316/i353798.html | 校级复试名单PDF(院系码+专业码) | 备用复试端,官方表已覆盖故未用',
        'https://yz.njfu.edu.cn/sszs/20260420/i356572.html | 校级统考拟录取公示 | 已到期撤附件,弃用',
        'https://yz.njfu.edu.cn/sszs/20260407/i355691.html | 校级一志愿拟录取公示 | 已到期撤附件,弃用'])
    out_json(SCHOOL, dict(rows=len(rows), totals=dict(bao=n_bao, tk=n_tk, tm=n_tm, z=n_z),
                          problems=problems), name='聚合.json')
    print('PROBLEMS:', problems)


if __name__ == '__main__':
    main()
