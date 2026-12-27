#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""河北师大 probe2：抓一志愿拟录取名单 + 调剂拟录取名单 download.jsp。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source

# 1) 硕士招生列表页找一志愿拟录取通知链接
idx = fetch('https://yjsy.hebtu.edu.cn/a/zsgl/sszs/', retries=1).decode('utf-8', 'ignore')
save_raw('河北师范大学', '硕士招生列表页.html', idx)
links = re.findall(r'href="([^"]+)"[^>]*>([^<]*拟录取[^<]*)</a>', idx)
for u, t in links:
    print('LIST:', u, '|', t.strip())

# 2) 直接试三个已知 download.jsp
KNOWN = {
    '拟录取_第一次调剂.pdf': 'https://yjsy.hebtu.edu.cn/dynamic/download.jsp?id=d5ae8328db7648858b608807f73c4fc2',
    '拟录取_退役士兵.pdf': 'https://yjsy.hebtu.edu.cn/dynamic/download.jsp?id=8121e9553cac405ca5b07d30cf3558d7',
    '拟录取_立功.pdf': 'https://yjsy.hebtu.edu.cn/dynamic/download.jsp?id=15dda1c7d2764b40a53c14527c8a3ca4',
}
for fn, u in KNOWN.items():
    try:
        d = fetch(u, retries=1)
        kind = 'PDF' if d[:4] == b'%PDF' else ('XLSX' if d[:2] == b'PK' else 'OTHER')
        print(fn, kind, len(d))
        if kind in ('PDF', 'XLSX'):
            save_raw('河北师范大学', fn, d)
            log_source('河北师范大学', [f'{fn} <- {u}'])
    except Exception as e:
        print(fn, 'ERR', e)
