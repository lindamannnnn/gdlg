#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""FAFU：下载 crawl_found.json 中 2026 文章页 + 附件（curl）。"""
import os, re, json, subprocess

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '福建农林大学')

d = json.load(open(os.path.join(RAW, 'crawl_found.json'), encoding='utf-8'))


def curl(url, timeout=50):
    r = subprocess.run(['curl', '-skL', '--max-time', str(timeout), url], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def slug(s):
    return re.sub(r'[^0-9A-Za-z]', '_', s)[-60:]


ATT = re.compile(r'''(?:href|src)=['"]([^'"]*(?:__local|\.pdf|\.xlsx?|\.docx?)[^'"]*)['"]''', re.I)
for url, (cname, title) in d.items():
    if '2026' not in title:
        continue
    b = curl(url)
    if not b or len(b) < 800:
        print('PAGE_FAIL', cname, url); continue
    h = b.decode('utf-8', 'ignore')
    page_fn = f'art_{cname}_{slug(url)}.html'
    open(os.path.join(RAW, page_fn), 'w', encoding='utf-8').write(h)
    n = 0
    for m in ATT.finditer(h):
        au = m.group(1)
        if re.search(r'\.(css|js|jpe?g|png|gif|ico)', au, re.I):
            continue
        if au.startswith('//'):
            au = 'https:' + au
        elif au.startswith('/'):
            au = re.sub(r'(https?://[^/]+).*', r'\1', url) + au
        elif not au.startswith('http'):
            au = url.rsplit('/', 1)[0] + '/' + au
        ab = curl(au)
        if not ab or len(ab) < 300:
            print('  ATT_FAIL', au[:80]); continue
        ext = (re.search(r'\.(pdf|xlsx?|docx?)(?:\?|$)', au, re.I) or [None, 'bin'])[1]
        kind = '拟录取' if '拟录取' in title else ('复试成绩' if '成绩' in title else '复试')
        fn = f'{kind}_{cname}_{slug(au)}.{ext}'
        open(os.path.join(RAW, fn), 'wb').write(ab)
        n += 1
        print('  OK', cname, kind, ext, len(ab))
    print(cname, title[:40], '->', n, 'atts')
