#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""杭师大 probe：对每个学院子域自动发现「2026 拟录取名单(一志愿)」页面 URL。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

SUBS = {
    'jjxy': '经济学院', 'ggxy': '公共管理学院', 'abs': '阿里巴巴商学院',
    'alimba': '阿里巴巴商学院MBA', 'fxy': '沈钧儒法学院', 'marxism': '马克思主义学院',
    'jyxy': '经亨颐教育学院', 'ty': '体育学院', 'rwxy': '人文学院',
    'wgyxy': '外国语学院', 'sxxy': '数学学院', 'wlxy': '物理学院',
    'ch': '材料与化学化工学院', 'cls': '生命与环境科学学院',
    'hise': '信息科学与技术学院', 'eng': '工学院', 'bms': '基础医学院',
    'gwhl': '公共卫生与护理学院', 'pharmacy': '药学院', 'yyxy': '音乐学院',
    'msxy': '美术学院', 'ccc': '文化创意与传媒学院', 'myxy': '李叔同美育学院',
    'lcyxy': '附属医院',
}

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

for sub, cname in SUBS.items():
    base = f'https://{sub}.hznu.edu.cn'
    try:
        home = fetch(base + '/').decode('utf-8', 'ignore')
    except Exception as e:
        print(f'{cname}({sub}) HOME ERR {e}')
        continue
    # 找招生栏目
    nav = [(u, t) for u, t in links(home, base)
           if any(k in t for k in ('招生', '研究生')) and 'hznu.edu.cn' in u]
    cand_lists = []
    for u, t in nav:
        if u.rstrip('/').endswith(sub + '.hznu.edu.cn'):
            continue
        cand_lists.append(u)
    found = []
    for lu in list(dict.fromkeys(cand_lists))[:8]:
        try:
            h = fetch(lu).decode('utf-8', 'ignore')
        except Exception:
            continue
        for u, t in links(h, base):
            if '拟录取' in t and '2026' in t and '推免' not in t:
                found.append((u, t))
        if found:
            break
    print(f'--- {cname}({sub})')
    for u, t in found[:6]:
        print(f'   {u} | {t[:50]}')
