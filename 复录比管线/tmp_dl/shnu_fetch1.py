# -*- coding: utf-8 -*-
"""下载上师大各学院复试/拟录取页面与附件（第一批）。"""
import sys, re, time
sys.path.insert(0, '.')
from pipeline import fetch

RAW = '原始件/上海师范大学'
JOBS = [
    # (保存名, url)
    ('marx_fushi_ee25.html', 'https://marx.shnu.edu.cn/ee/25/c2465a847397/page.htm'),
    ('marx_luqu_ee90.html', 'https://marx.shnu.edu.cn/ee/90/c2465a847504/page.htm'),
    ('marx_luqu.pdf', 'https://marx.shnu.edu.cn/_upload/article/files/69/2b/7ad90ecd4c45a59e23cdd35730a7/77b94583-9aaa-47e7-bbd2-4b34b4cce6e5.pdf'),
    ('mathsc_list33008.html', 'https://mathsc.shnu.edu.cn/33008/list.htm'),
    ('mathsc_fushi.html', 'https://mathsc.shnu.edu.cn/ed/83/c33037a847235/page.htm'),
    ('fineart_kaochang.html', 'https://fineart.shnu.edu.cn/ed/b7/c1130a847287/page.htm'),
    ('fineart_luqu.html', 'https://fineart.shnu.edu.cn/ef/1d/c1130a847645/page.htm'),
    ('tiyu_banfa.html', 'https://tiyu.shnu.edu.cn/ed/65/c21209a847205/page.htm'),
    ('tiyu_luqu.pdf', 'https://tiyu.shnu.edu.cn/_upload/article/files/ba/1a/a364632642f48a01e6563f97040e/160e2b23-c727-432c-8604-5a49e33aabb2.pdf'),
    ('music_fushi.pdf', 'https://music.shnu.edu.cn/_upload/article/files/93/88/451760454f5185fe3c582fa9d9b7/53ddd757-4fcd-45a4-9263-b4d8b713a9b0.pdf'),
    ('music_luqu.pdf', 'https://music.shnu.edu.cn/_upload/article/files/63/51/c73f7c84486ca060229985fc9efa/45973c87-6338-4369-bb5f-ae65d9742411.pdf'),
    ('sfb_fushi.pdf', 'https://sfb.shnu.edu.cn/_upload/article/files/4b/bf/19f8cd9749a28db2d592767a6d88/d22052d0-1df8-4f6e-ab76-af1b0f33168f.pdf'),
    ('sfb_luqu2.pdf', 'https://sfb.shnu.edu.cn/_upload/article/files/37/ec/fe8ccdd14a04a85bbebd2bb9cac0/053a9a21-146b-449e-b86e-e827f148faf4.pdf'),
    ('sfb_luqu3_kuaiji.pdf', 'https://sfb.shnu.edu.cn/_upload/article/files/2d/52/981d23504be5bd0eb14934560fea/c37e0646-b3ed-40f5-8e2d-e24e50a3c17b.pdf'),
    ('ec_luqu.pdf', 'https://ec.shnu.edu.cn/_upload/article/files/06/8a/837f868a49f0abcf23d34ef3d7f7/d930f4ca-da6f-4725-9b8d-73b5a31252f4.pdf'),
    ('fazheng_luqu1.pdf', 'https://fazheng.shnu.edu.cn/_upload/article/files/a2/a0/c29c96d740c7af34e656a6d72bd7/3b8c5e73-5494-4b86-a176-765c575e1861.pdf'),
]
for name, url in JOBS:
    try:
        b = fetch(url)
        open(f'{RAW}/{name}', 'wb').write(b)
        print(name, len(b), b[:4])
    except Exception as e:
        print(name, 'ERR', str(e)[:80])
    time.sleep(0.3)
