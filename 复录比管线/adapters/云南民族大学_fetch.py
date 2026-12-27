#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云民大：抓学院栏目列表页 + 已知公示文章页 + 全部附件。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source, RAW_DIR

SCHOOL = '云南民族大学'
BASE = 'https://web.ymu.edu.cn'

LISTS = [  # (学院, 栏目list页)
    ('文学院', '/whycm/1411/list.htm'), ('文学院', '/whycm/1491/list.htm'),
    ('教育学院', '/jyxy/1042/list.htm'),
    ('社会学院', '/shxy/1461/list.htm'),
    ('马克思主义学院', '/mks/1301/list.htm'),
    ('法学院', '/fxy/1341/list.htm'),
    ('体育学院', '/tyxy/1043/list.htm'),
    ('政管学院', '/zzyggglxy/1802/list.htm'),
]
ARTS = [  # 已知文章页
    ('教育学院', '/jyxy/info/1042/6883.htm'),
    ('教育学院', '/jyxy/info/1042/6903.htm'),
    ('教育学院', '/jyxy/info/1042/6933.htm'),
    ('教育学院', '/jyxy/info/1042/6913.htm'),
    ('教育学院', '/jyxy/info/1042/6943.htm'),
    ('教育学院', '/jyxy/info/1042/7003.htm'),
    ('教育学院', '/jyxy/info/1042/7033.htm'),
    ('社会学院', '/shxy/info/1461/5671.htm'),
    ('马克思主义学院', '/mks/info/1301/6321.htm'),
    ('法学院', '/fxy/info/1341/17161.htm'),
    ('体育学院', '/tyxy/info/1043/7572.htm'),
    ('体育学院', '/tyxy/info/1043/7672.htm'),
    ('体育学院', '/tyxy/info/1043/7542.htm'),
    ('体育学院', '/tyxy/info/1043/7582.htm'),
    ('政管学院', '/zzyggglxy/info/1802/9622.htm'),
    ('文学院', '/whycm/info/1411/11302.htm'),
]
KEY = re.compile(r'2026.*(复试|拟录取)|(复试|拟录取).*2026')
ATT = re.compile(r'href="(/system/_content/download\.jsp\?[^"]*wbfileid=([0-9A-Fa-f]{32})[^"]*)"[^>]*>([\s\S]*?)</a>')


def get(u):
    return fetch(BASE + u if u.startswith('/') else u, timeout=30, retries=1).decode('utf-8', 'ignore')


def save(coll, tag, name, data):
    os.makedirs(os.path.join(RAW_DIR, SCHOOL, coll), exist_ok=True)
    return save_raw(SCHOOL, f'{coll}/{tag}_{name}', data)


def dl_atts(coll, tag, h):
    n = 0
    for m in ATT.finditer(h):
        path, wid, t = m.group(1), m.group(2), re.sub(r'<[^>]+>|\s+', '', m.group(3))
        ext = (re.search(r'\.(xlsx?|pdf|docx?)(?:\?|$)', t, re.I) or [None, 'bin'])[1]
        fn = f'{wid[:8]}_{re.sub(r"[^0-9A-Za-z一-鿿]", "_", t)[-60:]}.{ext}'
        try:
            b = fetch(BASE + path, timeout=60, retries=1)
            save(coll, tag, fn, b)
            n += 1
            print('   ATT', coll, t[:50], len(b))
        except Exception as e:
            print('   ATTFAIL', coll, t[:40], str(e)[:40])
    return n


def main():
    found_arts = []
    for coll, lp in LISTS:
        try:
            h = get(lp)
        except Exception as e:
            print('LISTFAIL', coll, lp, str(e)[:40]); continue
        save(coll, 'list', lp.strip('/').replace('/', '_'), h)
        for m in re.finditer(r'<a[^>]+href="([^"]*info/[^"]+)"[^>]*>([\s\S]*?)</a>', h):
            u, t = m.group(1), re.sub(r'<[^>]+>|\s+', '', m.group(2))
            if KEY.search(t):
                found_arts.append((coll, u, t))
                print('LISTART', coll, t[:50], u)
    for coll, ap in ARTS:
        try:
            h = get(ap)
        except Exception as e:
            print('ARTFAIL', coll, ap, str(e)[:40]); continue
        save(coll, 'art', ap.strip('/').replace('/', '_'), h)
        n = dl_atts(coll, 'att', h)
        print('ART', coll, ap, '->', n, 'atts')
    json.dump(found_arts, open(os.path.join(RAW_DIR, SCHOOL, '_list_articles.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
