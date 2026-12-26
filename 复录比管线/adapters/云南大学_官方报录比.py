# -*- coding: utf-8 -*-
"""云南大学 2026 硕士研究生招生报名及录取情况统计表 → 官方报录比迁移
来源: https://www.grs.ynu.edu.cn/info/1008/5345.htm (附件PDF有验证码,
      内容镜像 static.kaoyan.cn/file/2026/08/31/b94876b7...pdf, 已存原始件)
表头: 学院代码|学院名称|专业代码|专业名称|报考人数|录取人数|其中录取推免人数|最低录取分|培养方式|是否开通调剂|国家线
口径: 报录比=报考人数÷统考录取(录取−推免); data_kind='官方'; ky_year=2026。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import parse_pdf_tables, log_source, out_json

SCHOOL = '云南大学'
CODE = '10673'
KY_YEAR = 2026
MIG_NO = 92
URL = 'https://www.grs.ynu.edu.cn/info/1008/5345.htm'
MIRROR = 'https://static.kaoyan.cn/file/2026/08/31/b94876b7caba6f7f6eb542df2e1f78fa.pdf'
LABEL = '云南大学2026硕士研究生招生报名及录取情况统计表'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)


def main():
    tabs = parse_pdf_tables(os.path.join(RAW, '报名录取统计2026.pdf'))
    rows, bad = [], []
    seen = set()
    for _, tb in tabs:
        for r in tb:
            r = [re.sub(r'\s+', '', c or '') for c in r]
            if len(r) < 10 or not re.fullmatch(r'\d{3}', r[0] or ''):
                continue
            college, code, major = r[1], r[2], r[3]
            try:
                bao, lu, tm = int(r[4]), int(r[5]), int(r[6])
            except ValueError:
                bad.append(r)
                continue
            direction = r[8] if r[8] in ('全日制', '非全日制') else ''
            tk = lu - tm
            ratio = f'{bao / tk:.2f}' if tk > 0 else ''
            key = (college, code, major, direction)
            if key in seen:
                bad.append(('重复',) + tuple(r))
                continue
            seen.add(key)
            rows.append((SCHOOL, KY_YEAR, college, code, major, direction,
                         str(bao), str(lu), str(tm), str(tk), ratio,
                         'grs.ynu.edu.cn', LABEL, URL, LABEL,
                         '复录比管线/原始件/云南大学/报名录取统计2026.pdf',
                         '报录比=报考人数÷统考录取(录取−推免);官方2026硕士研究生招生报名及'
                         '录取情况统计表(不含录取为0的专业),2026-08-28发布;'
                         'admit_total=录取人数,admit_tuimian=其中录取推免人数,'
                         'admit_tongkao=统考录取;是否开通调剂=' + (r[9] or ''),
                         '官方', time.strftime('%Y-%m-%d')))
    print('rows', len(rows), 'bad', len(bad))
    for b in bad[:10]:
        print('BAD:', b)
    assert rows
    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方报名录取情况统计表入库。
来源: {LABEL} — {URL}
     (附件PDF官网有验证码,内容镜像 {MIRROR})
口径: 报录比=报考人数÷统考录取(录取−推免);apply_cnt=报考人数,admit_total=录取人数,
      admit_tuimian=其中录取推免人数,admit_tongkao=统考录取;direction=培养方式。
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
    log_source(SCHOOL, [f'{URL} | {LABEL} | 附件有验证码',
                        f'{MIRROR} | 内容镜像(kaoyan.cn) | 已存 报名录取统计2026.pdf'])
    out_json(SCHOOL, dict(rows=len(rows), bad=bad, mig=MIG_NO,
                          source=[URL, MIRROR]), name='官方报录比.json')


if __name__ == '__main__':
    main()
