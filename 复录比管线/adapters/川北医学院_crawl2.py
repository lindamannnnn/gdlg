#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""川北医学院 定向抓取 v3: 每频道只扫首页链接到的栏目页前2页 + 常见栏目名。"""
import sys, os, re, time, json
from urllib.parse import urljoin
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import fetch

CH = ['lcyxy','yxyxxy','hlxy','kqyxy','ysgyxy','jyyxy','zxyjh',
      'ggwsxy','glxy','yxy','jswsxy','mkszyxy','tyb','dwyjsgzb']
TITLE_RE = re.compile(r'2026.{0,40}(复试.{0,4}(成绩|结果)|复试名单|拟录取)|(复试.{0,4}(成绩|结果)|拟录取).{0,40}2026')

def get(u):
    try:
        return fetch(u, timeout=20, retries=0).decode('utf-8','ignore')
    except Exception:
        return None

found = {}
for ch in CH:
    base = f'https://www.nsmc.edu.cn/{ch}/'
    home = get(base)
    if not home:
        print(ch, 'HOME FAIL'); continue
    # 首页直接命中的文章链接 + 栏目候选
    arts, cols = {}, []
    for m in re.findall(r'href="([^"#]+\.htm)"', home):
        u = urljoin(base, m)
        if not u.startswith(base):
            continue
        if 'info/' in u:
            cols.append(u)  # 首页可能直接挂文章
        else:
            cols.append(u)
    # 栏目页只取前3页
    seen_pages = set()
    for colu in cols:
        if 'info/' in colu:
            pages = [colu]
        else:
            pages = [colu, colu[:-4].rstrip('/') + '/1.htm', colu[:-4].rstrip('/') + '/2.htm']
        for u in pages:
            if u in seen_pages:
                continue
            seen_pages.add(u)
            h = get(u)
            if not h:
                continue
            for href, t in re.findall(r'<a[^>]+href="([^"]*info/\d+/\d+\.htm)"[^>]*>(.*?)</a>', h, re.S):
                t = re.sub(r'<[^>]+>|\s+', '', t)
                if TITLE_RE.search(t) and '博士' not in t:
                    arts[urljoin(u, href)] = t
    found[ch] = arts
    for u, t in sorted(arts.items()):
        print(ch, u, '|', t[:70])
    print('==', ch, len(arts))

json.dump(found, open(os.path.join(BASE, '原始件', '川北医学院', '_articles.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
