#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""海南大学 跨页校验：PDF 全文(去空白)15位编号数 vs 解析行数。"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '海南大学')
CAND = re.compile(r'(\d{15})')

# 解析行数来自最近一次 run 输出
EXP = {'att_107_0': 152, 'att_121_0': 67, 'att_121_1': 388, 'att_127_0': 7,
       'att_127_1': 20, 'att_127_2': 212, 'att_127_3': 94, 'att_805_0': 227}

ok = True
for fn in sorted(os.listdir(RAW)):
    if not fn.endswith('.pdf'):
        continue
    key = fn[:9]
    if key not in EXP:
        continue
    d = pymupdf.open(os.path.join(RAW, fn))
    txt = ''.join(pg.get_text() for pg in d)
    n = len(CAND.findall(re.sub(r'\s+', '', txt)))
    n1 = len([c for c in CAND.findall(re.sub(r'\s+', '', txt)) if c.startswith('10589')])
    status = 'OK' if n1 == EXP[key] else 'MISMATCH'
    if status != 'OK':
        ok = False
    print(key, 'pages', d.page_count, 'full15', n, 'full10589', n1, 'parsed', EXP[key], status)
print('ALL OK' if ok else 'HAS MISMATCH')
