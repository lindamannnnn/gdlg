#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学 probe：发现各学院一志愿复试名单页。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

SUBS = {
    '经济与管理学院': 'jjglxy', '石油工程学院': 'pec', '地球科学学院': 'dqkx',
    '农学院': 'nxy', '资源与环境学院': 'dqhx', '电子信息与电气工程学院': 'dxxy',
    '机械工程学院': 'jxgc', '计算机科学学院': 'jky', '教育与体育学院': 'jtxy',
    '医学部': 'med', '地球物理与石油资源学院': 'dqwl', '物理与光电工程学院': 'psat',
    '园艺园林学院': 'yl', '动物科学技术学院': 'dongke', '生命科学学院': 'sky',
    '城市建设学院': 'chengjian', '信息与数学学院': 'shuxue', '马克思主义学院': 'mks',
    '化学与环境工程学院': 'chem', '法学院': 'fxx', '人文与新媒体学院': 'zhongwen',
    '艺术学院': 'art', '外国语学院': 'fl', '会计硕士专业学位教育中心': 'mpacc',
    '录井技术与工程研究院': 'ljjsyjy',
}

LISTKEY = ('tzgg', 'notice', 'yjs', 'zs', 'xwgg', 'gg', 'list', 'index')

def links(html, base):
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', html):
        u, t = m.group(1), re.sub(r'<[^>]+>|\s+', ' ', m.group(2)).strip()
        if u.startswith('/'):
            u = base + u
        elif not u.startswith(('http', '#', 'javascript')):
            u = base + '/' + u
        out.append((u, t))
    return out

for cname, sub in SUBS.items():
    base = f'https://{sub}.yangtzeu.edu.cn'
    try:
        home = fetch(base + '/').decode('utf-8', 'ignore')
    except Exception:
        try:
            base = f'http://{sub}.yangtzeu.edu.cn'
            home = fetch(base + '/').decode('utf-8', 'ignore')
        except Exception as e:
            print(f'{cname}({sub}) HOME ERR {e}')
            continue
    # 首页直接命中
    found = []
    pool = [(u, t) for u, t in links(home, base) if base.split('//')[1] in u]
    for u, t in pool:
        if '复试' in t and '名单' in t and '2026' in t:
            found.append((u, t))
    # 列表页候选
    if not found:
        lists = []
        for u, t in pool:
            low = u.lower()
            if any(k in low for k in LISTKEY) and not re.search(r'\d{4,}', low) \
               and not low.endswith(('.pdf', '.jpg', '.png', '.css', '.js')) \
               and u.rstrip('/') != base and ('list' in low or low.count('/') <= 4 or any(k in t for k in ('通知', '公告', '研究生', '招生'))):
                lists.append(u)
        for lu in list(dict.fromkeys(lists))[:8]:
            try:
                lh = fetch(lu).decode('utf-8', 'ignore')
            except Exception:
                continue
            for u, t in links(lh, base):
                if '复试' in t and '名单' in t and ('2026' in t or '26' in t):
                    found.append((u, t))
            if len(found) >= 4:
                break
    print(f'--- {cname}({sub})')
    for u, t in found[:8]:
        print(f'   {u} | {t[:50]}')
