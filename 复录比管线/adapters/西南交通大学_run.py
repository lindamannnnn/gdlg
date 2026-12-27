# -*- coding: utf-8 -*-
"""西南交通大学 2026 复录比推算 (迁移号 0162)
路线 c：复试端=各学院复试名单(编号锚点计数)，录取端=全校拟录取名单PDF(剔推免/调剂)
聚合：学院级；公共管理学院按考生编号[6:10]专业段细分（名单为扫描件OCR）。
"""
import sys, re, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fitz
from pipeline import emit_migration, out_json

SCHOOL, CODE, MIG = '西南交通大学', '10613', '0162'
RAW = os.path.join('原始件', SCHOOL)
CAND = re.compile(r'10613\d{10}')

# ---------- 录取端 ----------
admit = json.load(open(os.path.join(RAW, 'admit_rows.json'), encoding='utf-8'))
tk = [r for r in admit if r['cand'].startswith('10613') and '推' not in r['beizhu']]
from collections import Counter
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
    d = fitz.open(path)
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
                v = str(sh.cell_value(r, c))
                s.update(CAND.findall(v))
    return s

def cands_in_ocr_gg(path):
    """公管扫描件：rapidocr 编号提取，缓存结果。"""
    cache = os.path.join(RAW, 'gg_ocr_cands.json')
    if os.path.exists(cache):
        return json.load(open(cache, encoding='utf-8'))
    from rapidocr_onnxruntime import RapidOCR
    d = fitz.open(path)
    pix = d[0].get_pixmap(dpi=150)
    png = os.path.join(RAW, '_gg_full.png')
    pix.save(png)
    ocr = RapidOCR()
    res, _ = ocr(png)
    cands = set()
    if res:
        for box, txt, conf in res:
            cands.update(CAND.findall(txt.replace(' ', '')))
    json.dump(sorted(cands), open(cache, 'w', encoding='utf-8'))
    return sorted(cands)

fushi = {}
for cname, files in FUSHI.items():
    s = set()
    for f in files:
        p = os.path.join(RAW, f)
        if not os.path.exists(p):
            print('MISSING', f); continue
        if f.endswith('.pdf'):
            s |= cands_in_pdf(p)
        else:
            s |= cands_in_xls(p)
    fushi[cname] = s
    print(f'{cname}: 复试 {len(s)} / 统考录取 {admit_by_cname.get(cname, 0)}')

# 公管扫描件 OCR
gg_cands = cands_in_ocr_gg(os.path.join(RAW, 'att_公共管理学院_D169D9CD.pdf'))
print('公共管理学院 OCR cands:', len(gg_cands))
gg_fushi = Counter(c[6:10] for c in gg_cands)
print('公管 fushi 分段:', dict(gg_fushi), ' admit 分段:', dict(admit_gg))

# ---------- 聚合 + 红线 ----------
problems = []
rows = []
for cname, cands in sorted(fushi.items()):
    f = len(cands)
    a = admit_by_cname.get(cname, 0)
    if f == 0 or a == 0:
        problems.append(f'{cname}: 复试{f}/统考录取{a}，端缺失不产出'); continue
    if a > f:
        problems.append(f'{cname}: 统考录取{a}>复试{f}，复试端不全，组剔除'); continue
    rows.append(dict(code='', major='', direction='', college=cname,
                     fushi=f, luqu=a, luqu_tiaoji=0, tongkao=a))

# 公管按专业段
for seg in sorted(set(gg_fushi) | set(admit_gg)):
    f, a = gg_fushi.get(seg, 0), admit_gg.get(seg, 0)
    if f == 0 or a == 0:
        problems.append(f'公共管理学院[{seg}]: 复试{f}/统考录取{a}，端缺失不产出'); continue
    if a > f:
        problems.append(f'公共管理学院[{seg}]: 统考录取{a}>复试{f}，复试端不全，组剔除'); continue
    rows.append(dict(code='', major='', direction='', college=f'公共管理学院({seg}段)',
                     fushi=f, luqu=a, luqu_tiaoji=0, tongkao=a))

# 复试端完全缺失的学院
for cname in ['电气工程学院', '材料科学与工程学院', '数学学院', '设计艺术学院', '化学学院',
              '超高速真空管道磁浮交通研究中心']:
    a = admit_by_cname.get(cname, 0)
    problems.append(f'{cname}: 复试名单未获得(官网未发布/已撤下/停止查看)，统考录取{a}人不产出')

agg = dict(school=SCHOOL, school_code=CODE, ky_year=2026, rows=rows, problems=problems)
out_json(SCHOOL, '聚合.json', agg)
src = dict(url='https://yz.swjtu.edu.cn/vatuu/WebAction?setAction=newsDetail&viewType=web&newsId=160D78192CD18609',
           note='全校拟录取名单(录取端)+各学院复试名单(复试端)，详见 原始件/西南交通大学/来源.txt')
mig = emit_migration(SCHOOL, CODE, agg, src, MIG,
                     scope_extra='覆盖25个学院级+公管4专业段；电气/材料/数学/设计/化学/超高速复试端缺失剔除')
print('rows:', len(rows), '复试合计:', sum(r['fushi'] for r in rows), '录取合计:', sum(r['tongkao'] for r in rows))
print('problems:', len(problems))
for p in problems: print(' -', p)
print('migration:', mig)
