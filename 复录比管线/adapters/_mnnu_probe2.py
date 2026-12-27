#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闽南师大各学院 2026 研究生复试/拟录取页面清单 v2：
首页→名称含(通知|公告|招生|研究生|新闻|就业)的栏目页→前3页(含/N.htm)→按标题关键词筛文章。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

DOMS = ['sjc', 'cs', 'bio', 'math', 'sxy', 'wxxy', 'mnwh', 'tyxy', 'marx',
        'zwx', 'dfl', 'yishu', 'his', 'law', 'hxxy', 'jkxy', 'wlxy', 'jyxy']
COLKEY = re.compile(r'(通知|公告|招生|研究生|新闻|就业|硕士)')
ARTKEY = re.compile(r'(复试|拟录取|调剂|递补|名单公示|录取名单)')
A = re.compile(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)
TAG = re.compile(r'<[^>]+>')

def get(url):
    try:
        return fetch(url, retries=0, timeout=10).decode('utf-8', 'ignore')
    except Exception:
        return None

def text(s):
    return TAG.sub('', s).strip()

def arts_of(html):
    out = {}
    for u, inner in A.findall(html):
        if 'info/' not in u:
            continue
        m = re.search(r'title="([^"]*)"', inner)
        t = text(inner)
        out[u] = t
    return out

def main():
    for dom in DOMS:
        base = f'https://{dom}.mnnu.edu.cn'
        home = get(base + '/')
        if not home:
            print(f'== {dom}: 首页不可达'); sys.stdout.flush(); continue
        cols = []
        for u, inner in A.findall(home):
            t = text(inner)
            if COLKEY.search(t) and 'info/' not in u and not u.startswith('http'):
                cols.append((u, t))
        found = {}
        for u, t in arts_of(home).items():
            if ARTKEY.search(t):
                found[u] = t
        seen_cols = set()
        for cu, ct in cols[:10]:
            if cu in seen_cols:
                continue
            seen_cols.add(cu)
            h = get(f'{base}/{cu}')
            if not h:
                continue
            for u, t in arts_of(h).items():
                if ARTKEY.search(t):
                    found[u] = t
            # 翻页: 同目录 N.htm (1..3)
            d = cu.rsplit('/', 1)
            dirp = (d[0] + '/') if len(d) == 2 else ''
            stem = d[-1].replace('.htm', '')
            for n in (1, 2, 3):
                h2 = get(f'{base}/{dirp}{stem}/{n}.htm')
                if not h2:
                    break
                for u, t in arts_of(h2).items():
                    if ARTKEY.search(t):
                        found[u] = t
        print(f'== {dom} ({len(found)})')
        for u, t in sorted(found.items()):
            print(f'   {u} | {t[:70]}')
        sys.stdout.flush()

if __name__ == '__main__':
    main()
