#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""青海大学 2026 复录比推算 adapter（迁移号 0170）。

复试端：校级通知附件1 rar → 16 个学院 rar → 每专业 xlsx
        （表头：考生编号/报考院系码/报考院系/报考专业码/报考专业...）+ 附件2少数民族照顾名单 xlsx
录取端：一志愿拟录取名单.pdf + 调剂拟录取名单.pdf（研究生院官网）
解析：xlsx 表头映射；PDF 用文本流编号锚点（跨页免疫）。
红线：统考录取>复试的专业组不产出，记 problems。
"""
import os, re, sys, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_xlsx_rows, pdf_text_lines, is_tiaoji, verify,
                      emit_migration, out_json, log_source)

SCHOOL, CODE, MIG = '青海大学', '10743', 170
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

CAND = re.compile(r'^(1\d{14})$')
CODE6 = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')
CJK = re.compile(r'^[\u4e00-\u9fff·、（）()]+$')
problems, notes = [], []

# ---------- 1) 复试端：各学院 xlsx ----------
fushi_rows = []
xlsx_files = sorted(glob.glob(os.path.join(RAW, 'rar_out', '**', '*.xlsx'), recursive=True))
xls_old = glob.glob(os.path.join(RAW, 'rar_out', '**', '*.xls'), recursive=True)
for f in xls_old:
    problems.append(f'老格式xls无法解析: {os.path.relpath(f, RAW)}')
# 附件2 少数民族照顾名单
xlsx_files.append(os.path.join(RAW, '少数民族照顾复试名单.xlsx'))

n_no_header = 0
for f in xlsx_files:
    try:
        rows = parse_xlsx_rows(f)
    except Exception as e:
        problems.append(f'xlsx解析失败 {os.path.relpath(f, RAW)}: {e}')
        continue
    # 找表头行
    hi = None
    for i, r in enumerate(rows[:6]):
        if any('考生编号' in c for c in r):
            hi = i
            break
    if hi is None:
        # 无表头：文本锚点兜底
        n_no_header += 1
        for r in rows:
            joined = r
            for j, c in enumerate(r):
                if CAND.match(c):
                    # 在同行找院系/专业码/专业
                    code = next((x for x in r if CODE6.match(x)), '')
                    major = ''
                    if code:
                        ci = r.index(code)
                        if ci + 1 < len(r):
                            major = r[ci + 1]
                    college = ''
                    for x in r:
                        if '学院' in x and '大学' not in x:
                            college = x
                            break
                    fushi_rows.append({'college': college, 'code': code, 'major': major,
                                       'direction': '', 'cand': c, 'kind': '复试', 'note': ''})
                    break
        continue
    hdr = rows[hi]

    def col(exact, *fallback_kws):
        for j, h in enumerate(hdr):
            if h.strip() == exact:
                return j
        for j, h in enumerate(hdr):
            if any(k in h for k in fallback_kws):
                return j
        return None
    ci_cand = col('考生编号', '准考证')
    ci_college = col('报考院系', '院系名称')
    ci_code = col('报考专业码', '专业代码', '专业码')
    ci_major = col('报考专业', '专业名称')
    cnt = 0
    for r in rows[hi + 1:]:
        cand = ''
        if ci_cand is not None and ci_cand < len(r) and CAND.match(r[ci_cand]):
            cand = r[ci_cand]
        else:
            for c in r:
                if CAND.match(c):
                    cand = c
                    break
        if not cand:
            continue
        college = r[ci_college] if ci_college is not None and ci_college < len(r) else ''
        code = r[ci_code] if ci_code is not None and ci_code < len(r) else ''
        major = r[ci_major] if ci_major is not None and ci_major < len(r) else ''
        fushi_rows.append({'college': college.strip(), 'code': code.strip(),
                           'major': re.sub(r'\s+', '', major), 'direction': '',
                           'cand': cand, 'kind': '复试', 'note': ''})
        cnt += 1
    notes.append(f'复试 {os.path.relpath(f, RAW)}: {cnt} 人')
if n_no_header:
    notes.append(f'{n_no_header} 个xlsx无表头走文本锚点兜底')

# ---------- 2) 录取端：一志愿 + 调剂拟录取 PDF（文本流锚点） ----------
luqu_rows = []
for fn in ['一志愿拟录取名单.pdf', '调剂拟录取名单.pdf']:
    lines = pdf_text_lines(os.path.join(RAW, fn))
    toks = [ln for _, ln in lines]
    cnt = 0
    for i, t in enumerate(toks):
        if not CAND.match(t):
            continue
        # cand -> 姓名 -> 院系码(3位) -> 院系 -> 专业码(6位) -> 专业
        college, code, major = '', '', ''
        seq = toks[i + 1: i + 8]
        for j, x in enumerate(seq):
            if re.fullmatch(r'\d{3}', x) and j + 2 < len(seq) and CODE6.match(seq[j + 2]):
                college = seq[j + 1]
                code = seq[j + 2]
                if j + 3 < len(seq):
                    major = seq[j + 3]
                break
        if not code:
            problems.append(f'{fn} 无法定位专业: {t} 上下文={seq}')
            continue
        luqu_rows.append({'college': college, 'code': code, 'major': major,
                          'direction': '', 'cand': t, 'kind': '拟录取',
                          'note': 'tiaoji' if '调剂' in fn else ''})
        cnt += 1
    notes.append(f'录取端 {fn}: {cnt} 人')

# ---------- 3) 聚合 ----------
agg, seen = {}, set()
for r in fushi_rows + luqu_rows:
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
        tj = True if r.get('note') == 'tiaoji' else is_tiaoji(r['cand'], CODE)
        if tj is True:
            a['luqu_tiaoji'] += 1
        elif tj is None:
            a['luqu_unknown_id'] += 1

# 红线：统考录取>复试 → 不产出
drop = []
for key, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        drop.append(key)
        problems.append(f'红线 {key}: 统考录取{tongkao}>复试{a["fushi"]}, 复试端缺失(名单未覆盖), 该组不产出')
for key in drop:
    del agg[key]

probs2, report = verify(agg, SCHOOL)
problems.extend(probs2)
path, nrows = emit_migration(SCHOOL, CODE, agg, {
    'site': '青海大学研究生院',
    'label': '青海大学2026年硕士研究生第一志愿复试名单+拟录取名单(一志愿/调剂)',
    'article_url': 'https://yjs.qhu.edu.cn//tzgg1/cd9a726b77474c058858270645216740.htm',
    'title': '关于公布青海大学2026年硕士研究生招生第一志愿考生复试名单的通知',
    'file': '复录比管线/原始件/青海大学/',
}, MIG, scope_extra='复试端=校级附件1各学院分专业xlsx(16学院)+附件2少数民族照顾名单;'
                    '录取端=一志愿拟录取名单pdf+调剂拟录取名单pdf,'
                    '调剂按考生编号前5位!=10743剔除;名单无学习方式列,不区分全日制/非全')
out_json(SCHOOL, {'notes': notes, 'problems': problems, 'report': report, 'rows': nrows,
                  'groups': {str(k): v for k, v in agg.items()}})
for ln in report:
    print(ln)
for p in problems:
    print('PROBLEM:', p)
print('migration:', path, 'rows:', nrows)
log_source(SCHOOL, [
    'https://yjs.qhu.edu.cn//tzgg1/cd9a726b77474c058858270645216740.htm | 一志愿复试名单通知(附件1rar/附件2xlsx)',
    'https://yjs.qhu.edu.cn/docs/2026-04/42f19b9ad2ec4afa8b307d570cdafb86.pdf | 一志愿拟录取名单',
    'https://yjs.qhu.edu.cn/docs/2026-04/df559388869b4f7184e16ae08b23951a.pdf | 调剂拟录取名单',
    f'[run] 0170 -> {nrows} rows'])
