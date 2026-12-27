# -*- coding: utf-8 -*-
"""北华大学验证码下载 step2: python _bh_step2.py <key> <4位验证码>"""
import sys, os, json, urllib.request, http.cookiejar, ssl

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '北华大学')
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36'


def main():
    key, code = sys.argv[1], sys.argv[2]
    cj = http.cookiejar.MozillaCookieJar(os.path.join(RAW, f'_session_{key}.txt'))
    cj.load(ignore_discard=True, ignore_expires=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    op.addheaders = [('User-Agent', UA)]
    with open(os.path.join(RAW, f'_pending_{key}.json'), encoding='utf-8') as f:
        pend = json.load(f)
    sep = '&' if '?' in pend['url'] else '?'
    url = pend['url'] + sep + 'codeValue=' + code
    data = op.open(url, timeout=60).read()
    ok = data[:4] == b'%PDF' or data[:2] == b'PK' or data[:8].startswith(b'\xd0\xcf\x11\xe0')
    if ok:
        with open(os.path.join(RAW, pend['fname']), 'wb') as f:
            f.write(data)
        print('OK', pend['fname'], len(data), data[:4])
    else:
        print('FAIL still captcha/error', len(data), data[:60])


if __name__ == '__main__':
    main()
