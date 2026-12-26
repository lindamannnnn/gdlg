# -*- coding: utf-8 -*-
"""同济大学 2026 官方报录 → 官方报录比迁移(路线 d)
来源: 同济大学研究生招生网-历史数据「2026年各学院分专业统考生报名录取情况」(2026-09-09)
      https://yz.tongji.edu.cn/info/1029/4230.htm (内嵌PDF 3页, 文字层, 6列167行)
口径: 报录比=统考报名人数÷统考录取人数; 官方表头: 学院代码/学院/专业代码/专业名称/统考报名/统考录取;
      仅统考口径(不含推免/专项), 全日制/非全日制未分列; apply_cnt=统考报名,
      admit_total=admit_tongkao=统考录取, admit_tuimian未单列;
      统考录取为0的行不产出(外国语学院050200外国语言文学 3/0)。
data_kind='官方'; ky_year=2026
"""
import sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCHOOL = '同济大学'
CODE = '10247'
KY_YEAR = 2026
URL = 'https://yz.tongji.edu.cn/info/1029/4230.htm'
LABEL = '同济大学2026年各学院分专业统考生报名录取情况'
MIG_NO = 59

def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    raw = json.load(open(os.path.join(here, '原始件', '同济大学', 'baolu_rows.json'),
                         encoding='utf-8'))
    rows, problems = [], []
    for ccode, college, code, name, baokao, luqu in raw:
        if luqu == 0:
            problems.append(f'统考录取0不产出: {college} {code}{name} 报名{baokao}')
            continue
        ratio = baokao / luqu
        scope = ('报录比=统考报名人数÷统考录取人数;官方《2026年各学院分专业统考生报名录取情况》'
                 '(yz.tongji.edu.cn 历史数据栏目2026-09-09发布,PDF3页167行);'
                 '仅统考口径,不含推免/专项计划,全日制/非全日制未分列;'
                 'apply_cnt=统考报名人数,admit_total=admit_tongkao=统考录取人数(推免未单列,'
                 '推免分专业人数见同栏目2026-06-02文章)')
        rows.append((SCHOOL, KY_YEAR, college, code, name, '',
                     str(baokao), str(luqu), '', str(luqu), f'{ratio:.2f}',
                     'yz.tongji.edu.cn', LABEL, URL, LABEL,
                     '复录比管线/原始件/同济大学/baolu_2026.pdf', scope,
                     '官方', time.strftime('%Y-%m-%d')))
    print('rows:', len(rows), '报名合计:', sum(int(r[6]) for r in rows),
          '录取合计:', sum(int(r[7]) for r in rows))
    for p in problems:
        print('PROBLEM:', p)

    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方统考生报名录取情况入库。
来源: {LABEL} — {URL}(内嵌PDF 3页167行)
口径: 报录比=统考报名人数÷统考录取人数；仅统考口径(不含推免/专项),全日制/非全日制未分列;
      apply_cnt=统考报名人数, admit_total=admit_tongkao=统考录取人数;
      统考录取为0的行(外国语学院050200外国语言文学)未产出。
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
                      '报名合计': sum(int(r[6]) for r in rows),
                      '录取合计': sum(int(r[7]) for r in rows)})
    print('migration:', path)
    log_source(SCHOOL, ['[run] 路线d 官方统考生报名录取情况PDF(167行) -> %d rows, mig %04d' % (len(rows), MIG_NO),
                        URL + ' | 2026年各学院分专业统考生报名录取情况(2026-09-09)'])


if __name__ == '__main__':
    main()
