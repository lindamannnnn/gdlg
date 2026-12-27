# -*- coding: utf-8 -*-
"""华中师范大学 phase3: 10 个学院复试名单附件(分散在各学院域名), 逐个建会话取验证码图。
验证码图存 captcha/fNN.jpg, cookie 存 captcha/fNN.cookies, 任务清单 captcha/tasks2.json。
"""
import sys, os, json, http.cookiejar, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import UA, CTX

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAP = os.path.join(BASE, '原始件', '华中师范大学', 'captcha')
os.makedirs(CAP, exist_ok=True)

TASKS = [
    ('复试_001马克思主义学院.pdf', 'marx.ccnu.edu.cn',
     'owner=1210031921&wbfileid=FEEFC9CB1DAFAC83978556EA565ECFAE'),
    ('复试_002经济与工商管理学院.pdf', 'econ.ccnu.edu.cn',
     'owner=1220409658&wbfileid=4DFF7989173B716DA983F5EC46FB7E26'),
    ('复试_003政治与国际关系学院.pdf', 'politics.ccnu.edu.cn',
     'owner=1220956419&wbfileid=0AA8612663ABACFBFB20F9EA1302D4F7'),
    ('复试_004教育学院.pdf', 'edu.ccnu.edu.cn',
     'owner=2055128960&wbfileid=F340EB8C3C3CFF6A387A92C3A0F3E715'),
    ('复试_007文学院.pdf', 'chinese.ccnu.edu.cn',
     'owner=1920438193&wbfileid=F39065529F9241E0782D082CBAF1F85F'),
    ('复试_009历史文化学院.pdf', 'history.ccnu.edu.cn',
     'owner=1951048208&wbfileid=5135A5D9B77246F2374F1651EAECAC0C'),
    ('复试_010外国语学院.pdf', 'sfl.ccnu.edu.cn',
     'owner=1226396707&wbfileid=3DC66B978759DEEFBDEB465880B93D89'),
    ('复试_011数学与统计学学院.pdf', 'maths.ccnu.edu.cn',
     'owner=1200121671&wbfileid=8E251B9A1EB78D168F05175DD86E8612'),
    ('复试_012物理科学与技术学院.pdf', 'phy.ccnu.edu.cn',
     'owner=2059031725&wbfileid=62EE1B16582126EEAC85B37F3AAAA351'),
    ('复试_015生命科学学院.pdf', 'sky.ccnu.edu.cn',
     'owner=1338925969&wbfileid=A2FCF52173A2778B9874CBDB737A2C7C'),
]

tasks = []
for name, dom, qs in TASKS:
    tasks.append({'name': name, 'domain': dom,
                  'url': f'https://{dom}/system/_content/download.jsp?urltype=news.DownloadAttachUrl&{qs}'})
json.dump(tasks, open(os.path.join(CAP, 'tasks2.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

for i, it in enumerate(tasks):
    jpg = os.path.join(CAP, f'f{i:02d}.jpg')
    ckf = os.path.join(CAP, f'f{i:02d}.cookies')
    if os.path.exists(jpg) and os.path.exists(ckf):
        continue
    cj = http.cookiejar.MozillaCookieJar(ckf)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj),
                                     urllib.request.HTTPSHandler(context=CTX))
    def g(u):
        return op.open(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=30).read()
    try:
        g(it['url'])  # 触发验证码会话
        img = g(f"https://{it['domain']}/system/resource/js/filedownload/createimage.jsp?randnum=12345")
        if img[:2] != b'\xff\xd8':
            print('not jpeg', i, it['name'], img[:60])
            continue
        open(jpg, 'wb').write(img)
        cj.save(ignore_discard=True, ignore_expires=True)
        print('captcha', i, it['name'], len(img))
    except Exception as e:
        print('FAIL', i, it['name'], e)
print('DONE')
