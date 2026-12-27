#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内民大：探测各学院子站，找 2026 复试成绩/拟录取 公示页。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SUBS = ['jjxy','jj','fxy','mks','mksxy','jky','jyxy','ty','wxy','wx','mgx','mgxy','wy','wgy','wyxy',
        'ls','lsxy','sx','sxxy','wl','wlxy','chem','ct','gx','gxy','nongxue','dk','dkxy','life',
        'jcy','jcyxy','myy','my','ggws','med','yy','ms','msxy','cy','cyxy','gl','glxy','hl','hlxy']
KEY = re.compile(r'(2026|研考).*(复试|拟录取)|(复试|拟录取).*(2026|研考)')

found = []
for sub in SUBS:
    home = f'http://{sub}.imun.edu.cn/'
    try:
        h = fetch(home, timeout=15, retries=0).decode('utf-8', 'ignore')
    except Exception:
        continue
    # 找通知公告类栏目链接
    navs = set(re.findall(r'href="([^"]*(?:tzgg|tzgs|xxgg|xwgg|news|notice|list|index)[^"]*)"', h, re.I))
    cand_pages = set()
    # 首页直接出现的文章链接
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', h):
        u, t = m.group(1), re.sub(r'<[^>]+>|\s+', ' ', m.group(2)).strip()
        if KEY.search(t):
            cand_pages.add((u, t))
    for nav in list(navs)[:6]:
        if nav.startswith('/'):
            nav = home.rstrip('/') + nav
        elif not nav.startswith('http'):
            nav = home.rstrip('/') + '/' + nav
        try:
            h2 = fetch(nav, timeout=15, retries=0).decode('utf-8', 'ignore')
        except Exception:
            continue
        for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', h2):
            u, t = m.group(1), re.sub(r'<[^>]+>|\s+', ' ', m.group(2)).strip()
            if KEY.search(t) and ('info' in u or 'article' in u or '.htm' in u):
                cand_pages.add((u, t))
    for u, t in sorted(cand_pages):
        print(f'{sub}\t{t[:60]}\t{u}')
        found.append((sub, t, u))
print('TOTAL', len(found))
