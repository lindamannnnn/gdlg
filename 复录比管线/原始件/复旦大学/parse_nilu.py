# -*- coding: utf-8 -*-
"""解析复旦全校拟录取名单 nilu_b.pdf 行结构"""
import sys, re, collections, json
sys.path.insert(0, '../..')
from pipeline import pdf_text_lines

ls = [t for _, t in pdf_text_lines('nilu_b.pdf')]
CAND = re.compile(r'^\d{5}$')
NUMF = re.compile(r'^\d+(\.\d+)?$')

rows = []
i, n = 0, len(ls)
while i < n:
    if CAND.match(ls[i]):
        try:
            row = [ls[i], ls[i+1], ls[i+2], ls[i+3], ls[i+4], ls[i+5]]
            j = i + 6
            bz = ''
            if j < n and not CAND.match(ls[j]) and not NUMF.match(ls[j]):
                bz = ls[j]; j += 1
            rows.append(row + [bz])
            i = j
            continue
        except IndexError:
            break
    i += 1

print('rows:', len(rows))
colleges = collections.Counter(r[2] for r in rows)
print('院系数:', len(colleges))
for c, k in colleges.most_common(80):
    print(c, k)
bz = collections.Counter(r[6] for r in rows if r[6])
print('备注分布:', bz.most_common(30))
json.dump(rows, open('nilu_rows.json', 'w', encoding='utf-8'), ensure_ascii=False)
