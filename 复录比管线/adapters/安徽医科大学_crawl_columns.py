#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安医大(10366)：对 fetch_manifest 中 list_articles=0 的单位补爬名单栏目页。
每个单位取 units[].links 里最后一个（栏目页），抓第1页+尝试分页，扫一志愿复试/拟录取文章。
"""
import sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, RAW_DIR

SCHOOL = '安徽医科大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(RAW_DIR, SCHOOL)
d = json.load(open(os.path.join(BASE, '输出', SCHOOL, 'fetch_manifest.json'), encoding='utf-8'))

WANT = re.compile(r'(复试名单|复试成绩|复试结果|一志愿.{0,8}拟录取|硕士.{0,10}拟录取|拟录取名单|拟录取公示)')
EXCL = re.compile(r'(调剂|推免|博士|细则|办法|方案|免试|递补|2027)')
A_RE = re.compile(r"<a\b([^>]{0,400})>(.*?)</a>", re.S | re.I)
HREF_RE = re.compile(r"href=['\"]([^'\"]+)['\"]", re.I)
TITLE_RE = re.compile(r"title=['\"]([^'\"]+)['\"]", re.I)
TAG_RE = re.compile(r'<[^>]+>')

from collections import Counter
have = Counter()
for m in d['manifest']:
    if m['kind'] == 'list_article':
        have[m['unit']] += 1

from urllib.parse import urlparse

def norm(u, base):
    if u.startswith('//'):
        return 'https:' + u
    if u.startswith('http'):
        return u
    p = urlparse(base)
    if u.startswith('/'):
        return f'{p.scheme}://{p.netloc}{u}'
    return base.rsplit('/', 1)[0] + '/' + u

found = {}
for u in d['units']:
    key = u['code'] + u['name']
    if have.get(key, 0) > 0:
        continue
    col = u['links'][-1]
    try:
        b = fetch(col, timeout=40, retries=2)
    except Exception as e:
        print(key, 'COL_FAIL', str(e)[:50], flush=True)
        continue
    h = b.decode('utf-8', 'ignore')
    save_raw(SCHOOL, f'{key}/col2_{re.sub(r"[^0-9A-Za-z]", "_", col)[-55:]}.html', b)
    n = 0
    for m in A_RE.finditer(h):
        attrs, inner = m.group(1), TAG_RE.sub('', m.group(2)).strip()
        hm = HREF_RE.search(attrs)
        if not hm:
            continue
        tm = TITLE_RE.search(attrs)
        t = (tm.group(1).strip() if tm else '') or inner
        if WANT.search(t) and not EXCL.search(t):
            au = norm(hm.group(1), col)
            found[au] = (key, t)
            n += 1
    print(key, 'col_hits=', n, flush=True)
    time.sleep(0.5)

json.dump(found, open(os.path.join(RAW, 'col2_found.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('TOTAL', len(found))
