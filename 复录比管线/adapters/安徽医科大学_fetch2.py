#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安医大：从一志愿双端文章页抓附件（pdf/xls/xlsx/doc）。"""
import sys, os, re, json
from urllib.parse import urlparse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, RAW_DIR

SCHOOL = '安徽医科大学'
RAW = os.path.join(RAW_DIR, SCHOOL)
d = json.load(open(os.path.join(os.path.dirname(os.path.dirname(RAW)), '输出', SCHOOL, 'fetch_manifest.json'), encoding='utf-8'))

BAD = re.compile(r'博士|推免|2027|调剂|递补|放弃')
PICK = []
for m in d['manifest']:
    t = m['title']
    if BAD.search(t):
        continue
    if re.search(r'复试名单', t):
        PICK.append((m['unit'], '复试', m))
    elif re.search(r'拟录取', t):
        PICK.append((m['unit'], '拟录取', m))

def norm(u, base):
    if u.startswith('//'):
        return 'https:' + u
    if u.startswith('/'):
        p = urlparse(base)
        return f'{p.scheme}://{p.netloc}{u}'
    if not u.startswith('http'):
        return base.rsplit('/', 1)[0] + '/' + u
    return u

seen_units = set()
for unit, kind, m in PICK:
    h = open(os.path.join(RAW, m['file']), encoding='utf-8', errors='ignore').read()
    links = re.findall(r'href="([^"]+)"', h)
    got = 0
    for l in links:
        if not re.search(r'__local|download|\.pdf|\.xlsx?|\.docx?', l, re.I):
            continue
        if re.search(r'\.(css|js|jpg|jpeg|png|gif|ico)', l, re.I):
            continue
        u = norm(l, m['url'])
        ext = (re.search(r'\.(pdf|xlsx?|docx?)(?:\?|$)', u, re.I) or [None, 'bin'])[1]
        fn = f"{unit}/{kind}_{re.sub(r'[^0-9A-Za-z]', '_', u)[-55:]}.{ext}"
        try:
            b = fetch(u, timeout=60, retries=1)
            if len(b) < 400:
                print('  SMALL', unit, u[:70], len(b)); continue
            os.makedirs(os.path.join(RAW, unit), exist_ok=True)
            save_raw(SCHOOL, fn, b)
            got += 1
            print('OK', unit, kind, ext, len(b))
        except Exception as e:
            print('FAIL', unit, u[:70], str(e)[:40])
    print(unit, kind, m['title'][:40], '->', got, 'atts')
