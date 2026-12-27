# -*- coding: utf-8 -*-
"""华中师范大学 phase2: 用识别好的验证码下载 28 个学院拟录取 PDF。"""
import sys, os, json, http.cookiejar, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import UA, CTX

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '华中师范大学')
CAP = os.path.join(RAW, 'captcha')

CODES = ['6228', '5503', '2267', '4653', '0123', '6497', '5289',
         '0809', '9316', '1605', '2969', '0070', '9141', '1360',
         '0399', '4232', '2755', '9608', '1684', '4376', '7800',
         '5871', '4268', '1069', '6953', '7556', '4430', '9698']

tasks = json.load(open(os.path.join(CAP, 'tasks.json'), encoding='utf-8'))
assert len(tasks) == len(CODES), (len(tasks), len(CODES))

ok, fail = 0, []
for i, (it, code) in enumerate(zip(tasks, CODES)):
    safe = it['name'].replace('.pdf', '').replace('/', '_')
    out = os.path.join(RAW, f'{safe}.pdf')
    if os.path.exists(out) and os.path.getsize(out) > 10000:
        ok += 1
        continue
    ckf = os.path.join(CAP, f'{i:02d}.cookies')
    cj = http.cookiejar.MozillaCookieJar(ckf)
    try:
        cj.load(ignore_discard=True, ignore_expires=True)
    except Exception as e:
        fail.append((i, it['name'], f'cookie {e}'))
        continue
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    url = it['url'] + '&codeValue=' + code
    try:
        d = op.open(urllib.request.Request(url, headers={
            'User-Agent': UA, 'Referer': it['url']}), timeout=60).read()
    except Exception as e:
        fail.append((i, it['name'], str(e)))
        continue
    if d[:4] == b'%PDF':
        open(out, 'wb').write(d)
        ok += 1
        print('OK', i, it['name'], len(d))
    else:
        fail.append((i, it['name'], d[:30]))
        print('BAD', i, it['name'], d[:30])
print('ok', ok, 'fail', len(fail))
for f in fail:
    print('FAIL', f)
