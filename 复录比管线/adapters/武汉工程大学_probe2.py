#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""WIT probe2：缺漏学院从首页找栏目，再抓复试成绩/名单公示链接。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

HOSTS = {
    '化工与制药学院': 'mep', '化学与环境工程学院': 'cee', '管理学院': 'cm',
    '法商学院(知识产权学院)': 'll', '艺术设计学院': 'ads',
    '机电工程学院': 'me', '材料科学与工程学院': 'mse',
    '光电信息与能源工程学院、数理学院': 'ss', '外语学院': 'fl',
}
found = json.load(open('原始件/武汉工程大学/fushi_links.json', encoding='utf-8'))
for cname, sub in HOSTS.items():
    try:
        h = fetch(f'https://{sub}.wit.edu.cn/', retries=0, timeout=15).decode('utf-8', 'ignore')
    except Exception as e:
        print(cname, 'HOME ERR', str(e)[:40]); continue
    cols = []
    for u, t in re.findall(r'href="([^"]+)"[^>]*>([^<]{2,12})</a>', h):
        if re.search(r'通知|公告|研究生|招生', t):
            if u.startswith('/'):
                u = f'https://{sub}.wit.edu.cn{u}'
            elif not u.startswith('http'):
                u = f'https://{sub}.wit.edu.cn/' + u
            cols.append((u, t.strip()))
    got = []
    for cu, ct in dict.fromkeys(cols):
        try:
            h2 = fetch(cu, retries=0, timeout=15).decode('utf-8', 'ignore')
        except Exception:
            continue
        save_raw('武汉工程大学', f'list_{sub}_{abs(hash(cu))%10000}.html', h2)
        for m in re.finditer(r'href="([^"]+)"[^>]*>([^<]{6,70})</a>', h2):
            au, t = m.group(1), m.group(2).strip()
            if re.search(r'复试(成绩|名单)公示', t) and '2026' in t:
                if au.startswith('/'):
                    au = f'https://{sub}.wit.edu.cn{au}'
                elif not au.startswith('http'):
                    au = cu.rsplit('/', 1)[0] + '/' + au
                got.append((au, t))
        if got:
            break
    # 去重
    seen = set(); ded = []
    for au, t in got:
        if au not in seen:
            seen.add(au); ded.append((au, t))
    found[cname] = ded
    print(f'--- {cname} ({sub}): {len(ded)}')
    for au, t in ded:
        print('   ', au[:115], '|', t[:40])

json.dump(found, open('原始件/武汉工程大学/fushi_links.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
