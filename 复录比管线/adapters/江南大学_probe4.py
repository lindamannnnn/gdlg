#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""江南侦察4：ID 邻近扫描缺失学院的建议录取/拟录取页 + 重试 404 名单页。"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCH = '江南大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

SCAN = [  # (sub, treeid, start_id, end_id)
    ('busi', 1172, 18761, 18840),
    ('iot', 1022, 4665, 4730),
    ('wxms', 1023, 9380, 9445),
    ('feet', 1050, 1573, 1640),
    ('see', 1096, 8258, 8330),
    ('im', 1044, 1947, 2010),
    ('renwen', 1049, 4603, 4700),
    ('mba', 1043, 6408, 6470),
]
KW = re.compile(r'建议录取|拟录取|复试成绩|复试结果')
found = {}
for sub, tid, a, b in SCAN:
    hits = []
    for nid in range(a, b):
        u = f'https://{sub}.jiangnan.edu.cn/info/{tid}/{nid}.htm'
        try:
            h = fetch(u, retries=0, timeout=10).decode('utf-8', 'ignore')
        except Exception:
            continue
        m = re.search(r"<span class=['\"]Article_Title['\"]>([^<]+)</span>", h) or re.search(r'<title>([^<]+)</title>', h)
        t = (m.group(1) if m else '').strip()
        if '2026' in t and KW.search(t) and '博士' not in t and '推免' not in t:
            hits.append((u, t))
            print(sub, nid, t[:70])
    found[sub] = hits
    print('==', sub, len(hits))

json.dump(found, open(os.path.join(RAW, 'idscan_found.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# 重试 404 名单页
for sub, u in [('busi', 'https://busi.jiangnan.edu.cn/info/1172/18760.htm'),
               ('iot', 'https://iot.jiangnan.edu.cn/info/1022/4664.htm'),
               ('wxms', 'https://wxms.jiangnan.edu.cn/info/1023/9379.htm'),
               ('feet', 'https://feet.jiangnan.edu.cn/info/1050/1572.htm')]:
    try:
        d = fetch(u, retries=1, timeout=15)
        save_raw(SCH, f'fushi_{sub}.html', d)
        print('RETRY OK', sub, len(d))
    except Exception as e:
        print('RETRY FAIL', sub, repr(e)[:60])
