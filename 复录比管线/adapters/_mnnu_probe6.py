#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

def scan(dom, ch, lo, hi, key=re.compile(r'(复试|拟录取|调剂|结果|名单)')):
    print(f'=== scan {dom} {ch}/{lo}-{hi} ==='); sys.stdout.flush()
    for n in range(lo, hi + 1):
        url = f'https://{dom}.mnnu.edu.cn/info/{ch}/{n}.htm'
        try:
            html = fetch(url, retries=0, timeout=8).decode('utf-8', 'ignore')
        except Exception:
            continue
        t = re.search(r'<title>([^<]{4,120})</title>', html)
        t = t.group(1).strip() if t else ''
        t = re.sub(r'-[^-]{0,20}(学院|研究院|大学)$', '', t)
        if t and key.search(t):
            print(f'   {url} | {t[:70]}')
    sys.stdout.flush()

scan('wxxy', 1032, 10191, 10400)
scan('jkxy', 1121, 30480, 30700)
