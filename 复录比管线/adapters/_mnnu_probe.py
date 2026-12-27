#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闽南师范大学各学院站点 2026 复试/拟录取/调剂页面清单重建。
对每个学院域名: 抓首页→栏目list页(前2页)→筛标题含(复试|拟录取|调剂|名单|结果)+硕士/研究生的文章。"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

DOMS = ['sjc', 'cs', 'bio', 'math', 'sxy', 'wxxy', 'mnwh', 'tyxy', 'marx',
        'zwx', 'dfl', 'yishu', 'his', 'law', 'hxxy', 'jkxy', 'wlxy', 'jyxy']
KEY = re.compile(r'(复试|拟录取|调剂|名单|结果|成绩|递补)')
GRAD = re.compile(r'(硕士|研究生)')
ART = re.compile(r'href="([^"]*info/\d+/\d+\.htm)"[^>]*(?:title="([^"]*)")?')

def get(url, **kw):
    try:
        return fetch(url, retries=0, timeout=10).decode('utf-8', 'ignore')
    except Exception:
        return None

def main():
    for dom in DOMS:
        base = f'https://{dom}.mnnu.edu.cn'
        home = get(base + '/')
        if home is None:
            print(f'== {dom}: 首页不可达'); continue
        cols = set(re.findall(r'href="([^"]*(?:list\.htm|/list\d*\.htm|[a-z]+\.htm))"', home))
        cols = {c for c in cols if 'info/' not in c}
        arts = {}
        # 首页直接的文章链接
        for u, t in ART.findall(home):
            arts[u] = t or ''
        for c in sorted(cols)[:14]:
            cu = c if c.startswith('http') else base + '/' + c.lstrip('/')
            h = get(cu)
            if h is None:
                continue
            for u, t in ART.findall(h):
                arts[u] = t or (re.sub(r'<[^>]+>', '', '') )
            # 文章标题常在链接文本而非title属性
            for m in re.finditer(r'href="([^"]*info/\d+/\d+\.htm)"[^>]*>([^<]{6,80})<', h):
                arts.setdefault(m.group(1), m.group(2).strip())
            # 翻页 /N.htm
            m2 = re.search(r'href="([^"]*?/)(\d+)\.htm"', h)
            if m2:
                h2 = get(m2.group(1) + '1.htm')
                if h2:
                    for u, t in ART.findall(h2):
                        arts.setdefault(u, t or '')
                    for m3 in re.finditer(r'href="([^"]*info/\d+/\d+\.htm)"[^>]*>([^<]{6,80})<', h2):
                        arts.setdefault(m3.group(1), m3.group(2).strip())
        hits = []
        for u, t in arts.items():
            if KEY.search(t) and ('2026' in t or '26' not in t):
                hits.append((u, t))
        print(f'== {dom}: 命中 {len(hits)}')
        for u, t in sorted(hits):
            print(f'   {u} | {t[:60]}')
        sys.stdout.flush()

if __name__ == '__main__':
    main()
