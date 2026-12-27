#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学：抓文章页 showVsbpdfIframe 的 __local PDF 直链并下载。"""
import sys, os, re, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

RAW = os.path.join('原始件', '长江大学')
for f in sorted(glob.glob(os.path.join(RAW, '*_*.html'))):
    base = os.path.basename(f)
    if base.startswith(('gs_', 'probe')):
        continue
    h = open(f, encoding='utf-8', errors='ignore').read()
    host = None
    if os.path.exists(f + '.url'):
        m = re.match(r'(https?://[^/]+)', open(f + '.url', encoding='utf-8', errors='ignore').readline().strip())
        host = m.group(1) if m else None
    if not host:
        m = re.search(r'https?://[\w.]+yangtzeu\.edu\.cn', h)
        host = m.group(0) if m else None
    if not host:
        continue
    pdfs = re.findall(r'showVsbpdfIframe\("([^"]+\.pdf)"', h)
    n = 0
    for p in dict.fromkeys(pdfs):
        out = os.path.join(RAW, f'{base[:-5]}_pdf{n}.pdf')
        n += 1
        if os.path.exists(out):
            continue
        try:
            data = fetch(host + p if p.startswith('/') else p, referer=host + '/', retries=1, timeout=60)
            if data[:4] != b'%PDF':
                print('NOTPDF', base, p[:60], len(data))
                continue
            save_raw('长江大学', os.path.basename(out), data)
            print('OK', os.path.basename(out), len(data))
        except Exception as e:
            print('FAIL', base, p[:60], e)
print('DONE')
