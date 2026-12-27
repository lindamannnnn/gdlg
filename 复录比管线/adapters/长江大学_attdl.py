#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学：下载学院文章页中的名单附件(download.jsp/__local pdf xlsx)。"""
import sys, os, re, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

RAW = os.path.join('原始件', '长江大学')
for f in sorted(glob.glob(os.path.join(RAW, '*_*.html'))):
    base = os.path.basename(f)
    if base.startswith(('gs_', 'probe')):
        continue
    h = open(f, encoding='utf-8', errors='ignore').read()
    host = re.sub(r'^.*?(https?://[^/]+).*$', r'\1',
                  open(f + '.url', encoding='utf-8', errors='ignore').readline().strip()) \
        if os.path.exists(f + '.url') else None
    if not host or 'http' not in host:
        # 从 html 里的 canonical/链接推
        m = re.search(r'https?://[\w.]+yangtzeu\.edu\.cn', h)
        host = m.group(0) if m else None
    if not host:
        print('no host', base)
        continue
    links = re.findall(r'(?:href|src)="([^"]*download\.jsp[^"]*)"', h, re.I)
    links += [u for u in re.findall(r'(?:href|src)="([^"]*(?:__local|/docs/)[^"]+\.(?:pdf|xlsx?|docx?)[^"]*)"', h, re.I)]
    n = 0
    for lk in dict.fromkeys(links):
        lk = lk.replace('&amp;', '&')
        url = host + lk if lk.startswith('/') else lk
        stem = base[:-5]
        # 已下载过则跳过（按前缀匹配）
        if glob.glob(os.path.join(RAW, f'{stem}_att{n}.*')):
            n += 1
            continue
        try:
            data = fetch(url, referer=host + '/', retries=1, timeout=40)
        except Exception as e:
            print(f'  FAIL {base} {url[:80]}: {e}')
            n += 1
            continue
        if data[:4] == b'%PDF':
            ext = '.pdf'
        elif data[:2] == b'PK':
            ext = '.xlsx'
        elif data[:4] == b'\xd0\xcf\x11\xe0':
            ext = '.xls'
        elif b'<html' in data[:500].lower():
            print(f'  HTML-not-file {base} {url[:80]}')
            n += 1
            continue
        else:
            ext = '.bin'
        save_raw('长江大学', f'{stem}_att{n}{ext}', data)
        print(f'  {stem}_att{n}{ext} {len(data)}B')
        n += 1
print('DONE')
