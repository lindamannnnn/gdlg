# -*- coding: utf-8 -*-
"""华中师范大学 phase4: 带 codeValue 下载 10 个学院复试名单 PDF。"""
import sys, os, json, http.cookiejar, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import UA, CTX, save_raw

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = os.path.join(BASE, '原始件', '华中师范大学', 'captcha')
CODES = ['9409', '2116', '6249', '4954', '9277', '1040', '1726', '1535', '1693', '9226']

tasks = json.load(open(os.path.join(CAP, 'tasks2.json'), encoding='utf-8'))
for i, it in enumerate(tasks):
    out = os.path.join(BASE, '原始件', '华中师范大学', it['name'])
    if os.path.exists(out):
        print('skip', it['name'])
        continue
    ckf = os.path.join(CAP, f'f{i:02d}.cookies')
    cj = http.cookiejar.MozillaCookieJar(ckf)
    cj.load(ignore_discard=True, ignore_expires=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    url = it['url'] + '&codeValue=' + CODES[i]
    try:
        d = op.open(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=60).read()
        if d[:4] != b'%PDF':
            print('NOT PDF', i, it['name'], len(d), d[:50])
            continue
        save_raw('华中师范大学', it['name'], d)
        print('OK', i, it['name'], len(d))
    except Exception as e:
        print('FAIL', i, it['name'], e)
print('DONE')
