#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""江南侦察2：对每学院的候选频道顺序翻页，收齐 2026-03~05 的录取/成绩文章。"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCH = '江南大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

scan = json.load(open(os.path.join(RAW, 'college_scan.json'), encoding='utf-8'))
ART_KW = re.compile(r'拟录取|建议录取|录取名单|复试成绩|复试结果|复试总成绩|总成绩|拟接收')

def chan_pages(sub, cu, maxn=12):
    """顺序翻频道页：page0=cu, 之后 {stem}/{N}.htm N=1..maxn。遇连续2页404或日期<2026-01 停。"""
    m2 = re.match(r'(https?://[^/]+/.*?)([^/]+)\.htm$', cu)
    if not m2:
        return
    base, stem = m2.group(1), m2.group(2)
    urls = [cu] + [f'{base}{stem}/{n}.htm' for n in range(maxn, 0, -1)]
    miss = 0
    for pu in urls:
        try:
            ph = fetch(pu, retries=0, timeout=15).decode('utf-8', 'ignore')
        except Exception:
            miss += 1
            if miss >= 3:
                break
            continue
        if len(ph) < 3000:
            miss += 1
            if miss >= 3:
                break
            continue
        items = re.findall(r'contime">\(([\d-]+)\)</span><a href=["\']([^"\']+)["\']\s+title=["\']([^"\']+)["\']', ph)
        if not items:
            # 另一种列表格式
            items = []
            for m in re.finditer(r'href=["\']([^"\']*info/\d+/\d+\.htm)["\'][^>]*title=["\']([^"\']+)["\']', ph):
                items.append(('', m.group(1), m.group(2)))
        if items:
            yield pu, items
            dts = [d for d, _, _ in items if d]
            if dts and max(dts) < '2026-02-01':
                break

out = {}
for sub, ent in sorted(scan.items()):
    chans = ent.get('channels') or []
    arts = []
    for cu in chans[:3]:
        for pu, items in chan_pages(sub, cu) or []:
            for dt, au, at in items:
                if ART_KW.search(at) and ('2026' in at or dt.startswith('2026-03') or dt.startswith('2026-04') or dt.startswith('2026-05')):
                    if au.startswith('..'):
                        au = re.match(r'(https?://[^/]+/)', cu).group(1) + au.replace('../', '')
                    elif au.startswith('/'):
                        au = 'https://%s.jiangnan.edu.cn' % sub + au
                    elif not au.startswith('http'):
                        au = re.sub(r'[^/]+\.htm$', '', cu) + au
                    arts.append((dt, au, at))
    arts = sorted(set(arts))
    out[sub] = arts
    print(sub, len(arts))
    for dt, au, at in arts:
        print('    ', dt, at[:64], '|', au[:90])

json.dump(out, open(os.path.join(RAW, 'luqu_scan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
