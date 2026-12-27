#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WIT probe4：深分页扫描缺漏学院通知公告，直到文章 id 越过 2026-03（<55000）。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

HOSTS = {
    '化工与制药学院': ('mep', 'index/tzgg.htm', 'index/tzgg'),
    '化学与环境工程学院': ('cee', 'index/tzgg.htm', 'index/tzgg'),
    '法商学院(知识产权学院)': ('ll', 'index/tzgg.htm', 'index/tzgg'),
    '艺术设计学院': ('ads', 'index/tzgg.htm', 'index/tzgg'),
    '机电工程学院': ('me', 'index/tzgg.htm', 'index/tzgg'),
    '材料科学与工程学院': ('mse', 'index/tzgg.htm', 'index/tzgg'),
    '光电信息与能源工程学院、数理学院': ('ss', 'index/tzgg.htm', 'index/tzgg'),
    '外语学院': ('fl', 'index/tzgg.htm', 'index/tzgg'),
}

def links_from(h):
    out = []
    for m in re.finditer(r'<a\s+[^>]*href="([^"]*info/\d+/\d+\.htm)"[^>]*?(?:title="([^"]*)")?[^>]*>([\s\S]*?)</a>', h):
        au, ti, inner = m.group(1), m.group(2) or '', re.sub(r'<[^>]+>|\s+', '', m.group(3))
        t = ti or inner
        if re.search(r'复试(成绩|名单)公示', t) and '2026' in t and '推免' not in t:
            out.append((au, t))
    return out

found = json.load(open('原始件/武汉工程大学/fushi_links.json', encoding='utf-8'))
for cname, (sub, lp, stem) in HOSTS.items():
    got = []
    urls = [f'https://{sub}.wit.edu.cn/{lp}'] + [f'https://{sub}.wit.edu.cn/{stem}/{i}.htm' for i in range(20, 0, -1)]
    for u in urls:
        try:
            h = fetch(u, retries=0, timeout=12).decode('utf-8', 'ignore')
        except Exception:
            continue
        if len(h) < 3000 or '404' in h[:500]:
            continue
        got += links_from(h)
        ids = [int(x) for x in re.findall(r'info/\d+/(\d+)\.htm', h)]
        if ids and min(ids) < 55000:
            break  # 已越过 2026-03
    seen = set(); ded = []
    for au, t in got:
        if au.startswith('/'):
            au = f'https://{sub}.wit.edu.cn{au}'
        elif not au.startswith('http'):
            au = f'https://{sub}.wit.edu.cn/{lp}'.rsplit('/', 1)[0] + '/' + au
        if au not in seen:
            seen.add(au); ded.append((au, t))
    found[cname] = ded
    print(f'--- {cname} ({sub}): {len(ded)}')
    for au, t in ded[:14]:
        print('   ', au[:110], '|', t[:42])

json.dump(found, open('原始件/武汉工程大学/fushi_links.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
