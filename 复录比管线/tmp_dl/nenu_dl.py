# -*- coding: utf-8 -*-
"""东北师范大学 拟录取端批量下载：直链 + download.jsp(会话+Referer绕过验证码)"""
import urllib.request, http.cookiejar, re, os, json

OUT = '原始件/东北师范大学/luqu'
os.makedirs(OUT, exist_ok=True)
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}

# 直链 PDF
DIRECT = {
    'chinese': 'https://chinese.nenu.edu.cn/__local/3/53/22/6494D6D261F70DF57B123722E7D_82111517_E0CA.pdf',
    'fineart': 'https://fineart.nenu.edu.cn/__local/D/F7/DC/891E7CAC9CDE4C8FAF2F7C48C12_6154E9BD_1F2F2.pdf',
    'hjxy': 'https://hjxy.nenu.edu.cn/__local/0/65/61/BC4E6C19EEC7A030315038924C7_8D628ABA_147A8.pdf',
}
# 页面 -> 附件关键词(含) / 排除关键词
PAGES = {
    'math':    ('https://math.nenu.edu.cn/info/1010/13682.htm', ['拟录取'], []),
    'ist':     ('https://ist.nenu.edu.cn/info/1048/2181.htm', ['拟录取'], []),
    'pe':      ('https://pe.nenu.edu.cn/info/3728/6663.htm', ['拟录取', '公布表'], []),
    'sohac':   ('https://sohac.nenu.edu.cn/info/1011/4134.htm', ['拟录取'], []),
    'wy':      ('https://wy.nenu.edu.cn/info/1101/10876.htm', ['拟录取'], []),
    'psy':     ('https://psy.nenu.edu.cn/info/1077/7092.htm', ['拟录取'], []),
    'bs':      ('https://bs.nenu.edu.cn/info/1383/7873.htm', ['拟录取'], []),
    'music':   ('https://music.nenu.edu.cn/info/1104/7248.htm', ['拟录取'], ['细则']),
}

def dl_direct(k, url):
    fn = os.path.join(OUT, k + '.pdf')
    data = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read()
    open(fn, 'wb').write(data)
    print(k, len(data), 'PDF' if data[:4] == b'%PDF' else 'NOT-PDF!')

def dl_page(k, art, inc, exc):
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = list(UA.items())
    html = op.open(art, timeout=25).read().decode('utf-8', 'ignore')
    atts = re.findall(r'href="([^"]*(?:download\.jsp|__local)[^"]*)"[^>]*>([^<]*)', html)
    base = re.match(r'(https?://[^/]+)', art).group(1)
    picks = []
    for a, t in atts:
        t = t.strip()
        if any(i in t for i in inc) and not any(e in t for e in exc):
            picks.append((a, t))
    if not picks and atts:
        picks = [atts[0]]
    for j, (a, t) in enumerate(picks):
        url = a if a.startswith('http') else base + a
        suffix = '' if len(picks) == 1 else f'_{j}'
        fn = os.path.join(OUT, k + suffix + '.pdf')
        try:
            data = op.open(urllib.request.Request(url, headers={'Referer': art}), timeout=40).read()
            open(fn, 'wb').write(data)
            print(k + suffix, len(data), 'PDF' if data[:4] == b'%PDF' else 'NOT-PDF!', '|', t[:40])
        except Exception as e:
            print(k + suffix, 'ERR', repr(e)[:80])

for k, u in DIRECT.items():
    try:
        dl_direct(k, u)
    except Exception as e:
        print(k, 'ERR', repr(e)[:80])
for k, (art, inc, exc) in PAGES.items():
    try:
        dl_page(k, art, inc, exc)
    except Exception as e:
        print(k, 'ERR', repr(e)[:80])
