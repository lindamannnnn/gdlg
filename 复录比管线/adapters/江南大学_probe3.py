#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""江南侦察3：每学院用任一可用文章页 → 抽频道链接 → 顺序翻页收集 2026 目标文章。"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCH = '江南大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

hub = json.load(open(os.path.join(RAW, 'hub_links.json'), encoding='utf-8'))
# 补充已知文章页（搜索发现）
EXTRA = {
    'ai': ['https://ai.jiangnan.edu.cn/info/1037/1109.htm'],
    'marxism': ['https://marxism.jiangnan.edu.cn/info/1018/2778.htm'],
}
subs = {}
for href, t in hub:
    sub = re.search(r'https?://(?:www\.)?([a-z0-9]+)\.jiangnan\.edu\.cn', href).group(1)
    subs.setdefault(sub, []).append(href)
for s, ls in EXTRA.items():
    subs.setdefault(s, []).extend(ls)

ART_KW = re.compile(r'建议录取|拟录取|复试名单|复试成绩|复试结果|录取名单')
CHAN_KW = re.compile(r'招生|研究生|通知公告|硕士|教育|录取|新闻')

def chan_urls_from_article(sub, html, art_url):
    out = []
    for href, t in re.findall(r'<a[^>]+href=["\']([^"\']+\.htm)["\'][^>]*>([^<]{2,30})</a>', html):
        if 'info/' in href or not CHAN_KW.search(t):
            continue
        if href.startswith('..'):
            full = re.sub(r'info/\d+/\d+\.htm$', '', art_url)
            href = full + href.replace('../', '')
        elif href.startswith('/'):
            href = 'https://%s.jiangnan.edu.cn' % sub + href
        if 'jiangnan.edu.cn' in href:
            out.append(href)
    # 同频道文章列表页猜测: VSB 无通用规则, 靠导航链接即可
    return list(dict.fromkeys(out))

result = {}
for sub, urls in sorted(subs.items()):
    ent = {'ok_page': None, 'articles': {}}
    # 找一个可用文章页
    page_html, page_url = None, None
    for u in urls:
        try:
            h = fetch(u, retries=0, timeout=15).decode('utf-8', 'ignore')
            if len(h) > 3000:
                page_html, page_url = h, u
                break
        except Exception:
            continue
    if not page_html:
        ent['error'] = 'no working article page'
        result[sub] = ent
        print(sub, 'NO WORKING PAGE')
        continue
    ent['ok_page'] = page_url
    chans = chan_urls_from_article(sub, page_html, page_url)
    # 扫频道
    for cu in chans[:5]:
        m2 = re.match(r'(https?://[^/]+/.*?)([^/]+)\.htm$', cu)
        if not m2:
            continue
        base, stem = m2.group(1), m2.group(2)
        pages = [cu] + [f'{base}{stem}/{n}.htm' for n in range(15, 0, -1)]
        miss = 0
        for pu in pages:
            try:
                ph = fetch(pu, retries=0, timeout=12).decode('utf-8', 'ignore')
            except Exception:
                miss += 1
                if miss >= 4:
                    break
                continue
            if len(ph) < 3000:
                miss += 1
                if miss >= 4:
                    break
                continue
            items = re.findall(r'contime">\(([\d-]+)\)</span><a href=["\']([^"\']+)["\']\s+title=["\']([^"\']+)["\']', ph)
            if not items:
                items = [('', m.group(1), m.group(2)) for m in
                         re.finditer(r'href=["\']([^"\']*info/\d+/\d+\.htm)["\'][^>]*title=["\']([^"\']+)["\']', ph)]
            for dt, au, at in items:
                if ART_KW.search(at) and '2026' in at and '博士' not in at and '推免' not in at:
                    if au.startswith('..'):
                        au = re.match(r'(https?://[^/]+/)', cu).group(1) + au.replace('../', '')
                    elif au.startswith('/'):
                        au = 'https://%s.jiangnan.edu.cn' % sub + au
                    elif not au.startswith('http'):
                        au = base + au
                    ent['articles'][au] = at
            dts = [d for d, _, _ in items if d]
            if dts and max(dts) < '2026-02-01':
                break
    result[sub] = ent
    print(sub, len(ent['articles']))
    for au, at in sorted(ent['articles'].items()):
        print('    ', at[:64], '|', au[:90])

json.dump(result, open(os.path.join(RAW, 'full_scan.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
