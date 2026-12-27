#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""川北医学院 各院系频道扫描: 找 2026 复试成绩/结果公示文章及附件链接。"""
import sys, os, re, time
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import fetch

CH = ['lcyxy','jcxyyfyxy','yxyxxy','hlxy','kqyxy','ysgyxy','jyyxy','zxyjh',
      'ggwsxy','glxy','mpa','yxy','jswsxy','mkszyxy','tyb','mliszx','mswzx','dwyjsgzb']
TITLE_RE = re.compile(r'(复试(成绩|结果)|拟录取|复试名单)')
found = {}

def get(u, tries=3):
    for i in range(tries):
        try:
            return fetch(u, timeout=30).decode('utf-8','ignore')
        except Exception:
            time.sleep(2)
    return None

for ch in CH:
    home = get(f'https://www.nsmc.edu.cn/{ch}/')
    if not home:
        print(ch, 'HOME FAIL'); continue
    # 收集栏目列表页
    cols = set()
    for m in re.findall(r'href="(/' + ch + r'/[a-z0-9/]+\.htm)"', home):
        if not re.search(r'info/\d+/\d+', m):
            cols.add(m)
    arts = {}
    for col in sorted(cols):
        # 栏目首页+翻页
        for pg in range(0, 10):
            u = f'https://www.nsmc.edu.cn{col}' if pg == 0 else f'https://www.nsmc.edu.cn{col[:-4]}/{pg}.htm'
            h = get(u)
            if not h:
                break
            n = 0
            for url, t in re.findall(r'<a[^>]+href="((?:\.\./)*info/\d+/\d+\.htm|/' + ch + r'/info/\d+/\d+\.htm)"[^>]*>([^<]{4,90})</a>', h):
                t = t.strip()
                if '2026' in t and TITLE_RE.search(t) and '博士' not in t:
                    url = url.replace('../', '/')
                    if not url.startswith('/'):
                        url = '/' + url
                    arts[url] = t
                    n += 1
            # 翻页检测: 若该页无文章链接或已到2025年内容, 提前结束
            if '2025年' in h and '2026年硕士研究生招生' not in h:
                break
            if pg > 0 and n == 0 and '复试' not in h:
                break
            time.sleep(0.3)
    found[ch] = arts
    for u, t in sorted(arts.items()):
        print(ch, u, '|', t[:64])
    print('==', ch, len(arts))

import json
json.dump(found, open(os.path.join(BASE, '原始件', '川北医学院', '_articles.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
