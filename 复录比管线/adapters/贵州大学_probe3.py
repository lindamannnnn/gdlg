#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""贵大侦察3：爬各学院频道列表，找复试结果/拟录取/复试名单文章。"""
import os, re, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCH = '贵州大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 从汇总页抽 (sub, channel)
html = open(os.path.join(BASE, '原始件', SCH, '复试名单汇总页_266220.html'), encoding='utf-8', errors='ignore').read()
pairs = set()
for m in re.finditer(r'href="http://([a-z0-9]+)\.gzu\.edu\.cn/2026/\d+/c(\d+)a\d+/page\.htm"', html):
    pairs.add(m.groups())
print('subdomain/channel pairs:', len(pairs))

KW = re.compile(r'复试结果|复试成绩|拟录取|复试名单|复试总')
found = []
fails = []
for sub, ch in sorted(pairs):
    for pi in range(1, 4):
        url = f'http://{sub}.gzu.edu.cn/{ch}/list.htm' if pi == 1 else f'http://{sub}.gzu.edu.cn/{ch}/list{pi}.htm'
        try:
            d = fetch(url, retries=1, timeout=25)
        except Exception as e:
            if pi == 1:
                fails.append((sub, ch, repr(e)[:60]))
            break
        h = d.decode('utf-8', 'ignore')
        save_raw(SCH, f'chan_{sub}_{ch}_list{pi}.html', d)
        items = re.findall(r"href='(/2026/[^']+page\.htm)'[^>]*title='([^']+)'", h)
        dates = re.findall(r'class="news_meta">([\d-]+)<', h)
        hit = 0
        for (href, t), dt in zip(items, dates + [''] * len(items)):
            if KW.search(t):
                found.append((sub, ch, dt, f'http://{sub}.gzu.edu.cn{href}', t))
                hit += 1
        if not items or (dates and dates[-1] < '2026-03-01'):
            break
        if pi == 3:
            break

print('FAILS:', len(fails))
for f in fails:
    print('  ', f)
print('FOUND articles:', len(found))
for sub, ch, dt, u, t in sorted(found, key=lambda x: (x[0], x[2])):
    print(f'{sub:8s} {dt} {t[:60]} | {u}')
with open(os.path.join(BASE, '原始件', SCH, 'articles_found.json'), 'w', encoding='utf-8') as f:
    json.dump([{'sub': s, 'ch': c, 'date': d, 'url': u, 'title': t} for s, c, d, u, t in found], f, ensure_ascii=False, indent=1)
