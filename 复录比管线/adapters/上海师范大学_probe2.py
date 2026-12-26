# -*- coding: utf-8 -*-
"""SHNU 定向栏目探针: 已识别栏目深翻页, 找2026年3-4月复试名单/结果/拟录取文章"""
import sys, os, re
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

COLS = {
    '外国语学院': ['https://waiyu.shnu.edu.cn/34553/list.htm',
                 'https://waiyu.shnu.edu.cn/34532/list.htm',
                 'https://waiyu.shnu.edu.cn/34558/list.htm'],
    '哲学与法政学院': ['https://fazheng.shnu.edu.cn/34177/list.htm',
                     'https://fazheng.shnu.edu.cn/34138/list.htm'],
    '数理学院': ['https://mathsc.shnu.edu.cn/33000/list.htm'],
    '心理学院': ['https://psy.shnu.edu.cn/30433/list.htm'],
    '对外汉语学院': ['https://iccs.shnu.edu.cn/30905/list.htm'],
    '环境与地理科学学院': ['https://segs.shnu.edu.cn/27183/list.htm'],
    '信息与机电工程学院': ['https://xxjd.shnu.edu.cn/27076/list.htm',
                         'https://xxjd.shnu.edu.cn/27266/list.htm'],
    '建筑工程学院': ['https://jiangong.shnu.edu.cn/26807/list.htm',
                   'https://jiangong.shnu.edu.cn/1001/list.htm'],
    '化学与材料科学学院': ['https://ccms.shnu.edu.cn/3555/list.htm',
                       'https://ccms.shnu.edu.cn/14429/list.htm'],
    '学前教育学院': ['https://ecec.shnu.edu.cn/29601/list.htm',
                   'https://ecec.shnu.edu.cn/29641/list.htm'],
    '马克思主义学院': ['https://marx.shnu.edu.cn/2448/list.htm'],
    '生命科学学院': ['https://cls.shnu.edu.cn/33517/list.htm',
                   'https://cls.shnu.edu.cn/33518/list.htm',
                   'https://cls.shnu.edu.cn/33519/list.htm',
                   'https://cls.shnu.edu.cn/33520/list.htm',
                   'https://cls.shnu.edu.cn/33521/list.htm'],
    '体育学院': ['https://tiyu.shnu.edu.cn/zsxx/list.htm',
               'https://tiyu.shnu.edu.cn/16468/list.htm'],
    '退役军人学院': ['https://tyjr.shnu.edu.cn/tzgg/list.htm',
                   'https://tyjr.shnu.edu.cn/yjszs/list.htm'],
    '影视传媒学院': ['https://xiejin.shnu.edu.cn/main.htm'],
    '教育学院': ['https://ec.shnu.edu.cn/6078/list.htm'],
    '美术学院': ['https://fineart.shnu.edu.cn/1130/list.htm',
               'https://fineart.shnu.edu.cn/1131/list.htm'],
    '商学院': ['https://sfb.shnu.edu.cn/23300/list.htm',
             'https://sfb.shnu.edu.cn/main.htm'],
}
KW = re.compile(r'(复试名单|复试结果|拟录取|待录取|录取名单|进入复试)')
BAD = re.compile(r'(博士|调剂|夏令营|本科|创新论坛|转专业|留学生|港澳台|推免)')
ART1 = re.compile(r"<a href='(/[a-zA-Z0-9/]+/c\d+a\d+/page\.htm)'[^>]*title='([^']+)'")
ART2 = re.compile(r'<a href="(/[a-zA-Z0-9/]+/c\d+a\d+/page\.htm)"[^>]*title="([^"]+)"')
ART3 = re.compile(r'<a href="(/info/\d+/\d+\.htm)"[^>]*>([^<]{4,120})<')
DATE = re.compile(r'(20\d{2})-(\d{1,2})-(\d{1,2})')


def get(u):
    return fetch(u).decode('utf-8', 'ignore')


def arts_of(h, base):
    for pat in (ART1, ART2):
        for m in pat.finditer(h):
            yield base + m.group(1), re.sub(r'\s+', '', m.group(2))
    for m in ART3.finditer(h):
        yield base + m.group(1), re.sub(r'\s+', '', m.group(2))


def probe(name, col):
    base = re.match(r'(https?://[^/]+)', col).group(1)
    out = []
    for n in range(1, 9):
        u = col if n == 1 else col.replace('list.htm', f'list{n}.htm')
        try:
            h = get(u)
        except Exception:
            break
        for u2, t in arts_of(h, base):
            if '2026' in t and KW.search(t) and not BAD.search(t):
                out.append(f'[{name}] {u2} | {t}')
        ys = [(int(y), int(m)) for y, m, d in DATE.findall(h)]
        if ys and min(ys) < (2026, 2):
            break
    return out


tasks = [(n, c) for n, cs in COLS.items() for c in cs]
with ThreadPoolExecutor(max_workers=10) as ex:
    for res in ex.map(lambda t: probe(*t), tasks):
        for line in res:
            print(line, flush=True)
