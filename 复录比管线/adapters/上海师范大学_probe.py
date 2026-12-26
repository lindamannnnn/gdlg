# -*- coding: utf-8 -*-
"""SHNU 学院子站探针v3: 兼容单引号href/title属性的VSB列表页"""
import sys, os, re
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '上海师范大学'
SITES = {
    '人文学院': 'https://renwen.shnu.edu.cn',
    '哲学与法政学院': 'https://fazheng.shnu.edu.cn',
    '外国语学院': 'https://waiyu.shnu.edu.cn',
    '教育学院': 'https://ec.shnu.edu.cn',
    '音乐学院': 'https://music.shnu.edu.cn',
    '商学院': 'https://sfb.shnu.edu.cn',
    '美术学院': 'https://fineart.shnu.edu.cn',
    '数理学院': 'https://mathsc.shnu.edu.cn',
    '生命科学学院': 'https://cls.shnu.edu.cn',
    '旅游学院': 'https://sit.shnu.edu.cn',
    '体育学院': 'https://tiyu.shnu.edu.cn',
    '信息与机电工程学院': 'https://xxjd.shnu.edu.cn',
    '建筑工程学院': 'https://jiangong.shnu.edu.cn',
    '化学与材料科学学院': 'https://ccms.shnu.edu.cn',
    '环境与地理科学学院': 'https://segs.shnu.edu.cn',
    '心理学院': 'https://psy.shnu.edu.cn',
    '学前教育学院': 'https://ecec.shnu.edu.cn',
    '对外汉语学院': 'https://iccs.shnu.edu.cn',
    '影视传媒学院': 'https://yscm.shnu.edu.cn',
    '马克思主义学院': 'https://marx.shnu.edu.cn',
    '退役军人学院': 'https://tyjr.shnu.edu.cn',
}
KW = re.compile(r'(复试名单|复试结果|拟录取|待录取|录取名单|复试分数线|复试工作安排)')
BAD = re.compile(r'(博士|调剂|夏令营|本科|创新论坛|转专业|留学生|港澳台|推免(?!.*一志愿))')
ART1 = re.compile(r"<a href='(/[a-zA-Z0-9/]+/c\d+a\d+/page\.htm)'[^>]*title='([^']+)'")
ART2 = re.compile(r'<a href="(/[a-zA-Z0-9/]+/c\d+a\d+/page\.htm)"[^>]*title="([^"]+)"')
COL = re.compile(r"(?:href='(/[0-9]+/list\.htm)'[^>]*title='([^']+)'|href=\"(/[0-9]+/list\.htm)\"[^>]*>([^<]{2,20})<)")
DATE = re.compile(r'(20\d{2})-(\d{1,2})-(\d{1,2})')


def get(u):
    return fetch(u).decode('utf-8', 'ignore')


def arts_of(h, base):
    for pat in (ART1, ART2):
        for m in pat.finditer(h):
            yield base + m.group(1), re.sub(r'\s+', '', m.group(2))


def ok_title(t):
    return '2026' in t and KW.search(t) and not BAD.search(t)


def probe_site(name, base):
    try:
        h = get(base + '/')
    except Exception as e:
        return f'[{name}] HOME FAIL {e}'
    save_raw(SCHOOL, f'home_{base.split("//")[1].split(".")[0]}.html', h.encode())
    hits = [(u, t) for u, t in arts_of(h, base) if ok_title(t)]
    cols = []
    for m in COL.finditer(h):
        u = m.group(1) or m.group(3)
        t = m.group(2) or m.group(4) or ''
        if re.search(r'(通知|公告|招生|研究生|硕士|动态|培养|学生工作)', t):
            cols.append(base + u)
    cols = list(dict.fromkeys(cols))[:8]
    for col in cols:
        for n in range(1, 6):
            u = col if n == 1 else col.replace('list.htm', f'list{n}.htm')
            try:
                hp = get(u)
            except Exception:
                break
            for u2, t in arts_of(hp, base):
                if ok_title(t):
                    hits.append((u2, t))
            ys = [(int(y), int(m)) for y, m, d in DATE.findall(hp)]
            if ys and min(ys) < (2026, 2):
                break
    seen = set()
    out = []
    for u, t in hits:
        if u not in seen:
            seen.add(u)
            out.append(f'[{name}] {u} | {t}')
    return '\n'.join(out) if out else f'[{name}] (no hit)'


with ThreadPoolExecutor(max_workers=8) as ex:
    for res in ex.map(lambda kv: probe_site(*kv), SITES.items()):
        print(res, flush=True)
