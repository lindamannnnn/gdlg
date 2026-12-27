#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学 probe4：对每学院试常见列表路径，收集 2026 复试名单/成绩结果页。"""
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

CAND_PATHS = ['yjsjy/zsxx.htm', 'zsjy/yjszs.htm', 'index/tzgg.htm', 'tzgg.htm',
              'sylm/tzgg.htm', 'yjszs.htm', 'zsxx.htm', 'yjsjy/yjszs.htm',
              'index/xyxw.htm', 'xygk/xyxw.htm']

def links(html, base):
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', html):
        u, t = m.group(1), re.sub(r'<[^>]+>|\s+|&#\d+;', ' ', m.group(2)).strip()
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
            fetch(f'{scheme}://{sub}.yangtzeu.edu.cn/', retries=0, timeout=20)
            base = f'{scheme}://{sub}.yangtzeu.edu.cn'
            break
        except Exception:
            continue
    if not base:
        print(f'--- {cname}({sub}) HOME FAIL')
        continue
    found = []
    for cp in CAND_PATHS:
        lp = f'{base}/{cp}'
        try:
            h0 = fetch(lp, retries=0, timeout=20).decode('utf-8', 'ignore')
        except Exception:
            continue
        if len(h0) < 3000:
            continue
        # 翻页
        ldir = lp.rsplit('/', 1)[0]
        nums = [int(x) for x in re.findall(r'/(\d+)\.htm', h0)]
        nums = sorted({n for n in nums if n < 60})
        pages = [lp] + [f'{ldir}/{n}.htm' for n in nums]
        hits = 0
        for pu in pages:
            try:
                h = h0 if pu == lp else fetch(pu, retries=0, timeout=20).decode('utf-8', 'ignore')
            except Exception:
                continue
            if '2026' not in h:
                continue
            for u, t in links(h, base):
                t2 = t.replace(' ', '')
                if '2026' not in t2:
                    continue
                if '推免' in t2 or '免试' in t2 or '博士' in t2 or '本科' in t2:
                    continue
                if ('复试' in t2 and ('名单' in t2 or '成绩' in t2 or '结果' in t2)) \
                   or ('拟录取' in t2 and '名单' in t2):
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
    for u, t in out[:14]:
        tag = '一志愿' if ('一志愿' in t or '第一批' in t or '第一轮' in t or '首批' in t) else \
              ('调剂' if ('调剂' in t or '第二批' in t or '第三批' in t or '第四批' in t or '第五批' in t) else '?')
        print(f'   [{tag}] {u} | {t[:46]}')
