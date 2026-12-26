# -*- coding: utf-8 -*-
"""扫描上师大各学院列表页，提取 2026 复试/拟录取公告 (title|date|href)。"""
import sys, re, time
sys.path.insert(0, '.')
from pipeline import fetch

LISTS = {
    '人文': ('https://renwen.shnu.edu.cn/30154/list{}.htm', 3),
    '商研招': ('https://sfb.shnu.edu.cn/sszs/list{}.htm', 3),
    '商录取': ('https://sfb.shnu.edu.cn/zslq/list{}.htm', 3),
    '哲法': ('https://fazheng.shnu.edu.cn/zsxx/list{}.htm', 3),
    '马克思': ('https://marx.shnu.edu.cn/2448/list{}.htm', 3),
    '体育': ('https://tiyu.shnu.edu.cn/zsxx/list{}.htm', 3),
    '数理': ('https://mathsc.shnu.edu.cn/33000/list{}.htm', 3),
    '建工': ('https://jiangong.shnu.edu.cn/zsxx/list{}.htm', 3),
    '生科': ('https://cls.shnu.edu.cn/33526/list{}.htm', 3),
    '环地': ('https://segs.shnu.edu.cn/zsxx/list{}.htm', 3),
    '化学': ('https://ccms.shnu.edu.cn/yjspy/list{}.htm', 3),
    '心理': ('https://psy.shnu.edu.cn/30433/list{}.htm', 3),
    '退役军人': ('https://tyjr.shnu.edu.cn/yjszs/list{}.htm', 3),
    '外国语': ('https://waiyu.shnu.edu.cn/27724/list{}.htm', 3),
    '美术': ('https://fineart.shnu.edu.cn/1130/list{}.htm', 3),
    '教育': ('https://ec.shnu.edu.cn/26078/list{}.htm', 3),
    '音乐': ('https://music.shnu.edu.cn/15075/list{}.htm', 3),
}
A = re.compile(r"<a[^>]+href=['\"]([^'\"]*page\.htm)['\"][^>]*>(.*?)</a>", re.S)
KW = re.compile(r'复试|拟录取|录取名单')
out = open('原始件/上海师范大学/college_announce.txt', 'w', encoding='utf-8')
for name, (pat, npages) in LISTS.items():
    for pg in range(1, npages + 1):
        u = pat.format('' if pg == 1 else str(pg))
        try:
            b = fetch(u)
        except Exception as e:
            print(name, pg, 'ERR', str(e)[:60])
            break
        t = b.decode('utf-8', errors='replace')
        hits = 0
        for m in A.finditer(t):
            h, inner = m.group(1), re.sub(r'<[^>]+>', '', m.group(2)).strip()
            if KW.search(inner) and '2026' in inner and len(inner) > 8:
                out.write(f'{name}|{inner}|{h}\n')
                hits += 1
        print(name, pg, 'hits', hits)
        time.sleep(0.3)
out.close()
