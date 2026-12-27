#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""贵大侦察2：sszs 全分页条目（单引号兼容），找拟录取公示。"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCH = '贵州大学'
all_items = []
for i in range(1, 20):
    url = 'https://gs.gzu.edu.cn/sszs/list.htm' if i == 1 else f'https://gs.gzu.edu.cn/sszs/list{i}.htm'
    try:
        data = fetch(url)
    except Exception as e:
        print(i, 'FAIL', repr(e)[:80])
        break
    html = data.decode('utf-8', 'ignore')
    save_raw(SCH, f'sszs_list{i}.html', data)
    items = re.findall(r"href='(/2026/[^']+page\.htm)'[^>]*title='([^']+)'", html)
    dates = re.findall(r'class="news_meta">([\d-]+)<', html)
    print(f'--- list{i}: {len(items)} items, dates {dates[0] if dates else "?"}..{dates[-1] if dates else "?"}')
    for (href, t), d in zip(items, dates):
        all_items.append((d, href, t))
    if not items:
        break
    if dates and dates[-1] < '2026-03-01':
        break

for d, href, t in all_items:
    print(d, href, t)
