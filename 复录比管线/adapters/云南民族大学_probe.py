#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云民大：扫各学院首页/通知列表，找 2026 复试/拟录取公示文章页。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '云南民族大学'
BASE = 'https://web.ymu.edu.cn'
ABBR = ['whycm','zzyggglxy','jyxy','ynmzyjy','tyxy','sxyjsj','ysxy','sjxy','mztj',
        'fxy','mks','jjgl','wgy','hgxy','dqxx','shxy','lxy','yxy','zyxy','gxj']
KEY = re.compile(r'复试|拟录取')
Y26 = re.compile(r'2026|26年')

def norm(u, base):
    if u.startswith('//'): return 'https:' + u
    if u.startswith('/'): return BASE + u
    if not u.startswith('http'): return base.rsplit('/', 1)[0] + '/' + u
    return u

def scan(ab):
    found = []
    for path in [f'/{ab}/', f'/{ab}/index/tzgg.htm', f'/{ab}/index/xxgk.htm', f'/{ab}/index/yjszs.htm']:
        url = BASE + path
        try:
            h = fetch(url, timeout=20, retries=1).decode('utf-8', 'ignore')
        except Exception as e:
            print(' FAIL', url, str(e)[:40]); continue
        for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', h):
            u, t = m.group(1), re.sub(r'<[^>]+>|\s+', '', m.group(2))
            if KEY.search(t) and (Y26.search(t) or Y26.search(u)):
                u2 = norm(u, url)
                if (u2, t) not in found:
                    found.append((u2, t))
    return found

def main():
    out = {}
    for ab in ABBR:
        fs = scan(ab)
        if fs:
            out[ab] = fs
            for u, t in fs:
                print(ab, '|', t[:50], '|', u[:100])
    json.dump(out, open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
              '输出', SCHOOL, '_probe_articles.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)

if __name__ == '__main__':
    os.makedirs(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                '输出', SCHOOL), exist_ok=True)
    main()
