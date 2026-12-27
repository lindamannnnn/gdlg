#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""上海大学 2026 复录比推算 adapter（迁移号 0164）。
路线 c：录取端=全校拟录取名单 PDF(不含推免,8614公示附件,4220人,含学院/代码/学习形式)；
       复试端=各学院一志愿复试名单(8院内联HTML/直链PDF,按编号锚点扫描,跨页免疫)。
口径：复试人数与统考录取均限考生编号前5位=10280(一志愿)；调剂剔除。
粒度：学院级（名单页多无专业代码列）。质量红线：统考录取>复试的组不产出记 problems。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (pdf_text_lines, verify, emit_migration, out_json,
                      log_source, is_tiaoji)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '上海大学')
SCHOOL, CODE, MIG = '上海大学', '10280', 164

CAND = re.compile(r'(1\d{14})')
CODE6 = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')

problems, notes = [], []

# ---------- 1) 录取端 ----------
def parse_admit():
    lines = [ln for _, ln in pdf_text_lines(os.path.join(RAW, '拟录取名单_8614.pdf'))]
    toks = []
    for ln in lines:
        toks.extend(t for t in re.split(r'\s+', ln) if t)
    recs, i = [], 0
    while i < len(toks):
        t = toks[i]
        if re.fullmatch(r'1\d{14}', t):
            j = i + 1
            try:
                name, xl, dir_, college, code, major = toks[j:j + 6]
            except ValueError:
                i += 1
                continue
            if CODE6.match(code) and xl in ('学术型', '专业学位') and '制' in dir_:
                recs.append(dict(cand=t, name=name, dir=dir_, college=college,
                                 code=code, major=major))
                i = j + 6
                continue
        i += 1
    return recs

admit = parse_admit()
notes.append(f'录取端: 全校拟录取名单 {len(admit)} 人(不含推免)')

# ---------- 2) 复试端 ----------
FUSHI = {
    '理学院': ['fushi_理学院_scicol.shu.edu.cn_PDF1_20260326-61.pdf.pdf'],
    '力学与工程科学学院': ['fushi_力学与工程科学学院_E76C7B135A6B16251836D_1A09D696_2BF4C.pdf.pdf'],
    '材料科学与工程学院': ['fushi_材料科学与工程学院_mat.shu.edu.cn_info_1019_26808.htm.html'],
    '计算机工程与科学学院': ['fushi_计算机工程与科学学院_cs.shu.edu.cn_info_1081_50371.htm.html'],
    '未来技术学院（人工智能研究院）': ['fushi_未来技术学院（人工智能研究院）_ai.shu.edu.cn_info_1087_3748.htm.html'],
    '医学院': ['fushi_医学院_medicine.shu.edu.cn_info_1054_16287.htm.html'],
    '文化遗产与信息管理学院': ['fushi_文化遗产与信息管理学院_schim.shu.edu.cn_info_1375_12593.htm.html'],
    '马克思主义学院': ['fushi_马克思主义学院_mkszyxy.shu.edu.cn_info_1129_80044.htm.html'],
}

def flat_tokens(path):
    if path.lower().endswith('.pdf'):
        toks = []
        for _, ln in pdf_text_lines(path):
            toks.extend(t for t in re.split(r'\s+', ln) if t)
        return toks
    h = open(path, encoding='utf-8', errors='ignore').read()
    h = re.sub(r'<script[\s\S]*?</script>|<style[\s\S]*?</style>', ' ', h)
    h = re.sub(r'<[^>]+>', ' ', h).replace('&nbsp;', ' ').replace('\xa0', ' ')
    return [t for t in re.split(r'\s+', h) if t]

def norm_tokens(tokens):
    """把粘连在其他字符里的15位编号拆出。"""
    out = []
    for t in tokens:
        m = CAND.search(t)
        if m and t != m.group(1):
            if t[:m.start()]:
                out.append(t[:m.start()])
            out.append(m.group(1))
            if t[m.end():]:
                out.append(t[m.end():])
        else:
            out.append(t)
    return out

fushi_rows, tiaoji_fushi = [], 0
for college, files in FUSHI.items():
    seen_c = set()
    cnt = 0
    for fn in files:
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            problems.append(f'{college}: 缺文件 {fn}')
            continue
        toks = norm_tokens(flat_tokens(p))
        raw_n = sum(1 for t in toks if re.fullmatch(r'1\d{14}', t))
        for i, t in enumerate(toks):
            if not re.fullmatch(r'1\d{14}', t):
                continue
            win = ''.join(toks[max(0, i - 6):i + 8])
            if ('缺考' in win or '放弃' in win or '未参加' in win) and '免初试' not in win:
                continue
            if t[:5] != CODE:
                tiaoji_fushi += 1
                continue
            if t in seen_c:
                continue
            seen_c.add(t)
            fushi_rows.append({'college': college, 'code': '', 'major': '',
                               'direction': '', 'cand': t, 'kind': '复试', 'note': ''})
            cnt += 1
        notes.append(f'复试端 {college} [{fn[:30]}]: 编号{raw_n} → 一志愿有效{cnt}')

# ---------- 3) 聚合（学院级） ----------
agg = {}
seen = set()

def put(college, cand, kind):
    key = (college, '', '', '')
    a = agg.setdefault(key, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0})
    dk = (kind, cand, key)
    if dk in seen:
        return
    seen.add(dk)
    if kind == '复试':
        a['fushi'] += 1
    else:
        a['luqu'] += 1
        tj = is_tiaoji(cand, CODE)
        if tj is True:
            a['luqu_tiaoji'] += 1
        elif tj is None:
            a['luqu_unknown_id'] += 1

for r in fushi_rows:
    put(r['college'], r['cand'], '复试')
for r in admit:
    put(r['college'], r['cand'], '拟录取')

# 只保留复试端覆盖到的学院
covered = {k[0] for k in agg}
for c in sorted(covered):
    has_f = any(k[0] == c and v['fushi'] > 0 for k, v in agg.items())
    if not has_f:
        for k in [k for k in agg if k[0] == c]:
            problems.append(f'红线 {c}: 复试端缺失(统考录取{agg[k]["luqu"] - agg[k]["luqu_tiaoji"]}), 该学院不产出')
            del agg[k]

# 质量红线
for key in list(agg.keys()):
    a = agg[key]
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        problems.append(f'红线 {key[0]}: 统考录取{tongkao}>复试{a["fushi"]}, 复试端不全, 该组不产出')
        del agg[key]
    elif tongkao <= 0:
        problems.append(f'{key[0]}: 统考录取{tongkao}<=0(全调剂?), 该组不产出')
        del agg[key]

probs2, report = verify(agg, SCHOOL)
problems.extend(probs2)

# 缺失学院说明
all_col = sorted({r['college'] for r in admit})
miss = [c for c in all_col if c not in {k[0] for k in agg}]
problems.append('复试端缺失学院(附件验证码墙/404/扫描件): ' + '、'.join(miss))

path, nrows = emit_migration(SCHOOL, CODE, agg, {
    'site': '上海大学研究生招生信息网',
    'label': '上海大学2026年硕士研究生拟录取名单公示(8614)+各学院一志愿复试名单',
    'article_url': 'https://yjszs.shu.edu.cn/info/1004/8614.htm',
    'title': '上海大学2026年硕士研究生拟录取名单公示(不含推免生)',
    'file': '复录比管线/原始件/上海大学/',
}, MIG, scope_extra='录取端=全校拟录取名单PDF(不含推免,4220人,含学院/专业代码/学习形式);'
                    '复试端=各学院一志愿复试名单(8院HTML内联/直链PDF,编号锚点扫描);'
                    '两端均限编号前5位=10280(一志愿),调剂已剔除;学院级粒度;'
                    '微电子/机电/环化等学院名单附件为VSB验证码下载无法获取')

out_json(SCHOOL, {'notes': notes, 'problems': problems, 'report': report,
                  'tiaoji_fushi_excluded': tiaoji_fushi, 'rows': nrows,
                  'groups': {str(k): v for k, v in agg.items()}})
for ln in report + notes:
    print(ln)
for p in problems:
    print('PROBLEM:', p)
print('migration:', path, 'rows:', nrows)
log_source(SCHOOL, [f'[run] 0164 -> {nrows} rows'])
