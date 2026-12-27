#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""福建农林大学(10389) 2026 复录比推算：学院级双端拼接。
可用双端：
  食品科学学院(spxy)：复试名单.xlsx(4 sheet) + 拟录取0331(4 sheet)/0401(2 sheet)（备注=拟录取才计，递补/放弃剔除）
  植物保护学院(zbxy)：复试成绩.xlsx + 一志愿拟录取.pdf（考生类型=一志愿）
问题(缺端或图片名单)：马克思主义学院/材料工程学院(只有复试)、国际菌草学院(拟录取为图片)、风景园林与艺术学院(复试名单为图片)、
  校级拟录取公示(410撤页)、其余学院2026名单已过公示期撤稿。
"""
import os, re, sys, glob, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import aggregate, verify, emit_migration, out_json, parse_pdf_tables, is_tiaoji

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '福建农林大学')
SCHOOL = '福建农林大学'
CODE = '10389'
MIG_NO = 270

rows = []
problems = []

# ---------- 食品科学学院 ----------
import openpyxl
SPXY_COLLEGE = '食品科学学院'
fs_file = glob.glob(os.path.join(RAW, '复试_食品科学学院*.xlsx'))[0]
wb = openpyxl.load_workbook(fs_file)
sheet_map = {'食品科学与工程': ('083200', '食品科学与工程', '全日制'),
             '食品工程': ('086003', '食品工程', '全日制'),
             '食品与营养（全）': ('095500', '食品与营养', '全日制'),
             '食品与营养（非全）': ('095500', '食品与营养', '非全日制')}
n_fs = 0
for sname, (code, major, form) in sheet_map.items():
    ws = wb[sname]
    for r in ws.iter_rows(min_row=2, values_only=True):
        if not r[1] or not re.match(r'\d{10,}', str(r[1])):
            continue
        rows.append({'kind': '复试', 'cand': str(r[1]).strip(), 'name': str(r[2]).strip(),
                     'college': SPXY_COLLEGE, 'code': code, 'major': major, 'direction': form})
        n_fs += 1
print('spxy 复试:', n_fs)

n_lq = {}
for f in glob.glob(os.path.join(RAW, '拟录取_食品科学学院*.xlsx')):
    wb2 = openpyxl.load_workbook(f)
    for ws in wb2:
        hdr = [c.value for c in ws[2]]
        bzi = next((i for i, h in enumerate(hdr) if h and '备注' in str(h)), len(hdr) - 1)
        for r in ws.iter_rows(min_row=3, values_only=True):
            if not r[1] or not re.match(r'\d{10,}', str(r[1])):
                continue
            bz = str(r[bzi]).strip() if len(r) > bzi and r[bzi] else ''
            if bz != '拟录取':
                continue  # 递补N / 自愿放弃复试资格 不计
            code = str(r[5]).strip()
            major = str(r[6]).strip()
            form = str(r[4]).strip()
            rows.append({'kind': '拟录取', 'cand': str(r[1]).strip(), 'name': str(r[2]).strip(),
                         'college': SPXY_COLLEGE, 'code': code, 'major': major, 'direction': form})
            n_lq[(major, form)] = n_lq.get((major, form), 0) + 1
print('spxy 拟录取:', n_lq)

# ---------- 植物保护学院 ----------
ZB_COLLEGE = '植物保护学院'
fs2 = os.path.join(RAW, 'zbxy_复试成绩.xlsx')
wb3 = openpyxl.load_workbook(fs2)
ws = wb3.active
n_fs2 = 0
for r in ws.iter_rows(min_row=3, values_only=True):
    if not r[1] or not re.match(r'\d{10,}', str(r[1])):
        continue
    rows.append({'kind': '复试', 'cand': str(r[1]).strip(), 'name': str(r[2]).strip(),
                 'college': ZB_COLLEGE, 'code': str(r[3]).strip(), 'major': str(r[4]).strip(),
                 'direction': str(r[5]).strip() if r[5] else ''})
    n_fs2 += 1
print('zbxy 复试:', n_fs2)

tabs = parse_pdf_tables(os.path.join(RAW, 'zbxy_一志愿拟录取.pdf'))
n_lq2 = 0
for pno, t in tabs:
    hdr_idx = None
    for i, row in enumerate(t[:3]):
        if any('考生编号' in (c or '') for c in row):
            hdr_idx = i
    for ri, row in enumerate(t):
        if hdr_idx is not None and ri <= hdr_idx:
            continue
        if len(row) < 8 or not re.match(r'\d{10,}', (row[2] or '')):
            continue
        if (row[4] or '').strip() != '一志愿':
            continue
        rows.append({'kind': '拟录取', 'cand': row[2].strip(), 'name': (row[3] or '').strip(),
                     'college': ZB_COLLEGE, 'code': (row[6] or '').strip(),
                     'major': (row[7] or '').strip(), 'direction': (row[5] or '').strip()})
        n_lq2 += 1
print('zbxy 拟录取(一志愿):', n_lq2)

# ---------- 聚合 ----------
agg = aggregate(rows, CODE)
# 剔除 ratio<1.0 的组（luqu 含调剂=0，全部10389开头）
drop = []
for k, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        drop.append(k)
        problems.append(f'{k}: 复试{a["fushi"]} < 统考录取{tongkao}，剔除')
for k in drop:
    del agg[k]

probs, rep = verify(agg, SCHOOL)
problems += probs
print(rep)

source_meta = {'site': 'fafu.edu.cn', 'label': '学院一志愿复试名单+一志愿拟录取名单',
               'article_url': 'https://spxy.fafu.edu.cn/7f/7a/c419a425850/page.htm;https://zbxy.fafu.edu.cn/',
               'title': '食品科学学院/植物保护学院2026硕士一志愿复试名单及拟录取名单',
               'file': 'spxy复试名单.xlsx+拟录取0331/0401.xlsx; zbxy复试成绩.xlsx+一志愿拟录取.pdf'}
path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO,
                         scope_extra='校级拟录取公示已撤(410)；仅食品科学学院、植物保护学院双端齐全；马院/材料/菌草/风园缺端或图片名单未计')
print('migration:', path, n, 'rows')
out_json(SCHOOL, {'rows': rows, 'problems': problems,
                  'agg': {str(k): {kk: (list(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()} for k, v in agg.items()}},
         name='聚合_福建农林大学.json')
print('problems:', problems)
