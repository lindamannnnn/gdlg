#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""贵州大学侦察：sszs 全分页找拟录取公示；抽学院页看结构。"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCH = '贵州大学'
# 1) sszs 分页
for i in range(1, 8):
    url = 'https://gs.gzu.edu.cn/sszs/list.htm' if i == 1 else f'https://gs.gzu.edu.cn/sszs/list{i}.htm'
    try:
        data = fetch(url)
    except Exception as e:
        print(i, 'FAIL', e)
        break
    html = data.decode('utf-8', 'ignore')
    save_raw(SCH, f'sszs_list{i}.html', data)
    items = re.findall(r'<a[^>]+href="(/2026/[^"]+)"[^>]*title="([^"]+)"', html)
    if not items:
        items = re.findall(r'href="(/2026/[^"]+page\.htm)"[^>]*>\s*([^<]{4,80})', html)
    print(f'--- list{i}: {len(items)} items')
    for href, title in items:
        print('   ', href, title.strip())
    if not items:
        break

# 2) 抽 2 个学院页
for u in ['http://econ.gzu.edu.cn/2026/0319/c2589a266156/page.htm',
          'http://cs.gzu.edu.cn/2026/0319/c16270a266214/page.htm']:
    try:
        data = fetch(u)
        html = data.decode('utf-8', 'ignore')
        m = re.search(r'<title>([^<]+)</title>', html)
        print('=== ', u, '|', m.group(1).strip() if m else '?')
        # 附件链接
        for href, txt in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>([^<]{2,80})</a>', html):
            if re.search(r'\.(pdf|xlsx?|docx?)($|\?)|download', href, re.I) or '附件' in txt or '名单' in txt or '结果' in txt:
                print('    attach:', href, '|', txt.strip()[:60])
        save_raw(SCH, 'probe_' + u.split('/')[-2] + '.html', data)
    except Exception as e:
        print(u, 'FAIL', e)
