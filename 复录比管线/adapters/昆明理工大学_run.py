#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""昆明理工大学 2026 复录比推算 adapter（迁移号 0172）。

复试端：附件1《2026年硕士研究生一志愿考生复试名单》pdf（校级，222页）
录取端：《2026年硕士研究生拟录取公示名单》pdf（校级，423页，5652人，不含推免）
两附件均在官网 download.jsp 验证码墙后（本次已人工识别验证码下载，原始件留档）。
文本流编号锚点解析（跨页/续页免疫）；学院名/专业名跨token拼接。
统考录取=拟录取中考生编号前5位=10674者；其余记调剂剔除。
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, is_tiaoji, verify, emit_migration, out_json, log_source

SCHOOL, CODE, MIG = '昆明理工大学', '10674', 172
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

CAND = re.compile(r'^(1\d{14})$')
CODE6 = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')
STOPS = {'非定向就业', '定向就业', '全日制', '非全日制', '定向', '非定向',
         '全日制非定向就业', '全日制定向就业', '非全日制定向就业', '非全日制非定向就业'}
CJK = re.compile(r'^[\u4e00-\u9fff·、（）()\-—]+$')
problems, notes = [], []


def scan(toks):
    """编号锚点扫描 → [{cand, college, code, major, direction}]"""
    out = []
    for i, t in enumerate(toks):
        if not CAND.match(t):
            continue
        seq = toks[i + 1: i + 14]
        college = code = major = direction = ''
        # 院系码 → 院系(1~2个CJK token) → 专业码 → 专业(1~3 token) → 停止词
        ci = None
        for j, x in enumerate(seq[:4]):
            if re.fullmatch(r'\d{3}', x):
                ci = j
                break
        if ci is None:
            continue
        # 专业码
        ki = None
        for j in range(ci + 1, min(ci + 5, len(seq))):
            if CODE6.match(seq[j]):
                ki = j
                break
        if ki is None:
            continue
        college = ''.join(seq[ci + 1: ki]).strip()
        code = seq[ki]
        mparts = []
        for x in seq[ki + 1:]:
            if x in STOPS or re.fullmatch(r'[\d.]+', x):
                break
            if CJK.match(x):
                mparts.append(x)
            if len(mparts) >= 3:
                break
        major = ''.join(mparts).strip('、（）()')
        # 拟录取侧专业名可能粘连学习方式+类别：'肿瘤学全日制非定向就业'/'...全日制非定向'
        major = re.sub(r'(非?全日制)(非?定向(就业|就)?)?$', '', major)
        # 括注专项/说明差异（两端写法不一）：统一去掉括注
        major = re.sub(r'[（(].*$', '', major).strip('、 ')
        for x in seq[ki + 1:]:
            if '非全' in x:
                direction = '非全日制'
                break
            if '全日制' in x:
                direction = '全日制'
                break
        if not college or not re.search(r'[\u4e00-\u9fff]', college):
            college = ''
        out.append({'cand': t, 'college': college, 'code': code,
                    'major': major, 'direction': direction})
    return out


rows = []
for fn, kind in [('一志愿复试名单.pdf', '复试'), ('拟录取名单.pdf', '拟录取')]:
    toks = [ln for _, ln in pdf_text_lines(os.path.join(RAW, fn))]
    recs = scan(toks)
    n_bad = 0
    for r in recs:
        if not r['code']:
            n_bad += 1
            continue
        rows.append({'college': r['college'], 'code': r['code'], 'major': r['major'],
                     'direction': r['direction'], 'cand': r['cand'], 'kind': kind, 'note': ''})
    notes.append(f'{fn}: {len(recs)} 人(缺代码{n_bad})')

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

# direction 归并：同学院同代码下 '' 组并入唯一非空 direction 组
by_cc = {}
for (c, code, m, d) in agg:
    by_cc.setdefault((c, code), set()).add(d)
for key in list(agg.keys()):
    c, code, m, d = key
    if d == '' and len(by_cc.get((c, code), set())) > 1:
        ds = [x for x in by_cc[(c, code)] if x]
        if len(set(ds)) == 1:
            tgt = next((k for k in agg if k[0] == c and k[1] == code and k[3] == ds[0]), None)
            if tgt and tgt != key:
                for k2 in agg[tgt]:
                    agg[tgt][k2] += agg[key][k2]
                del agg[key]
                notes.append(f'{c} {code}: direction空白组并入{ds[0]}')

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
    'site': '昆明理工大学研究生院',
    'label': '昆明理工大学2026年硕士研究生一志愿复试名单+拟录取公示名单',
    'article_url': 'https://www.kmust.edu.cn/info/1166/56400.htm',
    'title': '昆明理工大学关于公布2026年硕士研究生招生复试分数线及复试名单的通知',
    'file': '复录比管线/原始件/昆明理工大学/',
}, MIG, scope_extra='复试端=校级一志愿考生复试名单pdf(附件1);录取端=校级拟录取公示名单pdf(5652人,不含推免);'
                    '调剂按考生编号前5位!=10674剔除')
out_json(SCHOOL, {'notes': notes, 'problems': problems, 'report': report, 'rows': nrows,
                  'groups': {str(k): v for k, v in agg.items()}})
for ln in report + notes:
    print(ln)
for p in problems:
    print('PROBLEM:', p)
print('migration:', path, 'rows:', nrows)
log_source(SCHOOL, [
    'https://www.kmust.edu.cn/info/1166/56400.htm | 复试分数线及一志愿复试名单通知(附件1pdf, download.jsp验证码墙,已人工识别下载)',
    'https://www.kmust.edu.cn/info/1166/56845.htm | 拟录取名单公示(pdf, 同上)',
    f'[run] 0172 -> {nrows} rows'])
