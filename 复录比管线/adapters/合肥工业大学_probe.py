#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合肥工业大学 逐学院「一志愿拟录取名单公示 / 复试结果汇总表 / 复试名单」发现。
输入: 21 学院细则文章 URL（已知）。策略:
  1) 抓细则文章页 → 抽面包屑/栏目链接 (list.htm)
  2) 抓栏目列表页(含分页) → 关键词过滤 2026 拟录取/复试成绩/复试名单
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '合肥工业大学'
XIZE = {
 'ci':       'http://ci.hfut.edu.cn/info/1063/16362.htm',
 'civil':    'http://civil.hfut.edu.cn/2026/0325/c8480a317961/page.htm',
 'geoscience':'http://geoscience.hfut.edu.cn/info/1042/5902.htm',
 'hgxy':     'http://hgxy.hfut.edu.cn/2026/0324/c9386a317954/page.htm',
 'jjxy':     'http://jjxy.hfut.edu.cn/2026/0325/c9992a317968/page.htm',
 'jxxy':     'http://jxxy.hfut.edu.cn/info/1053/4770.htm',
 'jyxy':     'http://jyxy.hfut.edu.cn/info/1047/5435.htm',
 'maths':    'http://maths.hfut.edu.cn/info/1047/7360.htm',
 'mbampa':   'http://mbampa.hfut.edu.cn/info/1017/3921.htm',
 'mks':      'http://mks.hfut.edu.cn/2026/0325/c8870a317973/page.htm',
 'mse':      'http://mse.hfut.edu.cn/info/1046/7205.htm',
 'qjxy':     'http://qjxy.hfut.edu.cn/info/1092/7422.htm',
 'som':      'http://som.hfut.edu.cn/info/1004/8280.htm',
 'spysw':    'http://spysw.hfut.edu.cn/info/1093/5199.htm',
 'wdzxy':    'http://wdzxy.hfut.edu.cn/2026/0325/c5630a317967/page.htm',
 'wfxy':     'http://wfxy.hfut.edu.cn/info/1062/4319.htm',
 'wgyxy':    'http://wgyxy.hfut.edu.cn/2026/0324/c6444a317955/page.htm',
 'wlxy':     'http://wlxy.hfut.edu.cn/info/1047/3927.htm',
 'yqkx':     'http://yqkx.hfut.edu.cn/2026/0325/c13124a317959/page.htm',
 'ea':       'https://ea.hfut.edu.cn/info/1081/5097.htm',
 'eie':      'https://eie.hfut.edu.cn/info/1009/1941.htm',
}
KW = re.compile(r'拟录取|复试成绩|复试结果|复试名单|待录取')
BAD = re.compile(r'推免|博士|港澳台|专项计划名单|分数线|细则|方案|办法|日程|安排|须知|公示[期]?$')
LINK_RE = re.compile(r'<a\s[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', re.S)

def absurl(base, href):
    if href.startswith('http'):
        return href
    if href.startswith('//'):
        return 'http:' + href
    if href.startswith('/'):
        m = re.match(r'(https?://[^/]+)', base)
        return m.group(1) + href
    return base.rsplit('/', 1)[0] + '/' + href

found = {}
for sub, xzurl in XIZE.items():
    host = re.match(r'(https?://[^/]+)', xzurl).group(1)
    hits = {}
    # 1) 抓细则页 → 找栏目链接
    try:
        html = fetch(xzurl, timeout=25).decode('utf-8', 'ignore')
        save_raw(SCHOOL, f'xz_{sub}.html', html)
    except Exception as e:
        print(f'[{sub}] 细则页失败 {e}')
        continue
    chans = set()
    for m in LINK_RE.finditer(html):
        u = absurl(xzurl, m.group(1))
        if re.search(r'/(list|index)\.htm$', u) or re.search(r'/\d+/list\.htm', u):
            chans.add(u)
    # webplus: 从文章 URL 推栏目 /{tree}/list.htm
    m2 = re.search(r'/c(\d+)a\d+/page\.htm', xzurl)
    if m2:
        chans.add(f'{host}/{m2.group(1)}/list.htm')
    # 2) 抓栏目列表(前3页), 过滤
    for ch in list(chans)[:6]:
        for page in ['', '1', '2']:
            u = ch if not page else ch.replace('list.htm', f'list{page}.htm')
            try:
                h = fetch(u, timeout=20).decode('utf-8', 'ignore')
            except Exception:
                break
            for m in LINK_RE.finditer(h):
                href, t = m.group(1), re.sub(r'<[^>]+>|\s+', '', m.group(2))
                if len(t) < 6:
                    continue
                if KW.search(t) and not BAD.search(t) and ('2026' in t or '26' not in t):
                    hits[absurl(u, href)] = t
    if hits:
        found[sub] = sorted(hits.items())
        print(f'[{sub}] {len(found[sub])}')
        for u, t in found[sub][:10]:
            print('   ', u, '|', t[:46])
    else:
        print(f'[{sub}] 无命中 (chans={len(chans)})')

save_raw(SCHOOL, 'college_scan.json', json.dumps(found, ensure_ascii=False, indent=1))
print('DONE', list(found))
