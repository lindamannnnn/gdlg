#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闽南师大定向补探：已知ID定位频道+邻近范围扫标题；jkxy 走栏目翻页。"""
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
    t = re.sub(r'-[^-]{0,20}(学院|研究院|大学)$', '', t)
    return url, t

def scan(dom, ch, lo, hi, key=re.compile(r'2026')):
    hits = []
    for n in range(lo, hi + 1):
        r = title_of(dom, ch, n)
        if r and key.search(r[1]):
            hits.append(r)
    for u, t in hits:
        print(f'   {u} | {t[:70]}')
    sys.stdout.flush()
    return hits

print('== sjc 1090/7060-7100'); scan('sjc', 1090, 7060, 7100)
print('== bio 1051/14330-14360'); scan('bio', 1051, 14330, 14360)
print('== math 1091/24690-24721'); scan('math', 1091, 24690, 24721)
print('== sxy 1581/35271-35295'); scan('sxy', 1581, 35271, 35295)
print('== tyxy 1033/7081-7171'); scan('tyxy', 1033, 7081, 7171)
print('== his 1013/6447-6520'); scan('his', 1013, 6447, 6520)
print('== hxxy 1047/9540-9605'); scan('hxxy', 1047, 9540, 9605)
print('== wxxy 1085+1033 /10185-10200'); scan('wxxy', 1085, 10185, 10200); scan('wxxy', 1033, 10185, 10200)
print('== mnwh 6388 多频道定位')
for ch in ['1004','1005','1006','1008','1009','1012','1030','1031','1033','1034','1038']:
    r = title_of('mnwh', ch, 6388)
    if r: print('  ', r[0], '|', r[1][:70])
print('== marx 14542 多频道定位')
for ch in ['1011','1012','1016','1017','1023','1024','1027','1028','1040','1120','1280']:
    r = title_of('marx', ch, 14542)
    if r: print('  ', r[0], '|', r[1][:70])
print('== zwx 1101/57745-57870'); scan('zwx', 1101, 57745, 57870)
print('== dfl 7396 多频道定位')
for ch in ['1021','1024','1025','1026','1027','1043','1044','1113','1172']:
    r = title_of('dfl', ch, 7396)
    if r: print('  ', r[0], '|', r[1][:70])
print('== yishu 11336 多频道定位')
for ch in ['1035','1094','1125','1180','1193','1194','1220']:
    r = title_of('yishu', ch, 11336)
    if r: print('  ', r[0], '|', r[1][:70])
