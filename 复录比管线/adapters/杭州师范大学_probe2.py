#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""杭师大 probe2：按路径关键词发现各学院招生列表页，再找拟录取名单页。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

SUBS = {
    'jjxy': '经济学院', 'ggxy': '公共管理学院', 'abs': '阿里巴巴商学院',
    'fxy': '沈钧儒法学院', 'marxism': '马克思主义学院',
    'jyxy': '经亨颐教育学院', 'ty': '体育学院', 'rwxy': '人文学院',
    'wgyxy': '外国语学院', 'sxxy': '数学学院', 'wlxy': '物理学院',
    'ch': '材料与化学化工学院', 'cls': '生命与环境科学学院',
    'hise': '信息科学与技术学院', 'eng': '工学院', 'bms': '基础医学院',
    'gwhl': '公共卫生与护理学院', 'pharmacy': '药学院', 'yyxy': '音乐学院',
    'msxy': '美术学院', 'ccc': '文化创意与传媒学院', 'myxy': '李叔同美育学院',
    'lcyxy': '附属医院',
}
LISTKEY = ('yjszs', 'zsxx', 'zsgz', 'sszs', 'zsw', 'zsjy', 'zhaosheng', 'yjsz')

def links(html, base):
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', html):
        u, t = m.group(1), re.sub(r'<[^>]+>|\s+', ' ', m.group(2)).strip()
        if u.startswith('/'):
            u = base + u
        elif not u.startswith('http'):
            u = base + '/' + u
        out.append((u, t))
    return out

result = {}
for sub, cname in SUBS.items():
    base = f'https://{sub}.hznu.edu.cn'
    listpages = set()
    try:
        home = fetch(base + '/').decode('utf-8', 'ignore')
        for u, t in links(home, base):
            low = u.lower()
            if base in u and any(k in low for k in LISTKEY) and not low.endswith(('.shtml', '.htm')):
                listpages.add(u)
            elif base in u and ('zs' in t or '招生' in t) and not low.endswith(('.shtml', '.htm')):
                listpages.add(u)
    except Exception as e:
        print(f'{cname}({sub}) HOME ERR {e}')
        continue
    found = []
    for lu in sorted(listpages)[:10]:
        try:
            h = fetch(lu).decode('utf-8', 'ignore')
        except Exception:
            continue
        for u, t in links(h, base):
            if '拟录取' in t and '2026' in t and '推免' not in t and '转专业' not in t \
               and '政审' not in t and '调档' not in t:
                found.append((u, t, lu))
    print(f'--- {cname}({sub}) lists={len(listpages)}')
    for u, t, lu in found[:8]:
        print(f'   {u} | {t[:45]}')
