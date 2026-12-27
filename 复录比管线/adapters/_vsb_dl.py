#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""VSB 附件验证码下载助手（Q组自用）。
用法:
  python adapters/_vsb_dl.py prep <download.jsp URL> <tag>   -> 存验证码图 /tmp/vsb_<tag>.jpg + cookie
  python adapters/_vsb_dl.py get  <download.jsp URL> <tag> <code> <out相对路径>
"""
import sys, os, time, ssl, urllib.request, http.cookiejar

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'

def _ctx():
    c = ssl.create_default_context(); c.check_hostname = False; c.verify_mode = ssl.CERT_NONE
    return c

def _opener(tag):
    cj = http.cookiejar.MozillaCookieJar(f'/tmp/vsb_{tag}.cookies')
    if os.path.exists(f'/tmp/vsb_{tag}.cookies'):
        cj.load(ignore_discard=True, ignore_expires=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=_ctx()))
    op.addheaders = [('User-Agent', UA)]
    return op, cj

def prep(url, tag):
    op, cj = _opener(tag)
    host = urllib.parse.urlsplit(url)
    cap = f'{host.scheme}://{host.netloc}/system/resource/js/filedownload/createimage.jsp?randnum={int(time.time()*1000)}'
    img = op.open(cap, timeout=30).read()
    p = f'/tmp/vsb_{tag}.jpg'
    open(p, 'wb').write(img)
    cj.save(ignore_discard=True, ignore_expires=True)
    print('captcha saved:', p, len(img))

def get(url, tag, code, out):
    op, cj = _opener(tag)
    sep = '&' if '?' in url else '?'
    d = op.open(url + sep + 'codeValue=' + code, timeout=60).read()
    print(d[:10], len(d))
    assert d[:4] == b'%PDF' or d[:2] == b'PK' or d[:4] == b'\xd0\xcf\x11\xe0', 'not a file (captcha wrong?)'
    path = out if os.path.isabs(out) else os.path.join(BASE, out)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    open(path, 'wb').write(d)
    print('saved:', path)

import urllib.parse
if __name__ == '__main__':
    cmd = sys.argv[1]
    if cmd == 'prep':
        prep(sys.argv[2], sys.argv[3])
    else:
        get(sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5])
