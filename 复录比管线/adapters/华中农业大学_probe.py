#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""华中农业大学 逐学院「复试成绩/复试结果/拟录取」双端页发现。
已知子域: cpst(植科) my(动科动医) zyhj(资环) emc(经管) wf(文法) ggxy(公管) coi(信息) lst(生科)
策略: 抓各子域首页+通知公告列表页, 抽 2026 文章链接, 关键词过滤。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '华中农业大学'
SUBS = ['cpst', 'my', 'zyhj', 'emc', 'wf', 'ggxy', 'coi', 'lst',
        'yl', 'sc', 'sp', 'gx', 'lxy', 'wgy', 'mks', 'sky', 'yjs', 'hzau']
KW = re.compile(r'复试成绩|复试结果|复试名单|拟录取|待录取|复试公示|招录情况')
LINK_RE = re.compile(r'href=["\']([^"\']+)["\'][^>]*>([^<]{4,80})<', re.S)

found = {}
for sub in SUBS:
    hits = []
    for path in ['/', '/index.htm', '/index/tzgg.htm', '/tzgg.htm', '/index/tzgg1.htm']:
        url = f'https://{sub}.hzau.edu.cn{path}'
        try:
            html = fetch(url, timeout=25).decode('utf-8', 'ignore')
        except Exception as e:
            continue
        save_raw(SCHOOL, f'probe_{sub}{path.replace("/", "_")}.html', html)
        for m in LINK_RE.finditer(html):
            href, title = m.group(1), re.sub(r'\s+', '', m.group(2))
            if ('2026' in title or '26' in title) and KW.search(title) and '推免' not in title and '博士' not in title:
                if href.startswith('/'):
                    href = f'https://{sub}.hzau.edu.cn{href}'
                elif not href.startswith('http'):
                    href = url.rsplit('/', 1)[0] + '/' + href
                hits.append((href, title))
    if hits:
        found[sub] = sorted(set(hits))
        print(f'[{sub}] {len(found[sub])} 条')
        for u, t in found[sub][:12]:
            print('   ', u, '|', t[:50])
    else:
        print(f'[{sub}] 无命中')

save_raw(SCHOOL, 'subdomain_scan.json', json.dumps(found, ensure_ascii=False, indent=1))
print('DONE', list(found))
