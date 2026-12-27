#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闽南师大补探4：小范围ID扫描 + dfl/jkxy/wxxy 栏目翻页走查。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

def title_of(dom, ch, n):
    url = f'https://{dom}.mnnu.edu.cn/info/{ch}/{n}.htm'
    try:
        html = fetch(url, retries=0, timeout=8).decode('utf-8', 'ignore')
    except Exception:
        return None
    t = re.search(r'<title>([^<]{4,120})</title>', html)
    t = t.group(1).strip() if t else ''
    return url, re.sub(r'-[^-]{0,20}(学院|研究院|大学)$', '', t)

def scan(dom, ch, lo, hi, key=re.compile(r'2026')):
    print(f'== {dom} {ch}/{lo}-{hi}'); sys.stdout.flush()
    for n in range(lo, hi + 1):
        r = title_of(dom, ch, n)
        if r and key.search(r[1]):
            print(f'   {r[0]} | {r[1][:70]}')
    sys.stdout.flush()

scan('sjc', 1090, 6990, 7060)
scan('his', 1013, 6521, 6600)
scan('yishu', 1094, 11570, 11620)
scan('math', 1091, 24721, 24770)
scan('mnwh', 1012, 6389, 6430)
scan('marx', 1024, 14543, 14590)
scan('tyxy', 1033, 7170, 7210)
scan('sxy', 1581, 35295, 35335)
scan('hxxy', 1047, 9500, 9540)

# dfl/jkxy/wxxy 栏目翻页
A = re.compile(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S)
TAG = re.compile(r'<[^>]+>')
def text(s): return TAG.sub('', s).strip()
def get(u):
    try: return fetch(u, retries=0, timeout=10).decode('utf-8', 'ignore')
    except Exception: return None
KEY = re.compile(r'(复试|拟录取|调剂|递补|结果|名单)')
for dom in ['dfl', 'jkxy', 'wxxy']:
    base = f'https://{dom}.mnnu.edu.cn'
    home = get(base + '/')
    cols = []
    for u, inner in A.findall(home):
        t = text(inner)
        if re.search(r'(研究生|招生|通知|公告|就业)', t) and 'info/' not in u and not u.startswith('http'):
            cols.append((u, t))
    print(f'== {dom} 栏目: {cols}')
    for cu, ct in cols:
        for suffix in ['', '/1', '/2', '/3', '/4', '/5', '/6', '/7', '/8']:
            h = get(f'{base}/{cu.replace(".htm", "")}{suffix}.htm' if suffix else f'{base}/{cu}')
            if not h: break
            for u, inner in A.findall(h):
                t = text(inner)
                if 'info/' in u and KEY.search(t) and ('2026' in t or '26年' in t):
                    print(f'   {u} | {t[:70]}')
    sys.stdout.flush()
