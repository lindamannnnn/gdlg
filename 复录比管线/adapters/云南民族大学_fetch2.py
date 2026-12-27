#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云民大：下载文学院剩余12个双端xls + 打印教育学院各表结构。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, RAW_DIR, parse_xlsx_rows
import xlrd, glob

SCHOOL = '云南民族大学'
BASE = 'https://web.ymu.edu.cn'
RAW = os.path.join(RAW_DIR, SCHOOL)

h = open(os.path.join(RAW, 'page_文学院10872.html'), encoding='utf-8').read()
for m in re.finditer(r'href="(/system/_content/download\.jsp\?[^"]*wbfileid=([0-9A-Fa-f]{32})[^"]*)"[^>]*>([\s\S]*?)</a>', h):
    path, wid, t = m.group(1), m.group(2), re.sub(r'<[^>]+>|\s+', '', m.group(3))
    fn = f'文学院/{wid[:8]}_{re.sub(r"[^0-9A-Za-z一-鿿]", "_", t)[-55:]}.xls'
    if glob.glob(os.path.join(RAW, '文学院', f'{wid[:8]}_*')):
        continue
    try:
        b = fetch(BASE + path, timeout=60, retries=1)
        os.makedirs(os.path.join(RAW, '文学院'), exist_ok=True)
        save_raw(SCHOOL, fn, b)
        print('OK', t[:50], len(b))
    except Exception as e:
        print('FAIL', t[:40], str(e)[:40])

print('\n=== 教育学院 复试资格审核名单 xlsx 结构 ===')
for f in sorted(glob.glob(os.path.join(RAW, '教育学院', '*复试资格审核*.xlsx')))[:2]:
    print('--', os.path.basename(f))
    rows = parse_xlsx_rows(f)
    for r in rows[:5]:
        print('  ', r)
print('\n=== 教育学院 拟录取 xls 结构 ===')
f = os.path.join(RAW, '教育学院', 'att_E3D3D3CA_附件_教育学院2026年硕士研究生拟录取名单_xls.xls')
wb = xlrd.open_workbook(f)
sh = wb.sheet_by_index(0)
print(sh.nrows, sh.ncols)
for r in range(min(6, sh.nrows)):
    print('  ', [sh.cell_value(r, c) for c in range(sh.ncols)])
