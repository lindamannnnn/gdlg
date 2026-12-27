# -*- coding: utf-8 -*-
"""华中师范大学 phase1: 28 个学院拟录取 PDF 附件, 逐个建会话取验证码图。
附件名从公示页 HTML 中提取 (附件【xxx.pdf】)。
"""
import sys, os, re, json, http.cookiejar, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import UA, CTX

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '华中师范大学')
CAP = os.path.join(RAW, 'captcha')
os.makedirs(CAP, exist_ok=True)

PAGE = 'https://gs.ccnu.edu.cn/info/1028/6263.htm'
h = open(os.path.join(BASE, 'adapters', '_probe_ccnu_luqu.html'), encoding='utf-8', errors='ignore').read()

# 提取 附件【名称.pdf】+ 对应 href
items = []
for m in re.finditer(r'<a[^>]+href="(/system/_content/download\.jsp[^"]+)"[^>]*>\s*(?:附件【)?([^】<]{2,60}?)】?\s*</a>', h):
    url, name = m.group(1).replace('&amp;', '&'), m.group(2).strip()
    items.append({'name': name, 'url': 'https://gs.ccnu.edu.cn' + url})
# 退化: 按文本块匹配
if not items:
    links = re.findall(r'href="(/system/_content/download\.jsp[^"]*)"', h)
    names = re.findall(r'附件【([^】]+)】', h)
    for i, lk in enumerate(links):
        nm = names[i] if i < len(names) else f'att{i}'
        items.append({'name': nm, 'url': 'https://gs.ccnu.edu.cn' + lk.replace('&amp;', '&')})

# 去重
seen = set()
uniq = []
for it in items:
    if it['url'] in seen:
        continue
    seen.add(it['url'])
    uniq.append(it)
print('attachments:', len(uniq))
for it in uniq:
    print('  ', it['name'], it['url'][-40:])
json.dump(uniq, open(os.path.join(CAP, 'tasks.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

for i, it in enumerate(uniq):
    jpg = os.path.join(CAP, f'{i:02d}.jpg')
    ckf = os.path.join(CAP, f'{i:02d}.cookies')
    if os.path.exists(jpg) and os.path.exists(ckf):
        continue
    cj = http.cookiejar.MozillaCookieJar(ckf)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    def g(u):
        return op.open(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=30).read()
    try:
        g(it['url'])  # 触发验证码会话
        img = g('https://gs.ccnu.edu.cn/system/resource/js/filedownload/createimage.jsp?randnum=12345')
        if img[:2] != b'\xff\xd8':
            print('not jpeg', i, img[:40])
            continue
        open(jpg, 'wb').write(img)
        cj.save(ignore_discard=True, ignore_expires=True)
        print('captcha', i, len(img))
    except Exception as e:
        print('FAIL', i, it['name'], e)
print('DONE')
