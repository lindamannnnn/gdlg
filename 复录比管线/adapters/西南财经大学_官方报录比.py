# -*- coding: utf-8 -*-
"""西南财经大学 2026 官方报考录取数据 → 官方报录比迁移(路线 d)
来源: 西南财经大学历年报考、录取数据查询页面(硕士)(2000-2026)
      https://yzcx.swufe.edu.cn/chaxun/yzbwww/tjss/ss_search.asp
      POST work=adsearchposted&user=sx&c_year=ON&year=2026 -> ss_searchout.asp 分页4页112条,
      原始件 ss_2026_all.html + ss_2026_p2/p3/p4.html。
口径: 报录比=报考人数÷统考录取人数; 表头: 招生年度/招生学院/招生专业/专业类别/学习形式/
      报考人数/录取人数/其中:统考/其中:推免; apply_cnt=报考人数, admit_total=录取人数,
      admit_tuimian=其中推免, admit_tongkao=其中统考; 报考为学校公布原始口径(未注明实考)。
      统考录取为0的行不产出(全为推免的专业)。
data_kind='官方'; ky_year=2026
"""
import sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCHOOL = '西南财经大学'
CODE = '10651'
KY_YEAR = 2026
URL = 'https://yzcx.swufe.edu.cn/chaxun/yzbwww/tjss/ss_search.asp'
LABEL = '西南财经大学历年报考、录取数据查询(硕士,2026年度)'
MIG_NO = 57

def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    raw = json.load(open(os.path.join(here, '原始件', '西南财经大学', 'ss_2026_rows.json'),
                         encoding='utf-8'))
    rows, problems = [], []
    for r in raw:
        college = re.sub(r'^\(\d+\)', '', r[1])
        m = re.match(r'^\((\w+)\)(.*)$', r[2])
        code, name = m.group(1), m.group(2).lstrip('★')
        dtype, form = r[3], r[4]
        baokao, luqu = int(r[5]), int(r[6])
        tongkao = int(r[7]) if r[7] else 0
        tuimian = int(r[8]) if r[8] else 0
        if tongkao == 0:
            problems.append(f'统考录取0(全推免)不产出: {college} {code}{name}({form}) 报考{baokao}/录取{luqu}')
            continue
        if luqu != tongkao + tuimian:
            problems.append(f'录取≠统考+推免(以原表为准): {college}{code}{name} {luqu} vs {tongkao}+{tuimian}')
        ratio = baokao / tongkao
        scope = ('报录比=报考人数÷统考录取人数;官方查询系统《西南财经大学历年报考、录取数据查询(硕士)》2026年度112条全量;'
                 'apply_cnt=报考人数(学校公布口径,未注明实考),admit_total=录取人数,admit_tuimian=其中推免,admit_tongkao=其中统考;'
                 f'专业类别:{dtype}')
        rows.append((SCHOOL, KY_YEAR, college, code, name, form,
                     str(baokao), str(luqu), str(tuimian) if r[8] else '', str(tongkao), f'{ratio:.2f}',
                     'yzcx.swufe.edu.cn', LABEL, URL, LABEL,
                     '复录比管线/原始件/西南财经大学/ss_2026_all.html', scope,
                     '官方', time.strftime('%Y-%m-%d')))
    print('rows:', len(rows), '报考合计:', sum(int(r[6]) for r in rows),
          '统考合计:', sum(int(r[9]) for r in rows))
    for p in problems:
        print('PROBLEM:', p)

    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方报考录取数据入库。
来源: {LABEL} — {URL}(POST c_year=ON&year=2026, 分页4页112条)
口径: 报录比=报考人数÷统考录取人数；apply_cnt=报考人数(学校公布口径), admit_total=录取人数,
      admit_tuimian=其中推免, admit_tongkao=其中统考;统考录取为0(全推免)的行未产出。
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
    mig_dir = os.path.join(os.path.dirname(here), 'migrations')
    path = os.path.join(mig_dir, f'{MIG_NO:04d}_{SCHOOL}2026官方报录比.py')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(body)
    from pipeline import out_json, log_source
    out_json(SCHOOL, {'problems': problems, 'mig': MIG_NO, 'rows': len(rows),
                      '报考合计': sum(int(r[6]) for r in rows),
                      '统考录取合计': sum(int(r[9]) for r in rows)})
    print('migration:', path)
    log_source(SCHOOL, ['[run] 路线d 官方查询系统2026年度112条 -> %d rows, mig %04d' % (len(rows), MIG_NO),
                        URL + ' | 西南财经大学历年报考、录取数据查询页面(硕士)'])


if __name__ == '__main__':
    main()
