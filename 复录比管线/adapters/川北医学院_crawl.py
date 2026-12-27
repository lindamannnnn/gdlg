#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""川北医学院 各院系频道扫描 v2: 相对链接解析, 找 2026 复试成绩/结果公示文章。"""
import sys, os, re, time, json
from urllib.parse import urljoin
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import fetch

CH = ['lcyxy','jcxyyfyxy','yxyxxy','hlxy','kqyxy','ysgyxy','jyyxy','zxyjh',
      'ggwsxy','glxy','mpa','yxy','jswsxy','mkszyxy','tyb','mliszx','mswzx','dwyjsgzb']
TITLE_RE = re.compile(r'(复试.{0,4}(成绩|结果)|复试名单|拟录取)')
found = {}

def get(u, tries=2):
    for i in range(tries):
        try:
            return fetch(u, timeout=30).decode('utf-8','ignore')
        except Exception:
            time.sleep(2)
    return None

for ch in CH:
    base = f'https://www.nsmc.edu.cn/{ch}/'
    home = get(base)
    if not home:
        print(ch, 'HOME FAIL'); continue
    cols = set()
    for m in re.findall(r'href="([^"#]+\.htm)"', home):
        if 'info/' in m:
            continue
        u = urljoin(base, m)
        if u.startswith(base):
            cols.add(u)
    arts = {}
    for colu in sorted(cols):
        for pg in range(0, 12):
            u = colu if pg == 0 else colu[:-4].rstrip('/') + f'/{pg}.htm'
            h = get(u)
            if not h:
                break
            links = re.findall(r'<a[^>]+href="([^"]*info/\d+/\d+\.htm)"[^>]*>(.*?)</a>', h, re.S)
            if not links:
                break
            stop = False
            for href, t in links:
                t = re.sub(r'<[^>]+>|\s+', '', t)
                au = urljoin(u, href)
                if '2026' in t and TITLE_RE.search(t) and '博士' not in t:
                    arts[au] = t
                if re.search(r'2025年.{0,30}(复试|拟录取)', t):
                    stop = True
            if stop:
                break
            time.sleep(0.2)
    found[ch] = arts
    for u, t in sorted(arts.items()):
        print(ch, u, '|', t[:64])
    print('==', ch, len(arts))

os.makedirs(os.path.join(BASE, '原始件', '川北医学院'), exist_ok=True)
json.dump(found, open(os.path.join(BASE, '原始件', '川北医学院', '_articles.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
