#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学 probe2：翻页扫各学院通知公告，找一志愿复试名单页。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

SUBS = {
    '经济与管理学院': 'jjglxy', '石油工程学院': 'pec', '地球科学学院': 'dqkx',
    '农学院': 'nxy', '资源与环境学院': 'dqhx', '电子信息与电气工程学院': 'dxxy',
    '机械工程学院': 'jxgc', '计算机科学学院': 'jky', '教育与体育学院': 'jtxy',
    '医学部': 'med', '地球物理与石油资源学院': 'dqwl', '物理与光电工程学院': 'psat',
    '园艺园林学院': 'yl', '动物科学技术学院': 'dongke', '生命科学学院': 'sky',
    '城市建设学院': 'chengjian', '信息与数学学院': 'shuxue', '马克思主义学院': 'mks',
    '化学与环境工程学院': 'chem', '法学院': 'fxx', '人文与新媒体学院': 'zhongwen',
    '艺术学院': 'art', '外国语学院': 'fl', '会计硕士专业学位教育中心': 'mpacc',
}

def links(html, base):
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', html):
        u, t = m.group(1), re.sub(r'<[^>]+>|\s+', ' ', m.group(2)).strip()
        if u.startswith('/'):
            u = base + u
        elif not u.startswith(('http', '#', 'javascript')):
            u = base + '/' + u
        out.append((u, t))
    return out

for cname, sub in SUBS.items():
    for scheme in ('https', 'http'):
        base = f'{scheme}://{sub}.yangtzeu.edu.cn'
        try:
            home = fetch(base + '/', retries=0).decode('utf-8', 'ignore')
            break
        except Exception:
            base = None
    if not base:
        print(f'--- {cname}({sub}) HOME FAIL')
        continue
    # 找通知公告类列表页
    listpages = []
    for u, t in links(home, base):
        low = u.lower()
        if (('tzgg' in low or 'sylm' in low or 'notice' in low) and low.endswith('.htm')
                and not re.search(r'/\d+\.htm$', low)):
            listpages.append(u)
    found = []
    for lp in list(dict.fromkeys(listpages))[:3]:
        # 翻页：先确定总页数
        try:
            h0 = fetch(lp, retries=0).decode('utf-8', 'ignore')
        except Exception:
            continue
        nums = [int(x) for x in re.findall(re.escape(lp.rsplit('/', 1)[0]) + r'/(\d+)\.htm', h0)]
        nums = [n for n in nums if n < 60]
        maxp = max(nums) if nums else 0
        urls = [lp] + [lp.rsplit('/', 1)[0] + f'/{n}.htm' for n in range(1, maxp + 1)]
        for pu in urls:
            try:
                h = fetch(pu, retries=0).decode('utf-8', 'ignore')
            except Exception:
                continue
            # 日期锚点：3/4月才继续
            if '2026-03' not in h and '2026-04' not in h and '2026 年3' not in h:
                continue
            for u, t in links(h, base):
                t2 = t.replace(' ', '')
                if '2026' not in t2 and '26年' not in t2:
                    continue
                if '复试' in t2 and '名单' in t2:
                    found.append((u, t2))
                elif '拟录取' in t2 and '博士' not in t2:
                    found.append((u, t2))
        if found:
            break
    # 去重
    seen, out = set(), []
    for u, t in found:
        if u not in seen:
            seen.add(u)
            out.append((u, t))
    print(f'--- {cname}({sub})')
    for u, t in out[:14]:
        tag = '一志愿' if ('一志愿' in t or '第一批' in t or '第一轮' in t) else ('调剂' if '调剂' in t or '第二批' in t or '第三批' in t else '?')
        print(f'   [{tag}] {u} | {t[:48]}')
