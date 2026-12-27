#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""河北医科大学(10089) 2026 复录比推算适配器。

数据源: gschool.hebmu.edu.cn 2026-04-04《2026年统招硕士一志愿复试拟录取结果》公示附件
  xlsx(202605更新版, 1703人) = 双端单表: 专业代码/复试专业/准考证号/姓名/复试成绩/备注(拟录取等)。
口径:
  - 全部为一志愿考生(准考证号前5位均为10089), 无调剂混入; 推免/5+3另榜公示不含在内。
  - 备注='放弃复试'(30人)不计入复试人数; '复试不合格'(1人,已参加复试)计入复试不录取。
  - 名单未区分学习方式, 按全日制处理; 院系所全校'不区分院系所', college留空。
"""
import os, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import parse_xlsx_rows, aggregate, verify, emit_migration, out_json, log_source

SCHOOL = '河北医科大学'
SCODE = '10089'
MIG_NO = 341
RAW = os.path.join(BASE, '原始件', SCHOOL)
problems = []

rows = []
data = parse_xlsx_rows(os.path.join(RAW, 'att_202605.xlsx'))[1:]
n_absent = n_bad = 0
for r in data:
    if len(r) < 15:
        continue
    code, major, cand, name, note = r[1], r[2], r[6], r[7], r[14]
    if not cand or len(cand) != 15:
        n_bad += 1
        continue
    if note == '放弃复试':
        n_absent += 1
        continue
    rows.append({'college': '', 'code': code, 'major': major, 'direction': '全日制',
                 'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
    if '拟录取' in note:
        rows.append({'college': '', 'code': code, 'major': major, 'direction': '全日制',
                     'cand': cand, 'name': name, 'kind': '拟录取', 'note': note})
print('复试行:', sum(1 for x in rows if x['kind'] == '复试'),
      '拟录取行:', sum(1 for x in rows if x['kind'] == '拟录取'),
      '放弃复试剔除:', n_absent, '编号异常:', n_bad)

agg = aggregate(rows, SCODE)

# 红线过滤
dropped = []
for key in list(agg.keys()):
    a = agg[key]
    tk = a['luqu'] - a['luqu_tiaoji']
    if a['fushi'] > 0 and tk > 0 and a['fushi'] < tk:
        dropped.append((key, a['fushi'], a['luqu'], tk))
        del agg[key]
for key, fs_, lq_, tk in dropped:
    problems.append(f'红线剔除 {key}: 复试{fs_}<统考录取{tk}')

probs2, rep = verify(agg, SCHOOL)
problems.extend(probs2)
for ln in rep:
    print(ln)

source_meta = {
    'site': 'gschool.hebmu.edu.cn',
    'label': '河北医科大学2026年统招硕士一志愿复试成绩及拟录取结果公示',
    'article_url': 'https://gschool.hebmu.edu.cn/a/2026/04/04/EFFF23B09EF04BE1B19F91303E092E41.html',
    'title': '2026年统招硕士一志愿复试拟录取结果(双端单表)',
    'file': '原始件/河北医科大学/att_202605.xlsx',
}
path, nrows = emit_migration(SCHOOL, SCODE, agg, source_meta, MIG_NO,
    scope_extra='一志愿双端单表(复试成绩+拟录取备注);放弃复试30人不计复试;全部为一志愿(编号10089开头)无调剂;'
                '名单未区分学习方式按全日制计;推免及5+3另榜不含')
print('migration:', path, nrows, 'rows')

out_json(SCHOOL, {
    'groups': {f'{k[0]}|{k[1]}|{k[2]}|{k[3]}': {'fushi': v['fushi'], 'luqu': v['luqu'],
               'luqu_tiaoji': v['luqu_tiaoji']} for k, v in sorted(agg.items())},
    'fushi_total': sum(v['fushi'] for v in agg.values()),
    'luqu_total': sum(v['luqu'] for v in agg.values()),
    'problems': problems,
})
log_source(SCHOOL, [
    'https://gschool.hebmu.edu.cn/a/2026/04/04/EFFF23B09EF04BE1B19F91303E092E41.html | 2026-04-04 | 一志愿复试成绩及拟录取结果公示',
    '附件: resources/43/202605/1778464353713087925.xlsx (1703人, 202605更新版, 与202604版PDF同内容)',
    '届次核对: 准考证号第6位均为6(2026届); 编号前5位均10089=一志愿,无调剂; 放弃复试30人不计复试',
    '调剂批(2026-04-21二三批次调剂公示)为调剂生,按口径不纳入统考录取端,未采集',
])
print('problems:', len(problems))
for p in problems:
    print(' -', p)
