#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""江南大学侦察：22个学院子域。抓复试名单页附件 + 学院招生频道找拟录取/建议录取。"""
import os, re, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCH = '江南大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

hub = json.load(open(os.path.join(RAW, 'hub_links.json'), encoding='utf-8'))
# 每学院取复试名单链接
fushi = {}
for href, t in hub:
    if '名单' in t:
        sub = re.search(r'https?://(?:www\.)?([a-z0-9]+)\.jiangnan\.edu\.cn', href).group(1)
        fushi[sub] = href
print('subs with 复试名单:', len(fushi))

CHAN_KW = re.compile(r'招生|研究生|通知公告|硕士')
ART_KW = re.compile(r'拟录取|建议录取|录取名单|复试成绩|复试结果|总成绩')

out = {}
for sub, url in sorted(fushi.items()):
    ent = {'fushi_url': url, 'attach': None, 'articles': []}
    try:
        h = fetch(url, retries=1, timeout=25).decode('utf-8', 'ignore')
        save_raw(SCH, f'fushi_{sub}.html', h.encode('utf-8'))
    except Exception as e:
        ent['error'] = repr(e)[:80]
        out[sub] = ent
        print(sub, 'FETCH FAIL', ent['error'])
        continue
    # 附件（三种形态）
    m = re.search(r'href=["\'](/virtual_attach_file\.vsb[^"\']+)["\']', h)
    if not m:
        m = re.search(r'(?:pdfsrc|href)=["\']([^"\']*_upload/article/files/[^"\']+)["\']', h)
    if not m:
        m = re.search(r'href=["\'](/system/_content/download\.jsp[^"\']+)["\']', h)
    if m:
        a = m.group(1).replace('&amp;', '&')
        ent['attach'] = ('https://%s.jiangnan.edu.cn' % sub) + a if a.startswith('/') else a
    # 频道候选
    chans = []
    for href, t in re.findall(r'<a[^>]+href=["\']([^"\']+\.htm)["\'][^>]*>([^<]{2,30})</a>', h):
        if CHAN_KW.search(t) and 'info/' not in href:
            if href.startswith('..'):
                # 相对文章页 ../../zsjy/zsxx.htm
                full = re.sub(r'info/\d+/\d+\.htm$', '', url)
                href = full + href.replace('../', '')
            elif href.startswith('/'):
                href = 'https://%s.jiangnan.edu.cn' % sub + href
            chans.append((href, t))
    # 去重
    seen = set()
    chans = [(u2, t) for u2, t in chans if not (u2 in seen or seen.add(u2))]
    ent['channels'] = [u2 for u2, _ in chans[:4]]
    # 抓频道页 + 分页(最多3页)
    arts = []
    for cu, ct in chans[:3]:
        pages = [cu]
        m2 = re.match(r'(https?://[^/]+/.*?)([^/]+)\.htm$', cu)
        base = m2.group(1)
        stem = m2.group(2)
        pages += [f'{base}{stem}/{n}.htm' for n in range(9, 0, -3)]  # 9,6,3 抽几页
        for pu in pages:
            try:
                ph = fetch(pu, retries=0, timeout=15).decode('utf-8', 'ignore')
            except Exception:
                continue
            items = re.findall(r'contime">\(([\d-]+)\)</span><a href=["\']([^"\']+)["\']\s+title=["\']([^"\']+)["\']', ph)
            if not items:
                items = [('', m.group(1), m.group(2)) for m in
                         re.finditer(r'href=["\']([^"\']*info/\d+/\d+\.htm)["\']\s+title=["\']([^"\']+)["\']', ph)]
            for dt, au, at in items:
                if ART_KW.search(at) and '2026' in at:
                    if au.startswith('..'):
                        au = base + au.replace('../', '')
                    elif au.startswith('/'):
                        au = 'https://%s.jiangnan.edu.cn' % sub + au
                    arts.append((dt, au, at))
    ent['articles'] = sorted(set(arts))
    out[sub] = ent
    print(sub, '| attach:', bool(ent['attach']), '| articles:', len(ent['articles']))
    for dt, au, at in ent['articles']:
        print('    ', dt, at[:60], '|', au[:80])

json.dump(out, open(os.path.join(RAW, 'college_scan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
