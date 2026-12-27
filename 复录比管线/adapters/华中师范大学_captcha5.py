# -*- coding: utf-8 -*-
"""华中师范大学 phase5: 第二批 11 个学院复试名单附件取验证码图。
图存 captcha/gNN.jpg, cookie 存 captcha/gNN.cookies, 清单 captcha/tasks3.json。
"""
import sys, os, json, http.cookiejar, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import UA, CTX

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = os.path.join(BASE, '原始件', '华中师范大学', 'captcha')
os.makedirs(CAP, exist_ok=True)

TASKS = [
    ('复试_013化学学院.pdf', 'chem.ccnu.edu.cn',
     'owner=2130079224&wbfileid=8044911FD907A87195150AC275B3C213'),
    ('复试_016体育学院_一.pdf', 'ty.ccnu.edu.cn',
     'owner=1605914829&wbfileid=48449001461510C06FCC80AF10D7E33E'),
    ('复试_016体育学院_二.pdf', 'ty.ccnu.edu.cn',
     'owner=1605914829&wbfileid=9785BB3D8F5A5DA3776403DE47FCD8EE'),
    ('复试_018美术学院.pdf', 'art.ccnu.edu.cn',
     'owner=1243960438&wbfileid=0F55F2AE3F83F040AC8695B6D5047CD3'),
    ('复试_019信息管理学院.pdf', 'sim.ccnu.edu.cn',
     'owner=1223788902&wbfileid=F696340988D774FB9B4E02CA6818318D'),
    ('复试_021计算机学院.pdf', 'cs.ccnu.edu.cn',
     'owner=1830108542&wbfileid=7AA89DC7DFE1BEC2004B11B91CD8E1BD'),
    ('复试_022社会学院.pdf', 'shxy.ccnu.edu.cn',
     'owner=1220397521&wbfileid=CA98CB6DFC2C8B6B3B198B2773F0603B'),
    ('复试_024国家文化产业研究中心.pdf', 'nrcci.ccnu.edu.cn',
     'owner=1215448072&wbfileid=1BBF111C28F65114E03CB550695BD48F'),
    ('复试_030新闻传播学院.pdf', 'jc.ccnu.edu.cn',
     'owner=1932556098&wbfileid=1CC3147B941209DE0EC0521F02648A18'),
    ('复试_038教育大数据国家工程研究中心.pdf', 'nerc-ebd.ccnu.edu.cn',
     'owner=2114777577&wbfileid=91FB36765FD3F88B1812ECCDFBF5D29B'),
    ('复试_039人工智能教育学部.pdf', 'foaie.ccnu.edu.cn',
     'owner=1657548168&wbfileid=7078514B18A3940F1D05C2AE2A93AB15'),
]

tasks = [{'name': n, 'domain': d,
          'url': f'https://{d}/system/_content/download.jsp?urltype=news.DownloadAttachUrl&{q}'}
         for n, d, q in TASKS]
json.dump(tasks, open(os.path.join(CAP, 'tasks3.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

for i, it in enumerate(tasks):
    jpg = os.path.join(CAP, f'g{i:02d}.jpg')
    ckf = os.path.join(CAP, f'g{i:02d}.cookies')
    if os.path.exists(jpg) and os.path.exists(ckf):
        continue
    cj = http.cookiejar.MozillaCookieJar(ckf)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    def g(u):
        return op.open(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=30).read()
    try:
        g(it['url'])
        img = g(f"https://{it['domain']}/system/resource/js/filedownload/createimage.jsp?randnum=54321")
        if img[:2] != b'\xff\xd8':
            print('not jpeg', i, it['name'], img[:60])
            continue
        open(jpg, 'wb').write(img)
        cj.save(ignore_discard=True, ignore_expires=True)
        print('captcha', i, it['name'], len(img))
    except Exception as e:
        print('FAIL', i, it['name'], e)
print('DONE')
