#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""江南大学 2026 复录比 · 离线重建（迁移号 0132）。
修复 run.py 的三处静默丢失：
1) .xls/.xlsx 附件（foreign/renwen/see 复试名单、science 数学复试名单）未解析；
2) fushi_im PDF 表头「考⽣编号」含康熙部首字符 ⽣ 导致整表跳过；
3) science 光电信息（10277）复试名单未抓（本脚本联网补抓）。
其余学院双端沿用本地已下载文件，零重复下载。"""
import os, re, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables, parse_xlsx_rows,
                      html_tables, aggregate, verify, emit_migration, out_json, CAND_RE2)

SCH = '江南大学'
CODE = '10295'
MIG = 132
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

CNAME = {
 'foodsci': '食品学院', 'biotech': '生物工程学院', 'sodcn': '设计学院',
 'chem': '化学与材料工程学院', 'sme': '机械工程学院', 'busi': '商学院',
 'mba': '商学院MBA中心', 'science': '理学院', 'foreign': '外国语学院',
 'iot': '物联网工程学院', 'renwen': '人文学院', 'marxism': '马克思主义学院',
 'law': '法学院', 'wxms': '无锡医学院', 'ctc': '纺织科学与工程学院',
 'ai': '人工智能与计算机学院', 'slshe': '生命科学与健康工程学院',
 'see': '环境与生态学院', 'feet': '未来食品科学中心',
 'dtid': '数字科技与创意设计学院', 'ic': '集成电路学院',
 'im': '智能制造学院（君远学院）',
}
# 复试端文件映射: (sub, 文件, 类型)  类型: html/pdf/xls/xlsx
FUSHI = [
 ('chem', 'fushi_chem.html', 'html'), ('ctc', 'fushi_ctc.html', 'html'),
 ('dtid', 'fushi_dtid.html', 'html'), ('slshe', 'fushi_slshe.html', 'html'),
 ('sodcn', 'fushi_sodcn.html', 'html'), ('ai', 'page_ai_1109.html', 'html'),
 ('marxism', 'page_marxism_2776.html', 'html'),
 ('foodsci', 'foodsci_复试名单.pdf', 'pdf'),
 ('biotech', 'fushi_biotech_13538.pdf', 'pdf'),
 ('ic', 'fushi_ic_1805.pdf', 'pdf'), ('im', 'fushi_im_1946.pdf', 'pdf'),
 ('law', 'fushi_law_9500.pdf', 'pdf'), ('mba', 'fushi_mba_6404.pdf', 'pdf'),
 ('sme', 'fushi_sme_8198.pdf', 'pdf'),
 ('foreign', 'fushi_foreign_4289.bin', 'xls'),
 ('renwen', 'fushi_renwen_4602.bin', 'xls'),
 ('see', 'fushi_see_8257.bin', 'xls'),
 ('science', 'fushi_science_10273.xlsx', 'xlsx'),
]
# 录取端文件映射（html=内嵌表, pdf=附件）
LUQU = [
 ('biotech', 'luqu_biotech_13553.pdf', 'pdf'), ('biotech', 'luqu_biotech_13554.pdf', 'pdf'),
 ('chem', 'luqu_chem_9515.html', 'html'), ('chem', 'luqu_chem_9518.html', 'html'),
 ('ctc', 'luqu_ctc_4686.html', 'html'), ('ctc', 'luqu_ctc_4687.html', 'html'),
 ('dtid', 'luqu_dtid_1822.html', 'html'),
 ('foodsci', 'luqu_foodsci_19005.pdf', 'pdf'), ('foodsci', 'luqu_foodsci_19004.pdf', 'pdf'),
 ('foreign', 'luqu_foreign_4294.pdf', 'pdf'),
 ('ic', 'luqu_ic_1814.pdf', 'pdf'), ('ic', 'luqu_ic_1813.pdf', 'pdf'), ('ic', 'luqu_ic_1839.pdf', 'pdf'),
 ('im', 'luqu_im_1963.pdf', 'pdf'), ('im', 'luqu_im_1987.pdf', 'pdf'),
 ('law', 'luqu_law_9508.pdf', 'pdf'), ('law', 'luqu_law_9531.pdf', 'pdf'),
 ('marxism', 'luqu_marxism_2775.html', 'html'),
 ('renwen', 'luqu_renwen_4628.html', 'html'), ('renwen', 'luqu_renwen_4692.html', 'html'),
 ('science', 'luqu_science_10299.html', 'html'), ('science', 'luqu_science_10303.html', 'html'),
 ('science', 'luqu_science_10336.html', 'html'),
 ('see', 'luqu_see_8277.pdf', 'pdf'), ('see', 'luqu_see_8278.pdf', 'pdf'),
 ('slshe', 'luqu_slshe_7261.html', 'html'), ('slshe', 'luqu_slshe_7262.html', 'html'),
 ('sme', 'luqu_sme_8206.pdf', 'pdf'), ('sme', 'luqu_sme_8230.pdf', 'pdf'),
]
problems, rows_all = [], []

RAD = str.maketrans({'⽣': '生', '⼈': '人', '⼯': '工', '⽤': '用', '⽂': '文',
                     '⽇': '日', '⽉': '月', '⼤': '大', '⼩': '小', '⼀': '一'})


def norm(s):
    return re.sub(r'\s+', '', (s or '').translate(RAD))


def parse_list_tables(tables, college, default_kind):
    out = []
    inh = None
    for t in tables:
        if not t:
            continue
        hi = None
        for i, r in enumerate(t[:6]):
            j = norm(''.join(r))
            if ('考生编号' in j or '准考证' in j) and '姓名' in j:
                hi = i
                break
        if hi is not None:
            header = [norm(c) for c in t[hi]]
            col = {'cand': None, 'code': None, 'major': None, 'mode': None, 'admit': None, 'note': None}
            for k, h in enumerate(header):
                if col['cand'] is None and ('考生编号' in h or '准考证' in h):
                    col['cand'] = k
                elif col['code'] is None and '专业代码' in h:
                    col['code'] = k
                elif col['major'] is None and h in ('专业名称', '报考专业名称', '拟录取专业名称', '专业', '报考专业', '拟录取专业'):
                    col['major'] = k
                elif col['mode'] is None and '学习方式' in h:
                    col['mode'] = k
                elif col['admit'] is None and ('是否拟录取' in h or '录取结果' in h or '录取情况' in h or h == '是否录取'):
                    col['admit'] = k
                elif col['note'] is None and h in ('备注', '说明'):
                    col['note'] = k
            inh = col
            data = t[hi + 1:]
        elif inh and t and CAND_RE2.search(' '.join(t[0])):
            col = inh
            data = t
        else:
            continue
        cur_code, cur_major = '', ''
        for r in data:
            line = norm(''.join(r))
            if not line:
                continue
            cand = None
            for c in r:
                m = CAND_RE2.search(norm(c or '') if c else '')
                if m:
                    cand = m.group(1)
                    break
            if not cand:
                if '专业' in line:
                    m2 = re.search(r'\(?(\d{4,6}[A-Z]?\d?)\)?([^\d\s:：()（）]{2,20})', line)
                    if m2:
                        cur_code, cur_major = m2.group(1), m2.group(2)
                continue
            code = norm(r[col['code']]) if col['code'] is not None and col['code'] < len(r) else ''
            major = norm(r[col['major']]) if col['major'] is not None and col['major'] < len(r) else ''
            if not code and not major:
                code, major = cur_code, cur_major
            if not code:
                m2 = re.search(r'(\d{4,6}[A-Z]?\d?)', major)
                if m2:
                    code = m2.group(1)
                    major = major.replace(m2.group(1), '')
            if code and code in major:
                major = major.replace(code, '').strip('（）()')
            mode = norm(r[col['mode']]) if col['mode'] is not None and col['mode'] < len(r) else ''
            note = norm(r[col['note']]) if col['note'] is not None and col['note'] < len(r) else ''
            direction = '非全日制' if '非全' in (mode + major + note) else '全日制'
            if cand[:5] != CODE:
                continue  # 双端均剔除可识别调剂
            kind = default_kind
            if col['admit'] is not None:
                av = norm(r[col['admit']]) if col['admit'] < len(r) else ''
                yes = ('是' in av or '拟录取' in av) and '否' not in av and '不' not in av
                out.append({'college': college, 'code': code, 'major': major,
                            'direction': direction, 'cand': cand, 'kind': '复试', 'note': ''})
                if yes:
                    out.append({'college': college, 'code': code, 'major': major,
                                'direction': direction, 'cand': cand, 'kind': '拟录取', 'note': note})
                continue
            out.append({'college': college, 'code': code, 'major': major,
                        'direction': direction, 'cand': cand, 'kind': kind, 'note': note})
    return out


def tables_of(path, typ):
    if typ == 'html':
        return html_tables(open(path, encoding='utf-8', errors='ignore').read())
    if typ == 'pdf':
        return [t for _, t in parse_pdf_tables(path)]
    if typ == 'xlsx':
        return [parse_xlsx_rows(path)]
    if typ == 'xls':
        import xlrd
        wb = xlrd.open_workbook(path)
        rows = []
        for sh in wb.sheets():
            for i in range(sh.nrows):
                rows.append([str(sh.cell_value(i, j)).strip() for j in range(sh.ncols)])
        return [rows]
    return []


for sub, fn, typ in FUSHI:
    p = os.path.join(RAW, fn)
    if not os.path.exists(p):
        problems.append(f'{CNAME[sub]}: 复试名单缺失 {fn}')
        continue
    rows = parse_list_tables(tables_of(p, typ), CNAME[sub], '复试')
    print(f'[fushi] {sub:9s} {fn}: rows={len(rows)}')
    if not rows:
        problems.append(f'{CNAME[sub]}: 复试名单解析为0行 {fn}')
    rows_all.extend(rows)

for sub, fn, typ in LUQU:
    p = os.path.join(RAW, fn)
    if not os.path.exists(p):
        continue
    rows = parse_list_tables(tables_of(p, typ), CNAME[sub], '拟录取')
    print(f'[luqu ] {sub:9s} {fn}: rows={len(rows)}')
    if not rows:
        problems.append(f'{CNAME[sub]}: 录取名单解析为0行 {fn}')
    rows_all.extend(rows)

# science 光电信息复试名单（10277）联网补抓
p27 = os.path.join(RAW, 'fushi_science_10277.xlsx')
if not os.path.exists(p27):
    try:
        h = fetch('https://science.jiangnan.edu.cn/info/1030/10277.htm', retries=1, timeout=30).decode('utf-8', 'ignore')
        save_raw(SCH, 'fushi_science_10277.html', h.encode('utf-8'))
        m = re.search(r'href=["\'](/system/_content/download\.jsp[^"\']+)["\']', h)
        if m:
            d = fetch('https://science.jiangnan.edu.cn' + m.group(1).replace('&amp;', '&'),
                      referer='https://science.jiangnan.edu.cn/info/1030/10277.htm', retries=1, timeout=60)
            if d[:2] == b'PK':
                save_raw(SCH, 'fushi_science_10277.xlsx', d)
            elif d[:4] == b'%PDF':
                save_raw(SCH, 'fushi_science_10277.pdf', d)
            else:
                save_raw(SCH, 'fushi_science_10277.bin', d)
    except Exception as e:
        problems.append(f'理学院(光电): 10277 复试名单补抓失败 {repr(e)[:60]}')
for fn, typ in [('fushi_science_10277.xlsx', 'xlsx'), ('fushi_science_10277.pdf', 'pdf'),
                ('fushi_science_10277.bin', 'xls')]:
    p = os.path.join(RAW, fn)
    if os.path.exists(p):
        rows = parse_list_tables(tables_of(p, typ), '理学院', '复试')
        print(f'[fushi] science   {fn}: rows={len(rows)}')
        if not rows:
            problems.append(f'理学院(光电): 复试名单解析为0行 {fn}')
        rows_all.extend(rows)
        break

agg = aggregate(rows_all, CODE)
bad = []
for k, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        bad.append((k, a['fushi'], tongkao))
for k, f, l in bad:
    problems.append(f'{k}: 统考录取{l} > 复试{f}（复试端不全），该组不产出')
agg2 = {k: a for k, a in agg.items() if k not in {b[0] for b in bad}}

probs2, rep = verify(agg2, SCH)
problems.extend(probs2)
print(rep[0])
print('groups:', len(agg2), 'dropped:', len(bad))
for b in bad:
    print('DROP', b)

src = {'site': 'jiangnan.edu.cn', 'label': '各学院2026硕士复试名单+建议录取名单',
       'article_url': 'https://yz.jiangnan.edu.cn/',
       'title': '江南大学各学院2026年硕士研究生复试名单及建议录取名单公示（学院官网）',
       'file': '原始件/江南大学/'}
path, n = emit_migration(SCH, CODE, agg2, src, MIG,
                         scope_extra='复试端与录取端均剔除可识别调剂（考生编号前5位≠10295）；'
                                     '卓工专项名单单独批次并入（按编号去重）')
print('migration:', path, 'rows:', n)
out_json(SCH, {'report': rep, 'problems': problems,
               'agg': {str(k): {kk: vv for kk, vv in a.items() if kk != 'names'}
                       for k, a in agg.items()}}, '聚合.json')
log_source(SCH, ['==== 2026 复录比离线重建（0132） ====', f'groups={len(agg2)} rows={n}'] + problems)
print('DONE', n)
