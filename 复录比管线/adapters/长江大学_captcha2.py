#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学 附件验证码 phase2: 用 cookies+code 下载附件。"""
import sys, os, re, json, glob, http.cookiejar, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import UA, CTX, save_raw

RAW = os.path.join('原始件', '长江大学')
CAP = os.path.join(RAW, 'captcha')
tasks = json.load(open(os.path.join(CAP, 'tasks.json'), encoding='utf-8'))
codes = json.load(open(os.path.join(CAP, 'codes.json'), encoding='utf-8'))

for t in tasks:
    tid = t['id']
    code = codes.get(tid)
    if not code:
        print('NO CODE', tid)
        continue
    if glob.glob(os.path.join(RAW, tid + '.*')) and not glob.glob(os.path.join(RAW, tid + '.jpg')):
        continue
    ckf = os.path.join(CAP, tid + '.cookies')
    cj = http.cookiejar.MozillaCookieJar(ckf)
    cj.load(ignore_discard=True, ignore_expires=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    sep = '&' if '?' in t['url'] else '?'
    u = t['url'] + sep + 'codeValue=' + code
    try:
        data = op.open(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=60).read()
    except Exception as e:
        print('FAIL', tid, e)
        continue
    if data[:4] == b'%PDF':
        ext = '.pdf'
    elif data[:2] == b'PK':
        ext = '.xlsx'
    elif data[:4] == b'\xd0\xcf\x11\xe0':
        ext = '.xls'
    else:
        print('NOTFILE', tid, len(data), data[:60])
        continue
    save_raw('长江大学', tid + ext, data)
    print('OK', tid + ext, len(data))
print('DONE')
