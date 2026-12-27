#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闽南师大：已确认页面内容可用性检查 + 剩余缺口扫描。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

PAGES = [
 ('cs', 'https://cs.mnnu.edu.cn/info/1055/9523.htm'), ('cs', 'https://cs.mnnu.edu.cn/info/1055/9563.htm'),
 ('cs', 'https://cs.mnnu.edu.cn/info/1055/9713.htm'), ('cs', 'https://cs.mnnu.edu.cn/info/1055/9733.htm'),
 ('cs', 'https://cs.mnnu.edu.cn/info/1055/9833.htm'), ('cs', 'https://cs.mnnu.edu.cn/info/1055/9923.htm'),
 ('cs', 'https://cs.mnnu.edu.cn/info/1055/9963.htm'),
 ('law', 'https://law.mnnu.edu.cn/info/1099/8835.htm'), ('law', 'https://law.mnnu.edu.cn/info/1099/8895.htm'),
 ('law', 'https://law.mnnu.edu.cn/info/1099/9035.htm'), ('law', 'https://law.mnnu.edu.cn/info/1099/9055.htm'),
 ('hxxy', 'https://hxxy.mnnu.edu.cn/info/1047/9573.htm'), ('hxxy', 'https://hxxy.mnnu.edu.cn/info/1047/9603.htm'),
 ('bio', 'https://bio.mnnu.edu.cn/info/1051/14358.htm'), ('bio', 'https://bio.mnnu.edu.cn/info/1051/14458.htm'),
 ('bio', 'https://bio.mnnu.edu.cn/info/1051/14478.htm'), ('bio', 'https://bio.mnnu.edu.cn/info/1051/14508.htm'),
 ('math', 'https://math.mnnu.edu.cn/info/1091/24711.htm'),
 ('sxy', 'https://sxy.mnnu.edu.cn/info/1581/35301.htm'), ('sxy', 'https://sxy.mnnu.edu.cn/info/1581/35281.htm'),
 ('sxy', 'https://sxy.mnnu.edu.cn/info/1581/35251.htm'),
 ('tyxy', 'https://tyxy.mnnu.edu.cn/info/1033/7079.htm'), ('tyxy', 'https://tyxy.mnnu.edu.cn/info/1033/7169.htm'),
 ('mnwh', 'https://mnwh.mnnu.edu.cn/info/1012/6388.htm'),
 ('marx', 'https://marx.mnnu.edu.cn/info/1024/14542.htm'),
 ('zwx', 'https://zwx.mnnu.edu.cn/info/1101/57753.htm'), ('zwx', 'https://zwx.mnnu.edu.cn/info/1101/57853.htm'),
 ('yishu', 'https://yishu.mnnu.edu.cn/info/1094/11336.htm'), ('yishu', 'https://yishu.mnnu.edu.cn/info/1094/11576.htm'),
 ('yishu', 'https://yishu.mnnu.edu.cn/info/1094/11616.htm'),
 ('sjc', 'https://sjc.mnnu.edu.cn/info/1090/7234.htm'), ('sjc', 'https://sjc.mnnu.edu.cn/info/1090/7324.htm'),
]
print('=== 内容可用性 ===')
for tag, url in PAGES:
    try:
        h = fetch(url, retries=0, timeout=12).decode('utf-8', 'ignore')
        cands = len(re.findall(r'\d{15}', h))
        tables = len(re.findall(r'<table', h))
        att = re.findall(r'href="([^"]*(?:\.pdf|\.xlsx?|\.docx?|/download\.jsp[^"]*|__local[^"]*))"', h)
        print(f'{tag:6s} {url.split("/")[-1]:10s} cand={cands:4d} table={tables} att={len(att)} {att[:2] if att else ""}')
    except Exception as e:
        print(f'{tag:6s} {url.split("/")[-1]:10s} ERR {str(e)[:60]}')
    sys.stdout.flush()

def title_of(dom, ch, n):
    url = f'https://{dom}.mnnu.edu.cn/info/{ch}/{n}.htm'
    try:
        html = fetch(url, retries=0, timeout=8).decode('utf-8', 'ignore')
    except Exception:
        return None
    t = re.search(r'<title>([^<]{4,120})</title>', html)
    t = t.group(1).strip() if t else ''
    return url, re.sub(r'-[^-]{0,20}(学院|研究院|大学)$', '', t)

def scan(dom, ch, lo, hi, key=re.compile(r'(2026|调剂|复试|拟录取)')):
    print(f'=== scan {dom} {ch}/{lo}-{hi} ==='); sys.stdout.flush()
    for n in range(lo, hi + 1):
        r = title_of(dom, ch, n)
        if r and r[1] and key.search(r[1]):
            print(f'   {r[0]} | {r[1][:70]}')
    sys.stdout.flush()

scan('hxxy', 1047, 9656, 9700)
scan('sjc', 1090, 7150, 7233)
scan('sxy', 1581, 35335, 35380)
scan('mnwh', 1012, 6431, 6490)
scan('dfl', 1043, 7850, 8100)
scan('wxxy', 1085, 10100, 10250)
scan('jkxy', 1121, 31800, 32050)
