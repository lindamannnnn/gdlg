# -*- coding: utf-8 -*-
"""上海外国语大学 2026 复录比推算（定制适配器）
路线 c（校级双端, 按专业计数配对）:
  复试端=《2026年硕士统考一志愿复试名单》表1(58页PDF, 专业名称/准考证后4位/姓名/各科);
         表2少干、表3士兵专项剔除(按页码切断)。
  录取端=《2026年硕士全国统考复试一志愿考生拟录取名单公示》(不含专项计划, 69个分专业表,
         考生编号15位前5位=10271 校验一志愿)。
口径: 两端均为一志愿、不含专项计划; MBA/MPA 由专门中心另行组织, 两端均不含 → 不涉及;
      按(院系,专业)聚合, 仅产出录取端有的专业组; 录取>复试的组剔除记 problems。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, pdf_text_lines, log_source,
                      emit_migration, out_json)

SCHOOL = '上海外国语大学'
CODE = '10271'
MIG_NO = 62
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
FUSHI = os.path.join(RAW, 'fushi_2026.pdf')
LUQU = os.path.join(RAW, 'luqu_2026.pdf')
PAGE_FS = 'https://yz.shisu.edu.cn/22/b5/c8900a205493/page.htm'
PAGE_LQ = 'https://yz.shisu.edu.cn/2b/37/c8900a207671/page.htm'

problems = []

# ---- 复试端: 表1 页码范围(表2/表3为专项, 剔除) ----
ls = pdf_text_lines(FUSHI)
special_pages = set()
for pno, ln in ls:
    if re.search(r'表\s*2[:：]|表\s*3[:：]', ln):
        special_pages.add(pno)
if special_pages:
    cut = min(special_pages)
else:
    cut = 10 ** 9

fushi_cnt = {}
last_major = ''
for pno, t in parse_pdf_tables(FUSHI):
    if pno >= cut:
        continue
    for r in t:
        cells = [re.sub(r'\s+', '', str(c or '')) for c in r]
        joined = ''.join(cells)
        if '专业名称' in joined or '准考证' in joined or not any(cells):
            continue
        # 考生行: 存在一个4位数字(准考证后4位)且其后为中文姓名
        cand4 = None
        for ci, c in enumerate(cells):
            if re.fullmatch(r'\d{4}', c) and ci + 1 < len(cells) and \
                    re.fullmatch(r'[一-鿿·]{2,4}', cells[ci + 1] or ''):
                cand4 = ci
                break
        if cand4 is None:
            continue
        major = cells[0] if cells[0] and not re.fullmatch(r'\d+', cells[0]) else ''
        if major and ('专业' not in major or True):
            if re.search(r'[一-鿿]', major) and major not in ('备注',):
                last_major = major
        if not last_major:
            continue
        fushi_cnt[last_major] = fushi_cnt.get(last_major, 0) + 1

# ---- 录取端: 文本行驱动 ----
lqls = pdf_text_lines(LUQU)
luqu = {}   # (院系, 专业) -> count
cur_college, cur_group = '', ''
i = 0
CAND15 = re.compile(r'^10271\d{10}$')
while i < len(lqls):
    pno, ln = lqls[i]
    m = re.match(r'^(.+?)\s*专业\s*2026\s*年硕士全国统考复试考生拟录取名单公示', ln)
    if m:
        # 前一行是院系名
        cur_college = ''
        for j in range(i - 1, max(0, i - 4), -1):
            t2 = lqls[j][1]
            if t2 not in ('录取院系所名称:', '录取分组:') and not re.match(r'^\d', t2):
                cur_college = t2
                break
        cur_group = m.group(1).strip()
        i += 1
        continue
    if CAND15.match(ln):
        if not cur_group:
            problems.append(f'无专业上下文的考生行 p{pno}: {ln}')
        else:
            k = (cur_college, cur_group)
            luqu[k] = luqu.get(k, 0) + 1
    i += 1

print('复试专业数:', len(fushi_cnt), '复试合计:', sum(fushi_cnt.values()))
print('录取组数:', len(luqu), '录取合计:', sum(luqu.values()))

# 配对: 录取端按专业名 ↔ 复试端专业名(复试端无学院维度, 同名专业跨学院先合并)
from collections import defaultdict
by_major = defaultdict(lambda: {'cs': [], 'cnt': 0})
for (college, major), cnt in sorted(luqu.items()):
    by_major[major]['cs'].append(college)
    by_major[major]['cnt'] += cnt
agg = {}
unmatched = []
for major, info in sorted(by_major.items()):
    colleges, cnt = info['cs'], info['cnt']
    college = colleges[0] if len(colleges) == 1 else '/'.join(colleges)
    fs = fushi_cnt.get(major)
    if fs is None:
        # 尝试去括号/空格归一
        alt = {re.sub(r'[（）()]', '', k): v for k, v in fushi_cnt.items()}
        fs = alt.get(re.sub(r'[（）()]', '', major))
    if fs is None:
        unmatched.append((college, major, cnt))
        continue
    if cnt > fs:
        problems.append(f'录取>复试 {college}/{major} 复试{fs}/录取{cnt}')
        continue
    if len(colleges) > 1:
        problems.append(f'同名专业跨学院合并: {major} {colleges} 复试{fs}/录取{cnt}')
    agg[(college, '', major, '')] = {'fushi': fs, 'luqu': cnt,
                                     'luqu_tiaoji': 0, 'luqu_unknown_id': 0}
for u in unmatched:
    problems.append(f'复试端无对应专业: {u}')

# 复试端有但录取端无的专业(该专业一志愿无录取 → 不产出行)
only_fs = [k for k in fushi_cnt if k not in {m for (_, m) in luqu}]
for k in only_fs:
    problems.append(f'复试端有但录取端未见(或一志愿0录取): {k} 复试{fushi_cnt[k]}')

tf = sum(a['fushi'] for a in agg.values())
tl = sum(a['luqu'] for a in agg.values())
meta = {
    'site': 'yz.shisu.edu.cn',
    'label': '上海外国语大学2026年硕士统考一志愿复试名单+一志愿拟录取名单公示(校级双端)',
    'article_url': PAGE_LQ,
    'title': '上海外国语大学2026年硕士全国统考复试一志愿考生拟录取名单公示',
    'file': '复录比管线/原始件/上海外国语大学/',
}
scope = (f'复录比=一志愿复试人数÷一志愿拟录取。复试端=校级一志愿复试名单表1(按专业计数,'
         f'表2少干/表3士兵专项已剔除); 录取端=校级一志愿拟录取名单(不含专项计划,'
         f'考生编号前5位=10271校验); MBA/MPA由专门中心另行组织两端均不含; 按专业名配对。'
         f'复试{tf}/一志愿录取{tl}。')
path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG_NO, scope)
log_source(SCHOOL, [
    f'{PAGE_FS} | 一志愿复试名单(表1统考,表2/3专项剔除)',
    f'{PAGE_LQ} | 一志愿拟录取名单公示(不含专项)',
    f'复试专业{len(fushi_cnt)}个/{sum(fushi_cnt.values())}人; 录取组{len(luqu)}/{sum(luqu.values())}人; 产出{n}行'])
out_json(SCHOOL, {'fushi_cnt': fushi_cnt,
                  'luqu': {f'{c}|{m}': v for (c, m), v in luqu.items()},
                  'problems': problems,
                  'totals': {'fushi': tf, 'admit': tl}, 'mig': MIG_NO, 'rows': n})
print(f'migration: {path} rows={n} 复试{tf} 录取{tl}')
for p in problems[:40]:
    print('PROBLEM:', p)
