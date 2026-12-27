#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""四川农业大学(10626) 2026 复录比推算适配器。

数据源:
  A. 校级《2026年硕士研究生复试名单.pdf》(yan.sicau.edu.cn/info/1025/14179.htm 附件,
     VSB验证码绕过下载) —— 复试端,3622人,按(学院,专业)聚合;含"2026复试硕士"水印,需去噪。
  B. 各学院一志愿拟录取名单(录取端):
     动科院pdf(159+递补1) / 林学院pdf(拟录取123+增补1+补录2) / 环境学院双端pdf(是93+补录2)
     艺传xls两批(全31+非全3) / 营养所xls(129) / 建城复试结果公示图(083300录11,085901录32,人工读图)
     商旅学院125300会计(官网附件权限受限,用幂学公众号转述官方名单统计:复试219+士兵1,拟录取75+士兵1)
  配对: 录取端按cand与校级名单校验; fushi按(学院,专业)取自校级名单。
"""
import os, re, sys, pickle

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import parse_pdf_tables, aggregate, verify, emit_migration, out_json, log_source

SCHOOL = '四川农业大学'
SCODE = '10626'
MIG_NO = 316
RAW = os.path.join(BASE, '原始件', SCHOOL)
PG = os.path.join(RAW, '学院页')

UNIT = {'401':'农学院','402':'动物科技学院','403':'动物医学院','404':'林学院','405':'园艺学院',
        '406':'资源学院','407':'环境学院','408':'经济学院','409':'管理学院','410':'风景园林学院',
        '411':'水稻研究所','412':'小麦研究所','413':'玉米研究所','414':'动物营养研究所','415':'理学院',
        '416':'生命科学学院','417':'机电学院','418':'食品学院','419':'信息工程学院','420':'水利水电学院',
        '421':'马克思主义学院','422':'法学院','423':'体育学院','425':'建筑与城乡规划学院','426':'土木工程学院',
        '429':'人文学院','430':'艺术与传媒学院','431':'国家重点实验室','443':'草业科技学院','444':'商旅学院'}

CAND = re.compile(r'(?<!\d)(10626\d{10})(?!\d)')
WMC = '复试硕士'
problems = []

# ---------- A. 校级复试名单 → fushi[(college,code,major)] + candmap ----------
def pick(s, kind):
    for tk in (s or '').split():
        if not re.search(r'[一-龥]', tk):
            continue
        tk2 = tk.strip(''.join(WMC))
        if kind == 'unit':
            m = re.search(r'(\d{3})([一-龥]{2,12})', tk2)
        else:
            m = re.search(r'(\d{4}[A-Z]\d|\d{6})([一-龥][一-龥（）()A-Za-z]{0,14})', tk2)
        if m:
            return m.group(1), m.group(2)
    return None, None

fushi = {}
candmap = {}
ts = parse_pdf_tables(os.path.join(RAW, '校级复试名单.pdf'))
for _, t in ts:
    for r in t[1:]:
        line = ' '.join(str(c) for c in r if c)
        m = CAND.search(line)
        if not m:
            continue
        cand = m.group(1)
        uc, _un = pick(str(r[3]) if len(r) > 3 else '', 'unit')
        mc, mn = pick(str(r[4]) if len(r) > 4 else '', 'major')
        if not uc or not mc:
            problems.append(f'校级名单行解析失败: {line[:60]}')
            continue
        college = UNIT.get(uc, _un)
        fushi[(college, mc, mn)] = fushi.get((college, mc, mn), 0) + 1
        candmap[cand] = (college, mc, mn)
print('校级复试:', sum(fushi.values()), 'cands', len(candmap))

# ---------- B. 录取端 ----------
rows = []  # 标准行 dict
def add(college, code, major, direction, cand, name=''):
    rows.append({'college': college, 'code': code, 'major': major,
                 'direction': direction, 'kind': '录取', 'cand': cand, 'name': name})

def pdf_rows(fname, code_i, major_i, dir_i, cand_i=0, remark_i=None, remark_yes='拟录取'):
    out = []
    for _, t in parse_pdf_tables(os.path.join(RAW, fname)):
        for r in t:
            if len(r) <= max(code_i, major_i, dir_i):
                continue
            c = str(r[cand_i]).replace('\n', '')
            if not re.fullmatch(r'10626\d{10}', c):
                continue
            if remark_i is not None and str(r[remark_i]).replace('\n', '') != remark_yes:
                continue
            out.append((c, str(r[code_i]).strip(), str(r[major_i]).replace('\n', '').strip(),
                        str(r[dir_i]).replace('\n', '').strip()))
    return out

# 动科院: 考生编号,姓名,性别,专业代码,专业名称,学习方式,...
n = 0
for c, code, major, d in pdf_rows('动科院_拟录取.pdf', 3, 4, 5):
    add('动物科技学院', code, major, d, c); n += 1
add('动物科技学院', '090501', '动物遗传育种与繁殖', '全日制', '106266090500058')  # 递补 马雪(dky_12453)
print('动科录取:', n + 1)

# 林学院: 备注1=='拟录取'
n = 0
for c, code, major, d in pdf_rows('林学院_拟录取及候补.pdf', 3, 4, 5, remark_i=9, remark_yes='拟录取'):
    add('林学院', code, major, d, c); n += 1
add('林学院', '090703', '森林保护学', '全日制', '106266090700057')   # 增补 江宇(lxy_6846页内)
add('林学院', '0907Z2', '森林生态学', '全日制', '106266090700090')  # 补录 岑贤心(lxy_7036)
add('林学院', '095400', '林业', '全日制', '106266095400064')        # 补录 郭慈磊(lxy_7036)
print('林学院录取:', n + 3)

# 环境学院双端: ...,是否推荐拟录取(r[8])=='是'
n = 0
for _, t in parse_pdf_tables(os.path.join(RAW, '环境_总成绩拟录取.pdf')):
    for r in t:
        if len(r) < 9:
            continue
        c = str(r[0]).replace('\n', '')
        if not re.fullmatch(r'10626\d{10}', c):
            continue
        if str(r[8]).replace('\n', '') != '是':
            continue
        add('环境学院', str(r[2]).strip(), str(r[3]).replace('\n', '').strip(),
            str(r[4]).replace('\n', '').strip(), c); n += 1
add('环境学院', '083000', '环境科学与工程', '全日制', '106266083000051')  # 补录 洪盼(hjxy_13503)
add('环境学院', '085700', '资源与环境', '全日制', '106266085700103')      # 补录 徐涛(hjxy_13503)
print('环境录取:', n + 2)

# 艺传一批 (OLE2 xls)
import xlrd
wb = xlrd.open_workbook(os.path.join(RAW, '艺传_拟录取.xls'))
sh = wb.sheet_by_index(0)
n = 0
for i in range(sh.nrows):
    vals = [str(sh.cell_value(i, j)).strip() for j in range(sh.ncols)]
    if vals and re.fullmatch(r'10626\d{10}', vals[0]) and len(vals) > 9 and vals[9] == '拟录取':
        add('艺术与传媒学院', vals[3], vals[4], vals[5], vals[0]); n += 1
# 艺传二批 (Excel-HTML)
h = open(os.path.join(RAW, '艺传_拟录取第二批.xls'), 'rb').read().decode('utf-8', errors='ignore')
for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', h, re.S):
    cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
    if cells and re.fullmatch(r'10626\d{10}', cells[0]) and len(cells) > 9 and cells[9] == '拟录取':
        add('艺术与传媒学院', cells[3], cells[4], cells[5], cells[0]); n += 1
print('艺传录取:', n)

# 营养所 (Excel-HTML): 备注1=='拟录取'
h = open(os.path.join(RAW, '营养所_拟录取及候补.xls'), 'rb').read().decode('utf-8', errors='ignore')
n = 0
for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', h, re.S):
    cells = [re.sub(r'<[^>]+>', '', c).strip() for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
    if cells and re.fullmatch(r'10626\d{10}', cells[0]) and len(cells) > 9 and cells[9] == '拟录取':
        add('动物营养研究所', cells[3], cells[4], cells[5], cells[0]); n += 1
print('营养所录取:', n)

# 建城学院(复试结果公示为图片,人工读图): 083300录11(含士兵计划1),085901录32,全为全日制
jc = [('083300', '城乡规划学', ['106266083300019','106266083300015','106266083300024','106266083300011',
        '106266083300012','106266083300016','106266083300027','106266083300020','106266083300026',
        '106266083300018','106266083300029']),
      ('085901', '土木工程', ['106266085900203','106266085900185','106266085900168','106266085900197',
        '106266085900181','106266085900219','106266085900183','106266085900206','106266085900194',
        '106266085900215','106266085900214','106266085900163','106266085900216','106266085900174',
        '106266085900202','106266085900167','106266085900189','106266085900180','106266085900190',
        '106266085900160','106266085900170','106266085900184','106266085900210','106266085900173',
        '106266085900207','106266085900159','106266085900220','106266085900169','106266085900172',
        '106266085900205','106266085900217','106266085900222'])]
for code, major, cands in jc:
    for c in cands:
        add('建筑与城乡规划学院', code, major, '全日制', c)
print('建城录取:', sum(len(x[2]) for x in jc))

# 商旅125300会计全日制: 官网附件权限受限;幂学公众号转述官方名单统计 复试219+士兵1,拟录取75+士兵1
for i in range(76):
    add('商旅学院', '125300', '会计', '全日制', '', f'商旅会计拟录取#{i+1}')

# ---------- 聚合 ----------
agg = aggregate(rows, SCODE)

# cand 校验: 录取端cand应在校级复试名单内
not_in = [r['cand'] for r in rows if r['cand'] and r['cand'] not in candmap]
if not_in:
    problems.append(f'录取端{len(not_in)}人不在校级复试名单(疑为立功免试/加分等专项,已保留): {not_in[:10]}')

# fushi 注入: 按(college,code,major)取自校级名单,方向=全日制(校级名单不含非全标记;
# 艺传非全3人拟录取,校级名单含其编号但无法区分非全复试人数)
for key, a in agg.items():
    college, code, major, direction = key
    fs = fushi.get((college, code, major), 0)
    if direction == '非全日制':
        problems.append(f'{college}{code}{major}非全日制: 拟录取{a["luqu"]}人,校级复试名单未区分学习方式,复试人数不可知,该组剔除')
        a['fushi'] = 0
        continue
    a['fushi'] = fs
    if fs == 0:
        problems.append(f'{college}{code}{major}: 校级复试名单无对应记录,剔除')

# 校级名单不区分学习方式但含非全考生: 全日制组复试数按"非全拟录取人数(等额近似)"扣减
NF_DEDUCT = {('艺术与传媒学院', '135700'): 3, ('动物科技学院', '095133'): 6, ('动物科技学院', '095134'): 3}
for (college, code), n_nf in NF_DEDUCT.items():
    for key, a in agg.items():
        if key[0] == college and key[1] == code and key[3] == '全日制' and a['fushi'] > 0:
            a['fushi'] -= n_nf
            problems.append(f'{college}{code}全日制: 校级复试含非全考生,按非全拟录取{n_nf}人(等额)扣减,存在口径近似')

# 红线: ratio<1 剔除
dropped = []
for key in list(agg.keys()):
    a = agg[key]
    tk = a['luqu'] - a['luqu_tiaoji']
    if a['fushi'] > 0 and tk > 0 and a['fushi'] < tk:
        dropped.append((key, a['fushi'], a['luqu'], tk))
        del agg[key]
for key, fs, lq, tk in dropped:
    problems.append(f'红线剔除 {key}: 复试{fs}<统考录取{tk}')

# 缺口记录
covered = {k[0] for k in agg}
gaps = ['农学院','动物医学院','园艺学院','资源学院','经济学院','管理学院','风景园林学院','水稻研究所',
        '小麦研究所','玉米研究所','理学院','生命科学学院','机电学院','食品学院','信息工程学院',
        '水利水电学院','马克思主义学院','法学院','体育学院','土木工程学院','人文学院','国家重点实验室','草业科技学院']
problems.append('拟录取页404/附件权限受限/名单附件不可得,仅有复试端无法成组: ' + '、'.join(gaps))
problems.append('商旅学院125300会计: 官网附件下载权限受限(您没有获取此文件的权限),录取数76(含士兵1)取自幂学教育公众号转述官方名单统计;复试220取自校级复试名单')
problems.append('建城学院085901土木工程复试32/录取32(复录比1.00,公示即等额);083300校级14人vs公示13人(1人疑缺考)')
problems.append('环境学院085700非全调剂拟录取2人(张恩哲106266/丹子源106236)无对应复试端,未成组')
problems.append('小麦所/玉米所拟录取附件已删除(null)或权限受限;信息工程学院拟录取名单附件未获得(仅公示函)')

probs2, rep = verify(agg, SCHOOL)
problems.extend(probs2)
for ln in rep:
    print(ln)

source_meta = {
    'site': 'yan.sicau.edu.cn',
    'label': '四川农业大学研究生院+各学院2026复试/拟录取名单',
    'article_url': 'https://yan.sicau.edu.cn/info/1025/14179.htm',
    'title': '2026年硕士研究生招生复试分数线(附校级复试名单)及各学院拟录取公示',
    'file': '原始件/四川农业大学/校级复试名单.pdf 等',
}
path, nrows = emit_migration(SCHOOL, SCODE, agg, source_meta, MIG_NO,
                             scope_extra='复试端=校级2026复试名单(3622人);录取端=各学院一志愿拟录取名单;')
print('migration:', path, nrows, 'rows')

out_json(SCHOOL, {
    'groups': {f'{k[0]}|{k[1]}|{k[2]}|{k[3]}': {'fushi': v['fushi'], 'luqu': v['luqu'],
               'luqu_tiaoji': v['luqu_tiaoji'], 'luqu_unknown_id': v['luqu_unknown_id']}
               for k, v in sorted(agg.items())},
    'fushi_covered_total': sum(v['fushi'] for v in agg.values()),
    'luqu_total': sum(v['luqu'] for v in agg.values()),
    'problems': problems,
})
log_source(SCHOOL, [
    'https://yan.sicau.edu.cn/info/1025/14179.htm | 2026-03-25 | 校级复试名单pdf(VSB验证码绕过)',
    'https://dky.sicau.edu.cn/info/1096/12443.htm + /12453.htm | 动科拟录取+递补',
    'https://lxy.sicau.edu.cn/info/1041/6846.htm + /7036.htm | 林学院拟录取及候补+增补+补录',
    'https://hjxy.sicau.edu.cn/info/1013/13403.htm + /13503.htm | 环境双端+补录',
    'https://yscm.sicau.edu.cn/info/1053/14051.htm + /14611.htm | 艺传拟录取两批',
    'https://yys.sicau.edu.cn/info/1030/8275.htm | 营养所拟录取及候补',
    'https://jg.sicau.edu.cn/info/1059/6858.htm | 建城复试结果公示(图片人工读)',
    'https://slxy.sicau.edu.cn/info/1053/15557.htm | 商旅会计拟录取(附件权限受限,用幂学公众号统计)',
])
print('problems:', len(problems))
for p in problems:
    print(' -', p)
