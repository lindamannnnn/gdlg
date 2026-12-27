#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学 附件验证码 phase1: 逐附件建会话,存验证码图+cookies,拼 montage。"""
import sys, os, re, glob, json, http.cookiejar, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import UA, CTX

RAW = os.path.join('原始件', '长江大学')
CAP = os.path.join(RAW, 'captcha')
os.makedirs(CAP, exist_ok=True)

tasks = []  # (id, url, host)
for f in sorted(glob.glob(os.path.join(RAW, '*_*.html'))):
    base = os.path.basename(f)
    if base.startswith(('gs_', 'probe')):
        continue
    h = open(f, encoding='utf-8', errors='ignore').read()
    host = None
    if os.path.exists(f + '.url'):
        u0 = open(f + '.url', encoding='utf-8', errors='ignore').readline().strip()
        m = re.match(r'(https?://[^/]+)', u0)
        host = m.group(1) if m else None
    if not host:
        m = re.search(r'https?://[\w.]+yangtzeu\.edu\.cn', h)
        host = m.group(0) if m else None
    if not host:
        continue
    links = re.findall(r'(?:href|src)="([^"]*download\.jsp[^"]*)"', h, re.I)
    n = 0
    for lk in dict.fromkeys(links):
        lk = lk.replace('&amp;', '&')
        url = host + lk if lk.startswith('/') else lk
        stem = base[:-5]
        # 已有附件文件则跳过
        if glob.glob(os.path.join(RAW, f'{stem}_att{n}.*')):
            n += 1
            continue
        tasks.append({'id': f'{stem}_att{n}', 'url': url})
        n += 1

print('tasks', len(tasks))
json.dump(tasks, open(os.path.join(CAP, 'tasks.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

for t in tasks:
    jpg = os.path.join(CAP, t['id'] + '.jpg')
    ckf = os.path.join(CAP, t['id'] + '.cookies')
    if os.path.exists(jpg) and os.path.exists(ckf):
        continue
    cj = http.cookiejar.MozillaCookieJar(ckf)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    def g(u):
        return op.open(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=30).read()
    try:
        g(t['url'])
        img = g(re.sub(r'download\.jsp.*', 'resource/js/filedownload/createimage.jsp?randnum=12345',
                       t['url'].replace('/system/_content/', '/system/')))
        if not img[:2] == b'\xff\xd8':
            # createimage.jsp 路径基于站点根
            host = re.match(r'(https?://[^/]+)', t['url']).group(1)
            img = g(host + '/system/resource/js/filedownload/createimage.jsp?randnum=12345')
        open(jpg, 'wb').write(img)
        cj.save(ignore_discard=True, ignore_expires=True)
        print('captcha', t['id'], len(img))
    except Exception as e:
        print('FAIL', t['id'], e)

# 拼图: 8 张一版
from PIL import Image
imgs = sorted(glob.glob(os.path.join(CAP, '*.jpg')))
per, scale_w = 8, 180
for si in range(0, len(imgs), per):
    batch = imgs[si:si + per]
    ims = []
    for p in batch:
        im = Image.open(p).convert('RGB')
        w, hh = im.size
        im = im.resize((scale_w, int(hh * scale_w / w)))
        ims.append((os.path.basename(p), im))
    H = max(i.size[1] for _, i in ims) + 24
    sheet = Image.new('RGB', (scale_w * len(ims), H), 'white')
    from PIL import ImageDraw
    dr = ImageDraw.Draw(sheet)
    for k, (nm, im) in enumerate(ims):
        sheet.paste(im, (k * scale_w, 20))
        dr.text((k * scale_w + 4, 4), nm, fill='black')
    out = os.path.join(CAP, f'sheet_{si//per:02d}.png')
    sheet.save(out)
    print('sheet', out)
print('DONE')
