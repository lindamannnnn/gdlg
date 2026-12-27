# -*- coding: utf-8 -*-
"""西南交通大学 2026 复录比推算 emit（迁移号 0162）
路线 c：复试端=各学院复试名单(PDF/xls 全文锚点计数,跨页天然免疫)，
录取端=全校拟录取名单 admit_rows.json（剔推免[备注含'推']、剔调剂[编号前5位!=10613]）。
聚合：学院级；公共管理学院按考生编号[6:10]专业段细分（名单为扫描件 OCR）。
红线：统考录取>复试 → 该组不产出、记 problems。
"""
import sys, re, os, json
from collections import Counter
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf
from pipeline import emit_migration, out_json

SCHOOL, CODE, MIG = '西南交通大学', '10613', 162
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)
CAND = re.compile(r'10613\d{10}')

# ---------- 录取端 ----------
admit = json.load(open(os.path.join(RAW, 'admit_rows.json'), encoding='utf-8'))
seen = set()
tk = []
for r in admit:
    if not r['cand'].startswith('10613') or '推' in r['beizhu']:
        continue
    if r['cand'] in seen:
        continue
    seen.add(r['cand'])
    tk.append(r)
admit_by_cname = Counter(r['cname'] for r in tk)
admit_gg = Counter(r['cand'][6:10] for r in tk if r['cname'] == '公共管理学院')

# ---------- 复试端 ----------
FUSHI = {
    '土木工程学院': ['att_土木工程学院_969D1B29.pdf'],
    '机械工程学院': ['att_机械工程学院_名单页_29932BBA.pdf'],
    '信息科学与技术学院': ['fushi_信息科学与技术学院.pdf'],
    '经济管理学院': ['att_经济管理学院_学硕_25E7BC3C.pdf', 'att_经济管理学院_专硕名单_C31B57F9.pdf'],
    'MBA中心(经济管理学院)': ['att_经济管理学院_MBA_551DB49E.pdf'],
    '交通运输与物流学院': ['att_交通运输与物流学院_1847D128.pdf'],
    '建筑学院': ['att_建筑学院_348D376A.pdf'],
    '生命科学与工程学院': ['att_生命科学与工程学院_9811658F.pdf'],
    '物理科学与技术学院': ['att_物理科学与技术学院_BABDC624.pdf'],
    '力学与航空航天学院': ['att_力学与航空航天学院_DC2DFEEA.pdf'],
    '外国语学院': ['att_外国语学院_8DE694DD.pdf'],
    '地球科学与工程学院': ['att_地球科学与工程学院_FE78CBB9.pdf'],
    '体育学院': ['att_体育学院_CD447F92.xls'],
    '人文学院': ['att_人文学院_FE25378F.pdf'],
    '轨道交通运载系统全国重点实验室': ['att_轨道交通运载系统全国重点实验室_5D85E5FA.pdf'],
    '心理研究与咨询中心': ['att_心理研究与咨询中心_D93FD31F.pdf'],
    '马克思主义学院': ['att_马克思主义学院_A0999680.pdf'],
    '医学院': ['att_医学院_FE915E1D.xls'],
    '唐山研究院': ['att_唐山研究院_BB1460EC.pdf'],
    '计算机与人工智能学院': ['fushi_计算机与人工智能学院.pdf'],
    '环境科学与工程学院': ['att_环境科学与工程学院_A6DA51EF.pdf'],
    '集成电路科学与工程学院': ['att_集成电路科学与工程学院_2528B669.pdf'],
    '智慧城市与交通学院': ['att_智慧城市与交通学院_FE093500.pdf'],
    '宜宾研究院': ['fushi_宜宾研究院.pdf'],
    '联合培养专项': ['att_机械工程学院_名单页_A31BA8BA.pdf', 'att_地球科学与工程学院_EE4E28AD.pdf',
                   'att_心理研究与咨询中心_59D66F85.pdf', 'fushi_计算机与人工智能学院_077.pdf'],
}

def cands_in_pdf(path):
    d = pymupdf.open(path)
    s = set()
    for i in range(len(d)):
        s.update(CAND.findall(d[i].get_text()))
    return s

def cands_in_xls(path):
    import xlrd
    wb = xlrd.open_workbook(path)
    s = set()
    for sh in wb.sheets():
        for r in range(sh.nrows):
            for c in range(sh.ncols):
                s.update(CAND.findall(str(sh.cell_value(r, c))))
    return s

fushi = {}
for cname, files in FUSHI.items():
    s = set()
    for f in files:
        p = os.path.join(RAW, f)
        if not os.path.exists(p):
            print('MISSING', f)
            continue
        s |= cands_in_pdf(p) if f.endswith('.pdf') else cands_in_xls(p)
    fushi[cname] = s
    print(f'{cname}: 复试 {len(s)} / 统考录取 {admit_by_cname.get(cname, 0)}')

# 公管扫描件 OCR（缓存）
gg_cands = json.load(open(os.path.join(RAW, 'gg_ocr_cands.json'), encoding='utf-8'))
gg_fushi = Counter(c[6:10] for c in gg_cands)
print('公管 fushi 分段:', dict(gg_fushi), ' admit 分段:', dict(admit_gg))

# ---------- 聚合 + 红线 ----------
problems = []
agg = {}

def add(key, f, a, label):
    if f == 0 or a == 0:
        problems.append(f'{label}: 复试{f}/统考录取{a}，端缺失不产出')
        return
    if a > f:
        problems.append(f'{label}: 统考录取{a}>复试{f}，复试端不全，组剔除')
        return
    agg[key] = {'fushi': f, 'luqu': a, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0, 'names': set()}

for cname, cands in sorted(fushi.items()):
    add((cname, '', '', ''), len(cands), admit_by_cname.get(cname, 0), cname)

for seg in sorted(set(gg_fushi) | set(admit_gg)):
    add(('公共管理学院', seg, '', ''), gg_fushi.get(seg, 0), admit_gg.get(seg, 0),
        f'公共管理学院[{seg}段]')
problems.append('公共管理学院1252(MPA)段: 复试名单未获得(官网仅见扫描件学硕名单)，'
                f'统考录取{admit_gg.get("1252", 0)}人不产出')

for cname in ['电气工程学院', '材料科学与工程学院', '数学学院', '设计艺术学院', '化学学院',
              '超高速真空管道磁浮交通研究中心']:
    problems.append(f'{cname}: 复试名单未获得(官网未发布/已撤下)，'
                    f'统考录取{admit_by_cname.get(cname, 0)}人不产出')

out_json(SCHOOL, {'agg': {str(k): {kk: (vv if kk != "names" else None) for kk, vv in v.items()}
                            for k, v in agg.items()},
                  'problems': problems}, name='聚合.json')

source_meta = {
    'site': '西南交通大学研究生招生网',
    'label': '西南交通大学2026年硕士研究生拟录取名单公示+各学院复试名单',
    'article_url': 'https://yz.swjtu.edu.cn/vatuu/WebAction?setAction=newsDetail&viewType=web&newsId=160D78192CD18609',
    'title': '西南交通大学2026年硕士研究生招生拟录取名单公示',
    'file': '复录比管线/原始件/西南交通大学/',
}
path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG,
                         scope_extra='学院级聚合(公共管理学院按考生编号6:10专业段)；'
                                     '录取端已从全校拟录取名单剔除推免(备注)与调剂(编号前5位!=10613)；'
                                     '复试端按名单全文考生编号锚点计数；'
                                     '电气/材料/数学/设计/化学/超高速/公管MPA段复试名单未获得已剔除')
print('rows:', n, '复试合计:', sum(v['fushi'] for v in agg.values()),
      '录取合计:', sum(v['luqu'] for v in agg.values()))
print('problems:', len(problems))
for p in problems:
    print(' -', p)
print('migration:', path)
