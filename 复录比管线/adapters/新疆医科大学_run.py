# -*- coding: utf-8 -*-
"""新疆医科大学 2026 复录比推算（迁移 0223）。
来源: 一志愿考生拟录取名单(不含推免生和本硕生) PDF — 校级双端单表
      拟录取情况列: 拟录取/计划受限不予拟录取/复试不合格/考生自愿放弃
口径: 复试人数=参加复试的一志愿考生(放弃者不计); 统考录取=拟录取(全部10760一志愿,无调剂);
      调剂批次(另文公示)未计入本表, 见 ratio_scope。
跨页: 61页每页均带表头(已逐页验证), 无续页无表头问题。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, aggregate, verify, emit_migration,
                      out_json, log_source)

SCHOOL, CODE, MIG = '新疆医科大学', '10760', 223
PDF = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL, '一志愿拟录取名单.pdf')
URL = 'https://yjsxy.xjmu.edu.cn/__local/4/45/E7/E3F2397F0A9F8F9D5691CB478AD_16B49F3F_8899A.pdf'

def norm(s):
    return re.sub(r'\s+', '', s or '')

def main():
    tabs = parse_pdf_tables(PDF)
    rows, skip = [], 0
    for pno, t in tabs:
        hdr = [norm(c) for c in t[0]]
        if '考生编号' not in ''.join(hdr):
            skip += 1
            continue
        for r in t[1:]:
            if len(r) < 16 or not re.fullmatch(r'1\d{14}', norm(r[1])):
                continue
            college = re.sub(r'^\d+', '', norm(r[4]))
            code, major = norm(r[6]), norm(r[7])
            direction = '非全日制' if '非全' in norm(r[9]) else '全日制'
            status = norm(r[15])
            cand = norm(r[1])
            if status == '考生自愿放弃':
                continue  # 放弃者不计复试
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand,
                         'kind': '复试', 'note': ''})
            if status == '拟录取':
                rows.append({'college': college, 'code': code, 'major': major,
                             'direction': direction, 'cand': cand,
                             'kind': '拟录取', 'note': ''})
    print('std rows:', len(rows), 'pages w/o header skipped:', skip)
    agg = aggregate(rows, CODE)
    problems, report = verify(agg, SCHOOL)
    # 质量红线: 逐组检查 录取>复试
    bad = {k: a for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']}
    for k in bad:
        problems.append(f'{k} 统考录取>复试, 已剔除该组')
        del agg[k]
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjsxy.xjmu.edu.cn',
        'label': '新疆医科大学2026年硕士研究生一志愿考生拟录取名单(不含推免生和本硕生)',
        'article_url': 'https://yjsxy.xjmu.edu.cn/info/1079/2733.htm',
        'title': '新疆医科大学2026年硕士研究生一志愿考生拟录取名单(不含推免生和本硕生)',
        'file': '复录比管线/原始件/新疆医科大学/一志愿拟录取名单.pdf',
    }, MIG, scope_extra='校级一志愿双端单表(拟录取情况列:拟录取/计划受限不予拟录取/复试不合格/考生自愿放弃);'
                        '自愿放弃28人不计复试;全部为一志愿考生(考生编号前5位10760),无调剂混入;'
                        '调剂批次拟录取名单(另文)未计入,复录比为一志愿口径;推免生和本硕生不含在名单内')
    out_json(SCHOOL, {'rows_std': len(rows), 'problems': problems,
                      'report': report, 'mig': MIG, 'rows_out': n,
                      'groups': len(agg)})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)

if __name__ == '__main__':
    main()
