# -*- coding: utf-8 -*-
"""北华大学验证码下载 step1: python _bh_step1.py <download.jsp完整URL> <保存文件名>
建会话→请求附件→拿到验证码图存 原始件/北华大学/_captcha_<key>.jpg→输出 key。
step2: python _bh_step2.py <key> <4位验证码>"""
import sys, os, re, json, urllib.request, http.cookiejar, ssl

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '北华大学')
os.makedirs(RAW, exist_ok=True)
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0 Safari/537.36'


def make_opener():
    cj = http.cookiejar.MozillaCookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    op.addheaders = [('User-Agent', UA)]
    return op, cj


def main():
    url, fname, key = sys.argv[1], sys.argv[2], sys.argv[3]
    op, cj = make_opener()
    r = op.open(url, timeout=40)
    data = r.read()
    if data[:4] == b'%PDF' or data[:2] == b'PK' or data[:8].startswith(b'\xd0\xcf\x11\xe0'):
        with open(os.path.join(RAW, fname), 'wb') as f:
            f.write(data)
        print('NO_CAPTCHA_OK', fname, len(data))
        return
    # 验证码: 取图
    from urllib.parse import urlparse
    p = urlparse(url)
    img_url = f'{p.scheme}://{p.netloc}/system/resource/js/filedownload/createimage.jsp?randnum=1'
    img = op.open(img_url, timeout=30).read()
    with open(os.path.join(RAW, f'_captcha_{key}.jpg'), 'wb') as f:
        f.write(img)
    cj.save(os.path.join(RAW, f'_session_{key}.txt'), ignore_discard=True, ignore_expires=True)
    with open(os.path.join(RAW, f'_pending_{key}.json'), 'w', encoding='utf-8') as f:
        json.dump({'url': url, 'fname': fname}, f, ensure_ascii=False)
    print('CAPTCHA_SAVED', key)


if __name__ == '__main__':
    main()
