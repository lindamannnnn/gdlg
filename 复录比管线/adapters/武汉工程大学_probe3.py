#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WIT probe3：缺漏学院抓 通知公告栏目（含分页 + title 属性匹配）。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

HOSTS = {
    '化工与制药学院': ('mep', 'index/tzgg.htm'),
    '化学与环境工程学院': ('cee', 'index/tzgg.htm'),
    '管理学院': ('cm', 'news/tzgg.htm'),
    '法商学院(知识产权学院)': ('ll', 'index/tzgg.htm'),
    '艺术设计学院': ('ads', 'index/tzgg.htm'),
    '机电工程学院': ('me', 'index/tzgg.htm'),
    '材料科学与工程学院': ('mse', 'index/tzgg.htm'),
    '光电信息与能源工程学院、数理学院': ('ss', 'index/tzgg.htm'),
    '外语学院': ('fl', 'index/tzgg.htm'),
}

def links_from(h, base):
    out = []
    # <a href="..." title="..."> 或 inner text
    for m in re.finditer(r'<a\s+[^>]*href="([^"]+)"[^>]*?(?:title="([^"]*)")?[^>]*>([\s\S]*?)</a>', h):
        au, ti, inner = m.group(1), m.group(2) or '', re.sub(r'<[^>]+>|\s+', '', m.group(3))
        t = ti or inner
        if re.search(r'复试(成绩|名单)公示', t) and '2026' in t and '推免' not in t:
            if au.startswith('/'):
                au = 'https://' + base.split('/')[2] + au
            elif not au.startswith('http'):
                au = base.rsplit('/', 1)[0] + '/' + au
            out.append((au.replace('/index/../', '/').replace('/xygk/../', '/'), t))
    return out

found = json.load(open('原始件/武汉工程大学/fushi_links.json', encoding='utf-8'))
for cname, (sub, lp) in HOSTS.items():
    got = []
    base = f'https://{sub}.wit.edu.cn/{lp}'
    stem = lp[:-4]  # 去掉 .htm
    cands = [lp] + [f'{stem}/{i}.htm' for i in range(1, 10)]
    for p in cands:
        u = f'https://{sub}.wit.edu.cn/{p}'
        try:
            h = fetch(u, retries=0, timeout=15).decode('utf-8', 'ignore')
        except Exception:
            continue
        if len(h) < 3000:
            continue
        got += links_from(h, u)
    seen = set(); ded = []
    for au, t in got:
        if au not in seen:
            seen.add(au); ded.append((au, t))
    found[cname] = ded
    print(f'--- {cname} ({sub}): {len(ded)}')
    for au, t in ded[:12]:
        print('   ', au[:110], '|', t[:42])

json.dump(found, open('原始件/武汉工程大学/fushi_links.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
