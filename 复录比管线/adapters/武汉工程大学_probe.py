#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""武汉工程大学 probe：各学院子站找 2026 复试成绩公示/复试名单公示 文章链接。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

HOSTS = {
    '化工与制药学院': 'mep', '化学与环境工程学院': 'cee', '管理学院': 'cm',
    '法商学院(知识产权学院)': 'll', '体育部': 'pe', '艺术设计学院': 'ads',
    '电气信息学院': 'eie', '计算机科学与工程学院、人工智能学院': 'cs',
    '机电工程学院': 'me', '材料科学与工程学院': 'mse',
    '土木工程与建筑学院': 'cea', '马克思主义学院': 'mks',
    '光电信息与能源工程学院、数理学院': 'ss',
    '环境生态与生物工程学院': 'eebe', '外语学院': 'fl',
}
LISTPATHS = ['/tzgg.htm', '/index/tzgg.htm', '/news/tzgg.htm', '/index/gsgg.htm', '/yjspy.htm', '/xygk/tzgg.htm', '/tzgg/index.htm']

found = {}
for cname, sub in HOSTS.items():
    got = []
    for lp in LISTPATHS:
        u = f'https://{sub}.wit.edu.cn{lp}'
        try:
            h = fetch(u, retries=0, timeout=15).decode('utf-8', 'ignore')
        except Exception:
            continue
        if len(h) < 3000:
            continue
        save_raw('武汉工程大学', f'list_{sub}{lp.replace("/", "_")}.html', h)
        for m in re.finditer(r'href="([^"]+)"[^>]*>([^<]{6,70})</a>', h):
            au, t = m.group(1), m.group(2).strip()
            if re.search(r'复试(成绩|名单)公示', t) and '2026' in t:
                if au.startswith('/'):
                    au = f'https://{sub}.wit.edu.cn{au}'
                elif not au.startswith('http'):
                    au = u.rsplit('/', 1)[0] + '/' + au
                got.append((au, t))
        if got:
            break  # 该栏目列表够用
    found[cname] = got
    print(f'--- {cname} ({sub}): {len(got)}')
    for au, t in got:
        print('   ', au[:110], '|', t[:42])

json.dump(found, open('原始件/武汉工程大学/fushi_links.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
