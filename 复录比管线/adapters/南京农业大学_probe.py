# -*- coding: utf-8 -*-
"""NJAU 定向栏目探针v4: 已识别栏目, 双分页样式, 找2026复试成绩/拟录取文章"""
import sys, os, re
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

COLS = {
    '农学院': ['rcpy/yjsjy.htm', 'xsgz/tzgg.htm'],
    '植物保护学院': ['jyjx/yjs.htm'],
    '园艺学院': ['rcpy/qrzyjs.htm'],
    '动物医学院': ['rcpy/yjsjy/zs.htm', 'xzzx/yjsgzxg.htm'],
    '动物科技学院': ['index/tzgg.htm', 'rcpy/yjspy.htm'],
    '草业学院': ['yjsjy/zsgz.htm', 'tzgg1/yjsjx.htm', 'xsgz1/tzgg.htm'],
    '资源与环境科学学院': ['yjsjy/zsgz.htm', 'djsz/tzgs.htm'],
    '生命科学学院': ['yjspy/yjszs.htm', 'yjspy.htm'],
    '理学院': ['rcpy/yjsrcpy/zyjs.htm'],
    '食品科学技术学院': ['tzgg.htm', 'index/tzgg.htm', 'xwzx/tzgg.htm'],
    '工学院': ['zsjy/yjszs.htm', 'rcpy/yjspy.htm'],
    '信息管理学院': ['rcpy/yjs.htm', 'zsjy1/yjs.htm'],
    '智慧农业学院': ['zsjy/yjszs.htm'],
    '经济管理学院': ['rcpy/yjspy.htm'],
    '公共管理学院': ['news/tzgg.htm', 'rcpy/yjs/tzgg.htm'],
    '人文与社会发展学院': ['yjspy/zsjz.htm', 'yjspy/xkdjs.htm'],
    '外国语学院': ['rcpy/yjsjy1/yjszs.htm'],
    '金融学院': ['tzgg2.htm', 'rcpy/ssspy.htm'],
    '马克思主义学院': ['zsjy/ssyjszs.htm', 'rcpy/yjsjy.htm'],
    '前沿交叉研究院': ['ywzl/tzgg.htm'],
}
BASES = {
    '农学院': 'http://nx.njau.edu.cn', '植物保护学院': 'http://plant.njau.edu.cn',
    '园艺学院': 'http://yyxy.njau.edu.cn', '动物医学院': 'http://cvm.njau.edu.cn',
    '动物科技学院': 'http://dky.njau.edu.cn', '草业学院': 'http://cyxy.njau.edu.cn',
    '资源与环境科学学院': 'http://re.njau.edu.cn', '生命科学学院': 'http://lfc.njau.edu.cn',
    '理学院': 'http://cos.njau.edu.cn', '食品科学技术学院': 'http://food.njau.edu.cn',
    '工学院': 'http://coe.njau.edu.cn', '信息管理学院': 'http://info.njau.edu.cn',
    '智慧农业学院': 'http://ai.njau.edu.cn', '经济管理学院': 'http://economy.njau.edu.cn',
    '公共管理学院': 'http://clm.njau.edu.cn', '人文与社会发展学院': 'http://xrw.njau.edu.cn',
    '外国语学院': 'http://foreign.njau.edu.cn', '金融学院': 'http://finance.njau.edu.cn',
    '马克思主义学院': 'http://szb.njau.edu.cn', '前沿交叉研究院': 'http://aais.njau.edu.cn',
}
KW = re.compile(r'(复试成绩|复试名单|拟录取|待录取|录取名单)')
BAD = re.compile(r'(博士|调剂|本科|推免|夏令营|奖学金|三好学|党支部|答辩|开题|中期|留学生|港澳台)')
ART = re.compile(r"""href=['"]((?:https?://[^/'"]+)?/info/\d+/\d+\.htm)['"](?:[^>]*title=['"]([^'"]{2,120})['"])?[^>]*>([^<]{0,120})""")
DATE = re.compile(r'(20\d{2})-(\d{1,2})-(\d{1,2})')


def get(u):
    return fetch(u).decode('utf-8', 'ignore')


def probe(name, colpath):
    base = BASES[name]
    col = f'{base}/{colpath}'
    out = []
    stop = False
    for n in range(1, 10):
        if stop:
            break
        urls = [col] if n == 1 else [col[:-4] + f'/{n}.htm', col[:-4] + f'{n}.htm']
        got = False
        for u in urls:
            try:
                h = get(u)
            except Exception:
                continue
            got = True
            for m in ART.finditer(h):
                u2 = m.group(1)
                t = re.sub(r'\s+', '', m.group(2) or m.group(3) or '')
                if '2026' in t and KW.search(t) and not BAD.search(t):
                    out.append(f'[{name}] {base + u2 if u2.startswith("/") else u2} | {t}')
            ys = [(int(y), int(mm)) for y, mm, d in DATE.findall(h)]
            if ys and min(ys) < (2026, 2):
                stop = True
            break
        if not got:
            break
    return out


tasks = [(n, c) for n, cs in COLS.items() for c in cs]
with ThreadPoolExecutor(max_workers=10) as ex:
    for res in ex.map(lambda t: probe(*t), tasks):
        for line in res:
            print(line, flush=True)
