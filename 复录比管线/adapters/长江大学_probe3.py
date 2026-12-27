#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学 probe3：修正翻页 URL 重建，扫各学院通知栏目找 2026 复试名单页。"""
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
    base = None
    for scheme in ('https', 'http'):
        try:
            home = fetch(f'{scheme}://{sub}.yangtzeu.edu.cn/', retries=0).decode('utf-8', 'ignore')
            base = f'{scheme}://{sub}.yangtzeu.edu.cn'
            break
        except Exception:
            continue
    if not base:
        print(f'--- {cname}({sub}) HOME FAIL')
        continue
    # 候选列表页：本站、.htm 结尾、非文章页(无数字文件名)
    listpages = []
    for u, t in links(home, base):
        low = u.lower()
        if base in u and low.endswith('.htm') and '/info/' not in low \
           and not re.search(r'/\d+\.htm$', low) and 'content.jsp' not in low:
            listpages.append(u)
    found = []
    for lp in list(dict.fromkeys(listpages))[:8]:
        try:
            h0 = fetch(lp, retries=0).decode('utf-8', 'ignore')
        except Exception:
            continue
        # 翻页链接形如 xxx/N.htm
        prefix = lp[:-4]  # strip .htm
        nums = set()
        for m in re.finditer(r'href="((?:\.\./)*[\w/]+?)/(\d+)\.htm"', h0):
            nums.add((m.group(1), int(m.group(2))))
        page_urls = {lp}
        for pref, n in nums:
            if n < 80:
                page_urls.add(lp.rsplit('/', 1)[0] + '/' + pref.split('/')[-1] + f'/{n}.htm')
        # 修正：翻页通常是 <列表目录>/<N>.htm
        ldir = lp.rsplit('/', 1)[0]
        for _, n in nums:
            if n < 80:
                page_urls.add(f'{ldir}/{n}.htm')
        hits = 0
        for pu in sorted(page_urls):
            try:
                h = h0 if pu == lp else fetch(pu, retries=0).decode('utf-8', 'ignore')
            except Exception:
                continue
            if '2026-03' not in h and '2026-04' not in h:
                continue
            for u, t in links(h, base):
                t2 = t.replace(' ', '')
                if not ('2026' in t2 or '26年' in t2):
                    continue
                if ('复试' in t2 and '名单' in t2) or ('拟录取' in t2 and '博士' not in t2):
                    found.append((u, t2))
                    hits += 1
        if hits:
            break
    seen, out = set(), []
    for u, t in found:
        if u not in seen:
            seen.add(u)
            out.append((u, t))
    print(f'--- {cname}({sub})')
    for u, t in out[:12]:
        tag = '一志愿' if ('一志愿' in t or '第一批' in t or '第一轮' in t) else \
              ('调剂' if ('调剂' in t or '第二批' in t or '第三批' in t or '第四批' in t or '第五批' in t) else '?')
        print(f'   [{tag}] {u} | {t[:46]}')
