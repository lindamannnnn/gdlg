# -*- coding: utf-8 -*-
"""南京农业大学 侦察: 枚举研招网硕士最新通知列表,定位复试名单/拟录取附件"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '南京农业大学'

# 硕士最新通知列表分页
for pg in ['', '1', '2', '3']:
    url = f'https://zsgz.njau.edu.cn/zsxx/sszs/sszxtz/{pg}.htm' if pg else \
        'https://zsgz.njau.edu.cn/zsxx/sszs/sszxtz.htm'
    try:
        h = fetch(url).decode('utf-8', 'ignore')
    except Exception as e:
        print('LIST FAIL', url, e)
        continue
    save_raw(SCHOOL, f'list_{pg or "0"}.html', h.encode())
    for m in re.finditer(r'href="([^"]*info/\d+/\d+\.htm)"[^>]*>([^<]{4,80})<', h):
        t = re.sub(r'\s+', '', m.group(2))
        if any(k in t for k in ('2026', '复试', '拟录取', '名单')):
            print(pg or '0', m.group(1), '|', t)
