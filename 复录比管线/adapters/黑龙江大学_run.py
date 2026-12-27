#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""黑龙江大学 2026 复录比推算 adapter（迁移号 0173）。

数据源：研究生院官网
  复试端+录取端 = 《一志愿复试成绩公示》pdf（单表双端，含录取意见列）
    +《一志愿退役大学生士兵专项计划复试成绩公示》pdf
  交叉校验 = 《2026年硕士研究生拟录取公示》pdf（含推免生，仅核对总数不入库）
行结构：考生编号/姓名/'001.学院'/'010101.专业'/'00.方向全日制<初试>'/成绩.../录取意见
意见取值：拟录取 / 差额复试暂不录取 / 复试不合格 / 缺考(不计入复试人数)
文本流编号锚点解析，跨页免疫。调剂录取不在一志愿公示内（天然剔除）。
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, is_tiaoji, verify, emit_migration, out_json, log_source

SCHOOL, CODE, MIG = '黑龙江大学', '10212', 173
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

CAND = re.compile(r'^(1\d{14})$')
COL_RE = re.compile(r'^(\d{3})\.(.+)$')
MAJ_RE = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)\.(.+)$')
DIR_RE = re.compile(r'(非全日制|全日制)')
OPINIONS = ('拟录取', '差额复试暂不录取', '复试不合格', '缺考')
problems, notes = [], []

rows = []
for fn in ['一志愿复试成绩公示.pdf', '一志愿士兵计划复试成绩.pdf']:
    toks = [ln for _, ln in pdf_text_lines(os.path.join(RAW, fn))]
    n_cand = n_admit = n_absent = n_noop = 0
    for i, t in enumerate(toks):
        if not CAND.match(t):
            continue
        seq = toks[i + 1: i + 10]
        college = code = major = ''
        direction = ''
        opinion = ''
        for j, x in enumerate(seq):
            cm = re.match(r'^(\d{3})\.([\u4e00-\u9fff、（）()]+?)(\d{6}|\d{4}[A-Z]\d)\.(.+)$', x)
            if cm and not code:
                college, code, major = cm.group(2).strip(), cm.group(3), cm.group(4).strip()
                continue
            m = COL_RE.match(x)
            if m and not college and not re.search(r'\d{6}', x):
                college = m.group(2).strip()
                continue
            m2 = MAJ_RE.match(x)
            if m2 and not code:
                code, major = m2.group(1), m2.group(2).strip()
                continue
            if not direction and DIR_RE.search(x):
                direction = '非全日制' if '非全' in x else '全日制'
            for op in OPINIONS:
                if op in x:
                    opinion = op
        n_cand += 1
        if opinion == '缺考':
            n_absent += 1
            continue
        if not code:
            n_noop += 1
            problems.append(f'{fn} 无法定位专业: {t} 上下文={seq[:6]}')
            continue
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': direction, 'cand': t, 'kind': '复试', 'note': ''})
        if opinion == '拟录取':
            n_admit += 1
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': t, 'kind': '拟录取', 'note': ''})
        elif not opinion:
            n_noop += 1
    notes.append(f'{fn}: 复试{n_cand}(缺考剔除{n_absent}) 拟录取{n_admit} 无意见标记{n_noop}')

# ---------- 交叉校验：拟录取公示 PDF ----------
toks = [ln for _, ln in pdf_text_lines(os.path.join(RAW, '拟录取公示.pdf'))]
cands = [t for t in toks if CAND.match(t)]
own = sum(1 for c in cands if c.startswith(CODE))
tm = sum(1 for t in toks if '推免' in t)
notes.append(f'交叉校验 拟录取公示.pdf: 编号行{len(cands)}(本校{own}) 推免标记行约{tm}')

# ---------- 聚合 ----------
agg, seen = {}, set()
for r in rows:
    key = (r['college'], r['code'], r['major'], r['direction'])
    a = agg.setdefault(key, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0})
    dk = (r['kind'], r['cand'], key)
    if dk in seen:
        continue
    seen.add(dk)
    if r['kind'] == '复试':
        a['fushi'] += 1
    else:
        a['luqu'] += 1
        tj = is_tiaoji(r['cand'], CODE)
        if tj is True:
            a['luqu_tiaoji'] += 1
        elif tj is None:
            a['luqu_unknown_id'] += 1

# 红线
drop = []
for key, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        drop.append(key)
        problems.append(f'红线 {key}: 统考录取{tongkao}>复试{a["fushi"]}, 该组不产出')
for key in drop:
    del agg[key]

probs2, report = verify(agg, SCHOOL)
problems.extend(probs2)
path, nrows = emit_migration(SCHOOL, CODE, agg, {
    'site': '黑龙江大学研究生院',
    'label': '黑龙江大学2026年硕士研究生一志愿复试成绩公示(含录取意见,单表双端)',
    'article_url': 'https://yjsy.hlju.edu.cn/info/1009/10084.htm',
    'title': '黑龙江大学2026年硕士研究生一志愿考生复试成绩公示',
    'file': '复录比管线/原始件/黑龙江大学/',
}, MIG, scope_extra='一志愿复试成绩公示单表双端(录取意见列),缺考行已剔除;'
                    '调剂录取不在一志愿公示范围内(天然剔除);推免生另榜公示未计入')
out_json(SCHOOL, {'notes': notes, 'problems': problems, 'report': report, 'rows': nrows,
                  'groups': {str(k): v for k, v in agg.items()}})
for ln in report + notes:
    print(ln)
for p in problems:
    print('PROBLEM:', p)
print('migration:', path, 'rows:', nrows)
log_source(SCHOOL, [
    'https://yjsy.hlju.edu.cn/info/1009/10084.htm | 一志愿复试成绩公示(附件1+附件2士兵计划)',
    'https://yjsy.hlju.edu.cn/info/1009/10185.htm | 拟录取公示(交叉校验用)',
    f'[run] 0173 -> {nrows} rows'])
