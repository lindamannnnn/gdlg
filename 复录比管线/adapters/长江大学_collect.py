#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学 collect：从各学院首页找通知列表页，抓 2026 复试名单/复试成绩结果/拟录取 文章页存原始件。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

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

KW_LIST = ('通知', '公告', '招生', '研究生', '复试', '学生工作', '人才培养')
KW_ART = ('复试', '拟录取', '调剂')

def get(u, referer=None):
    return fetch(u, referer=referer, retries=0, timeout=20).decode('utf-8', 'ignore')

def links(html, base):
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', html):
        u, t = m.group(1), re.sub(r'<[^>]+>|\s+|&#\d+;', '', m.group(2))
        if not t:
            t = ''
        title = re.search(r'title="([^"]+)"', m.group(0))
        if title:
            t = title.group(1)
        if u.startswith('/'):
            u = base + u
        elif u.startswith('../'):
            u = base + '/' + u.lstrip('./').replace('../', '')
        elif not u.startswith(('http', '#', 'javascript')):
            u = base + '/' + u
        out.append((u, t))
    return out

result = {}
for cname, sub in SUBS.items():
    base = None
    for scheme in ('https', 'http'):
        try:
            home = get(f'{scheme}://{sub}.yangtzeu.edu.cn/')
            base = f'{scheme}://{sub}.yangtzeu.edu.cn'
            break
        except Exception:
            continue
    if not base:
        print(f'{cname}: HOME FAIL')
        continue
    # 列表页候选：首页里含关键词的栏目链接（htm 且非 /info/ 文章页）
    listpages = []
    for u, t in links(home, base):
        if base not in u:
            continue
        if '/info/' in u or re.search(r'/\d+\.html?$', u):
            continue
        if u.lower().endswith(('.htm', '.html')) and any(k in (t + u) for k in KW_LIST):
            listpages.append(u)
    listpages = list(dict.fromkeys(listpages))[:6]
    arts = []
    for lp in listpages:
        try:
            h0 = get(lp)
        except Exception:
            continue
        # 文章链接 /info/xxxx/yyyy.htm，标题含2026+关键词
        for u, t in links(h0, base):
            if '/info/' not in u:
                continue
            t2 = t.replace(' ', '')
            if '2026' not in t2 or not any(k in t2 for k in KW_ART):
                continue
            if any(k in t2 for k in ('推免', '免试', '博士', '本科', '夏令营', '本硕博')):
                continue
            if any(k in t2 for k in ('名单', '成绩', '结果', '拟录取')):
                arts.append((u, t2))
        # VSB 翻页：listN.htm / N.htm
        stem = lp.rsplit('.', 1)[0]
        for n in (2, 3, 4):
            for cand_lp in (f'{stem}/{n}.htm', f'{stem}{n}.htm'):
                try:
                    hN = get(cand_lp)
                except Exception:
                    continue
                if len(hN) < 2000:
                    continue
                for u, t in links(hN, base):
                    if '/info/' not in u:
                        continue
                    t2 = t.replace(' ', '')
                    if '2026' not in t2 or not any(k in t2 for k in KW_ART):
                        continue
                    if any(k in t2 for k in ('推免', '免试', '博士', '本科', '夏令营', '本硕博')):
                        continue
                    if any(k in t2 for k in ('名单', '成绩', '结果', '拟录取')):
                        arts.append((u, t2))
    seen, out = set(), []
    for u, t in arts:
        u = u.replace('/../', '/')
        if u not in seen:
            seen.add(u)
            out.append((u, t))
    result[cname] = out
    print(f'{cname}: {len(out)} articles')
    for u, t in out:
        print('   ', u, '|', t[:50])

json.dump(result, open(os.path.join('原始件', '长江大学', '学院文章清单.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)

# 下载文章页
for cname, arts in result.items():
    for i, (u, t) in enumerate(arts):
        fn = f'{cname}_{i:02d}.html'
        p = os.path.join('原始件', '长江大学', fn)
        if os.path.exists(p):
            continue
        try:
            h = get(u)
            save_raw('长江大学', fn, h)
            with open(p + '.url', 'w', encoding='utf-8') as f:
                f.write(u + '\n' + t)
        except Exception as e:
            print(f'  DL FAIL {u}: {e}')
print('DONE')
