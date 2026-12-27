#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""浙江中医药大学(10344) 2026 复录比推算适配器。

数据源:
  A. 复试端: yjsgl.zcmu.edu.cn/show/6011 附件2《2026年硕士生一志愿复试名单.xlsx》(1760人,
     含报考学院/专业代码/专业类型) + 附件3士兵计划3人(去重后补入)。
  B. 录取端: yjsgl.zcmu.edu.cn/show/6032 附件《2026年硕士生拟录取公示名单.xlsx》(1753人,
     全校一志愿+调剂; 无推免混入, 推免另榜公示)。
两端"学院"粒度一致(医学院打通招生, 两端均为'医学院')。名单均未区分学习方式, 按全日制处理。
调剂识别: 考生编号前5位 != 10344。
"""
import os, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import parse_xlsx_rows, aggregate, verify, emit_migration, out_json, log_source

SCHOOL = '浙江中医药大学'
SCODE = '10344'
MIG_NO = 340
RAW = os.path.join(BASE, '原始件', SCHOOL)
problems = []

rows = []

# ---------- A. 复试端 ----------
fs = parse_xlsx_rows(os.path.join(RAW, '6011_att2.xlsx'))
n_fs = 0
fs_cands = set()
for r in fs[1:]:
    name, cand, college, code, major = r[0], r[1], r[2], r[3], r[4]
    if not cand or len(cand) != 15:
        continue
    fs_cands.add(cand)
    rows.append({'college': college, 'code': code, 'major': major, 'direction': '全日制',
                 'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
    n_fs += 1
print('一志愿复试名单:', n_fs)

# 附件3 士兵计划(中西医结合临床医学院) — 若不在 att2 则补入
sb = parse_xlsx_rows(os.path.join(RAW, '6011_att3.xlsx'))
n_sb = 0
for r in sb[1:]:
    name, cand, college, code, major = r[0], r[1], r[2], r[3], r[4]
    if cand and cand not in fs_cands:
        rows.append({'college': college, 'code': code, 'major': major, 'direction': '全日制',
                     'cand': cand, 'name': name, 'kind': '复试', 'note': '士兵计划'})
        n_sb += 1
print('士兵计划补入:', n_sb)

# ---------- B. 录取端 ----------
lq = parse_xlsx_rows(os.path.join(RAW, '2026拟录取名单.xlsx'))
n_lq = 0
for r in lq[1:]:
    name, cand, college, code, major = r[0], r[1], r[2], r[3], r[4]
    note = r[9] if len(r) > 9 else ''
    if not cand or len(cand) != 15:
        problems.append(f'拟录取行编号缺失: {name} {college} {major}')
        continue
    rows.append({'college': college, 'code': code, 'major': major, 'direction': '全日制',
                 'cand': cand, 'name': name, 'kind': '拟录取', 'note': note})
    n_lq += 1
print('拟录取:', n_lq)

# ---------- 聚合 ----------
agg = aggregate(rows, SCODE)

# 红线: ratio < 1.0 剔除(复试端不全)
dropped = []
for key in list(agg.keys()):
    a = agg[key]
    tk = a['luqu'] - a['luqu_tiaoji']
    if a['fushi'] > 0 and tk > 0 and a['fushi'] < tk:
        dropped.append((key, a['fushi'], a['luqu'], tk))
        del agg[key]
for key, fs_, lq_, tk in dropped:
    problems.append(f'红线剔除 {key}: 复试{fs_}<统考录取{tk}(拟录取{lq_})')

# 复试端有但录取端为0的组正常保留(ratio正常); 录取端有但复试端0的组(纯调剂专业)不计
only_lq = [k for k, a in agg.items() if a['fushi'] == 0]
for k in only_lq:
    a = agg[k]
    if a['luqu'] - a['luqu_tiaoji'] > 0:
        problems.append(f'{k}: 拟录取{a["luqu"]}(含调剂{a["luqu_tiaoji"]})但一志愿复试0人, 该组不产出')

probs2, rep = verify(agg, SCHOOL)
problems.extend(probs2)
for ln in rep:
    print(ln)

source_meta = {
    'site': 'yjsgl.zcmu.edu.cn',
    'label': '浙江中医药大学2026年硕士生一志愿复试名单+拟录取公示名单',
    'article_url': 'https://yjsgl.zcmu.edu.cn/show/6032',
    'title': '浙江中医药大学2026年硕士研究生拟录取名单公示(附一志愿复试名单)',
    'file': '原始件/浙江中医药大学/6011_att2.xlsx, 2026拟录取名单.xlsx',
}
path, nrows = emit_migration(SCHOOL, SCODE, agg, source_meta, MIG_NO,
    scope_extra='复试端=全校一志愿复试名单1760+士兵3;录取端=全校拟录取1753(一志愿+调剂,调剂按编号前5位剔除);'
                '医学院打通招生两端学院粒度一致;名单未区分学习方式按全日制计;推免另榜不含')
print('migration:', path, nrows, 'rows')

out_json(SCHOOL, {
    'groups': {f'{k[0]}|{k[1]}|{k[2]}|{k[3]}': {'fushi': v['fushi'], 'luqu': v['luqu'],
               'luqu_tiaoji': v['luqu_tiaoji']} for k, v in sorted(agg.items())},
    'fushi_total': sum(v['fushi'] for v in agg.values()),
    'luqu_total': sum(v['luqu'] for v in agg.values()),
    'problems': problems,
})
log_source(SCHOOL, [
    'https://yjsgl.zcmu.edu.cn/show/6011 | 2026-03-27 | 一志愿复试通知 附件2全校一志愿复试名单1760人(6011_att2.xlsx)+附件3士兵3人',
    'https://yjsgl.zcmu.edu.cn/show/6032 | 2026-05-14 | 2026拟录取名单公示 xlsx 1753人(一志愿+调剂,无推免)',
    '届次核对: 两端考生编号第6位均为6(2026届); 医学院打通招生,两端学院粒度一致',
])
print('problems:', len(problems))
for p in problems:
    print(' -', p)
