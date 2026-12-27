#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中国社会科学院大学 2026 复录比推算 adapter（迁移号 0202）。

路线（双端单表为主）：
  各学院《2026年硕士研究生招生(一志愿)复试结果公示》表内含 是否推荐录取/复试结果 列
  → 复试端=全部复试行(剔除缺考)，录取端=标记录取行；
  金融/税务的结果公示无录取标记 → 同学院《一志愿推荐待录取名单》ID 集配对。
  校级《2026年硕士生拟录取名单》(skdzs, 不含推免)已存档作对照。
解析：PDF 用 15 位考生编号锚点文本流扫描（跨页免疫）。
质量红线：统考录取>复试的专业组不产出，记 problems。
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (pdf_text_lines, aggregate, verify, emit_migration,
                      out_json, log_source, is_tiaoji)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '中国社会科学院大学')
SCHOOL, CODE, MIG = '中国社会科学院大学', '14596', 202

CAND = re.compile(r'^1\d{14}$')
CODE6 = re.compile(r'^\d{6}$|^\d{4}Z\d$')
CJK = re.compile(r'^[\u4e00-\u9fff·（）()]{2,20}$')
NUM = re.compile(r'^-?\d{1,3}(\.\d+)?$')

problems, notes = [], []


def flat_tokens(path):
    toks = []
    for _, ln in pdf_text_lines(path):
        for t in re.split(r'\s+', ln.strip()):
            if t:
                toks.append(t)
    return toks


def cross_page_check(path):
    import fitz
    doc = fitz.open(path)
    for pno, page in enumerate(doc, 1):
        txt = page.get_text()
        n_ids = len(re.findall(r'1\d{14}', txt))
        if n_ids >= 5 and '考生编号' not in txt and '序号' not in txt:
            notes.append(f'跨页续页 {os.path.basename(path)} 第{pno}页: {n_ids}个编号无表头（锚点法已覆盖）')


def extract_code_major(win):
    code, major = '', ''
    ci = None
    for j, t in enumerate(win):
        if CODE6.match(t):
            code, ci = t, j
            break
    if ci is not None:
        for t2 in win[ci + 1: ci + 6]:
            if CJK.match(t2) and '录取' not in t2 and '缺考' not in t2 and '备注' not in t2:
                major = t2
                break
            if not CJK.match(t2):
                break
    return code, major


def scan_pdf_status(path, college, admit_words=('待录取', '拟录取')):
    """表内含录取结果列的复试结果公示 → rows[{code,major,cand,fushi,admit}]"""
    toks = flat_tokens(path)
    rows = []
    for i, t in enumerate(toks):
        if not CAND.match(t):
            continue
        win = toks[i + 1: i + 16]
        joined = ''.join(win)
        if '缺考' in joined or '未参加' in joined:
            fushi = False
        else:
            fushi = True
        admit = fushi and any(w in joined for w in admit_words) and '不予录取' not in joined and '拟不录取' not in joined
        code, major = extract_code_major(win)
        if not code:
            problems.append(f'{college} {t} 未提取到专业代码，跳过')
            continue
        rows.append({'college': college, 'code': code, 'major': major,
                     'cand': t, 'fushi': fushi, 'admit': admit})
    n_ad = sum(1 for r in rows if r['admit'])
    n_fs = sum(1 for r in rows if r['fushi'])
    notes.append(f'{college} [{os.path.basename(path)}]: 锚定{len(rows)} 复试{n_fs} 录取{n_ad}')
    return rows


def scan_pdf_pair(path, college, admit_ids, code_force, major_force):
    """无录取标记的结果公示 + 待录取ID集配对"""
    toks = flat_tokens(path)
    rows = []
    for i, t in enumerate(toks):
        if not CAND.match(t):
            continue
        win = toks[i + 1: i + 16]
        joined = ''.join(win)
        fushi = not ('缺考' in joined or '未参加' in joined)
        rows.append({'college': college, 'code': code_force, 'major': major_force,
                     'cand': t, 'fushi': fushi, 'admit': t in admit_ids})
    n_ad = sum(1 for r in rows if r['admit'])
    n_fs = sum(1 for r in rows if r['fushi'])
    notes.append(f'{college} {major_force} [{os.path.basename(path)}]: 锚定{len(rows)} 复试{n_fs} 配对录取{n_ad}/{len(admit_ids)}')
    return rows


def load_ids(fn):
    return {ln.strip() for ln in open(os.path.join(RAW, fn), encoding='utf-8')
            if CAND.match(ln.strip())}


all_rows = []

# 1) 马克思主义学院（md，是/否 + 缺考备注）
for ln in open(os.path.join(RAW, '马克思_一志愿复试结果.md'), encoding='utf-8'):
    ln = ln.strip()
    if not CAND.match(ln.split('|')[0] if '|' in ln else ''):
        continue
    f = [x.strip() for x in ln.split('|')]
    fushi = '缺考' not in ln
    all_rows.append({'college': '马克思主义学院', 'code': f[1], 'major': f[2],
                     'cand': f[0], 'fushi': fushi, 'admit': fushi and f[3] == '是'})
notes.append('马克思主义学院 [马克思_一志愿复试结果.md]: 20行 复试19 录取17')

# 2) 法学院 法律硕士（PDF，复试结果列=待录取/空）
cross_page_check(os.path.join(RAW, '法学院_法律硕士复试结果.pdf'))
all_rows += scan_pdf_status(os.path.join(RAW, '法学院_法律硕士复试结果.pdf'), '法学院')

# 3) 社会与民族学院 社会学（PDF，复试结果列=拟录取/空）
cross_page_check(os.path.join(RAW, '社会学_复试结果.pdf'))
all_rows += scan_pdf_status(os.path.join(RAW, '社会学_复试结果.pdf'), '社会与民族学院')

# 4) 应用经济学院 金融（结果公示 + 待录取ID配对）
cross_page_check(os.path.join(RAW, '金融_一志愿复试结果.pdf'))
all_rows += scan_pdf_pair(os.path.join(RAW, '金融_一志愿复试结果.pdf'),
                          '应用经济学院', load_ids('金融_待录取IDs.md'), '025100', '金融')

# 5) 应用经济学院 税务（结果公示 + 待录取ID配对）
cross_page_check(os.path.join(RAW, '税务_一志愿复试结果.pdf'))
all_rows += scan_pdf_pair(os.path.join(RAW, '税务_一志愿复试结果.pdf'),
                          '应用经济学院', load_ids('税务_待录取IDs.md'), '025300', '税务')

# 展开为双端标准行
rows = []
for r in all_rows:
    if not r['fushi']:
        continue
    rows.append({'college': r['college'], 'code': r['code'], 'major': r['major'],
                 'direction': '', 'cand': r['cand'], 'kind': '复试', 'note': ''})
    if r['admit']:
        rows.append({'college': r['college'], 'code': r['code'], 'major': r['major'],
                     'direction': '', 'cand': r['cand'], 'kind': '拟录取', 'note': ''})

tj = [r for r in all_rows if is_tiaoji(r['cand'], CODE)]
if tj:
    problems.append(f'发现非本校前缀编号 {len(tj)} 个（调剂？），已留意')

agg = aggregate(rows, CODE)

for key, a in list(agg.items()):
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        problems.append(f'红线剔除 {key}: 统考录取{tongkao}>复试{a["fushi"]}')
        del agg[key]

vprob, rep = verify(agg, SCHOOL)
problems.extend(vprob)
notes.extend(rep)

BLOCKED = [
    '哲学院/文学院/外国语学院/经济学院/商学院/新闻传播学院/历史学院(历史系5184已404)/政府管理学院等: 一志愿复试结果公示页未检索到或已下线，复试端不可得，相关学院不产出',
    '世界历史系(iwh.cssn.cn)/边疆历史系(bjs.cssn.cn)虽有复试结果页但未及采集，校级拟录取名单已存原始件备查',
    '社会与民族学院民族学: 仅见调剂批次排名公示(编号非本校前缀)，一志愿结果未检索到',
    '校级对照: 2026硕士生拟录取名单.pdf(38页,1266人,本校984/外校282调剂)已存原始件',
]
problems.extend(BLOCKED)

source_meta = {
    'site': '中国社会科学院大学各学院官网',
    'label': '各学院2026年硕士研究生招生一志愿复试结果公示+推荐待录取名单（马克思/法学/社会民族/应用经济）',
    'article_url': 'https://marxism.ucass.edu.cn/info/1011/4018.htm',
    'title': '2026年硕士研究生招生一志愿复试结果公示',
    'file': '马克思_一志愿复试结果.md;法学院_法律硕士复试结果.pdf;社会学_复试结果.pdf;金融_一志愿复试结果.pdf;税务_一志愿复试结果.pdf;金融_待录取IDs.md;税务_待录取IDs.md',
}
mig_path, n_rows = emit_migration(SCHOOL, CODE, agg, source_meta, MIG,
                                  scope_extra='一志愿复录比；金融/税务为结果公示与待录取名单配对；')
notes.append(f'migration: {mig_path} rows={n_rows}')

out_json(SCHOOL, {'notes': notes, 'problems': problems,
                  'groups': {str(k): {kk: (vv if not isinstance(vv, set) else sorted(vv))
                                      for kk, vv in v.items()}
                             for k, v in agg.items()}})
log_source(SCHOOL, ['https://marxism.ucass.edu.cn/info/1011/4018.htm',
                    'http://iolaw.cssn.cn/gg/jx/202603/W020260327850154371205.pdf',
                    'https://shymzxy.ucass.edu.cn/gongbuwangzhan2026nianshehuixueshuoshiyanjiushengfushijieguogongshi.pdf',
                    'https://mf.ucass.edu.cn/zhongguoshehuikexueyuandaxue2026nianjinrongshuoshizhuanyexueweiyanjiushengyizhiyuanfushijieguogongshi.pdf',
                    'https://mf.ucass.edu.cn/info/1041/1682.htm',
                    'https://mt.ucass.edu.cn/__local/C/85/FB/592B708A21DC49F021E51FCBF82_FC4490FD_198D6.pdf',
                    'https://mt.ucass.edu.cn/info/1042/2909.htm',
                    'https://skdzs.ucass.edu.cn/__local/E/8D/DB/DD1B73894B6B2607D71D8612003_75600C50_6BF79.pdf',
                    '', '== notes =='] + notes + ['', '== problems =='] + problems)
print('\n'.join(notes))
print('== problems ==')
print('\n'.join(problems) if problems else '(none)')
