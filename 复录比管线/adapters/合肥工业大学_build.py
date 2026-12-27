#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合肥工业大学 2026 复录比 · 离线重建（基于已下载附件，迁移号 0133）。
相对 run.py 的改进：
- PDF 页对齐「专业代码及名称」段映射（wgyxy/qjxy 等按段切专业）；
- maths/jjxy 等单专业文件用附件名补专业与学习方式；
- 无表头续页表继承上一段专业（跨页续页检查已人工核：wgyxy 第2页续 055101）。
仅读取 原始件/合肥工业大学/ 本地文件，零网络。"""
import os, re, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, pdf_text_lines, aggregate, verify,
                      emit_migration, out_json, log_source, CAND_RE2)

SCH = '合肥工业大学'
CODE = '10359'
MIG = 133
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

CNAME = {'jjxy': '经济学院', 'ea': '电气与自动化工程学院', 'yqkx': '仪器科学与光电工程学院',
         'jxxy': '机械工程学院', 'mse': '材料科学与工程学院', 'civil': '土木与水利工程学院',
         'mbampa': 'MBA MPA管理中心', 'mks': '马克思主义学院', 'spysw': '食品与生物工程学院',
         'maths': '数学学院', 'qjxy': '汽车与交通工程学院', 'wgyxy': '外国语学院',
         'geoscience': '资源与环境工程学院', 'wfxy': '文法学院', 'wdzxy': '微电子学院',
         'hgxy': '化学与化工学院', 'som': '管理学院'}
# 附件名已知的单专业文件：sub_idx -> (专业, 方向)
FILE_HINT = {
    ('jjxy', 0): ('理论经济学', ''), ('jjxy', 1): ('应用经济学', ''),
    ('jjxy', 2): ('国际商务', ''), ('jjxy', 3): ('金融', ''),
    ('maths', 0): ('数学', '全日制'), ('maths', 1): ('应用统计', '非全日制'),
    ('maths', 2): ('网络与信息安全', '非全日制'),
}
SKIP = {'civil'}  # 扫描件无文字层

problems, rows_all = [], []
SEC_RE = re.compile(r'专业代码及名称[：:]\s*\(?(\d{6}|\d{4}Z\d|\d{5}[A-Z]\d)\)?\s*([^\d\s][^，。；]{1,25}?)\s*$')


def norm(s):
    return re.sub(r'\s+', '', s or '')


YES = {'是', '拟录取', '同意拟录取', '录取', '同意录取', '同意'}
NO_KW = ('否', '不录取', '不予', '未录取', '淘汰', '不通过')


def parse_pdf(path, college, fmajor='', fdir=''):
    import pymupdf
    doc = pymupdf.open(path)
    # 段标记：按 (页, y坐标) 排序，文本块级匹配
    markers = []  # (page, y0, code, major)
    for pno, page in enumerate(doc):
        for b in page.get_text('blocks'):
            txt = norm(b[4])
            m = SEC_RE.search(txt)
            if m:
                markers.append((pno, b[1], m.group(1), norm(m.group(2))))
    markers.sort()
    tabs = []  # (page, y0, table)
    for pno, page in enumerate(doc):
        try:
            found = page.find_tables()
        except Exception:
            continue
        for t in found:
            data = [[(c or '').strip() for c in row] for row in t.extract()]
            if data:
                tabs.append((pno, t.bbox[1], data))
    tabs.sort(key=lambda x: (x[0], x[1]))
    if not tabs:
        return [], False
    # 每表配段：同页上方最近标记，否则上一页末尾标记
    def section_for(tp, ty):
        cand = [m for m in markers if (m[0] < tp) or (m[0] == tp and m[1] < ty)]
        return cand[-1] if cand else (markers[0] if markers else None)
    out = []
    cand_rows = 0
    non_yes = 0
    inh = None
    cur_code, cur_major = '', fmajor
    last_sec = None
    for pno, ty, t in tabs:
        if not t:
            continue
        hi = None
        for i, r in enumerate(t[:6]):
            j = norm(''.join(r))
            if ('准考证' in j or '考生编号' in j) and '姓名' in j:
                hi = i
                break
        if hi is not None:
            for r0 in t[:hi]:
                m0 = SEC_RE.search(norm(''.join(r0)))
                if m0:
                    cur_code, cur_major = m0.group(1), norm(m0.group(2))
            header = [norm(c) for c in t[hi]]
            col = {'cand': None, 'code': None, 'major': None, 'mode': None, 'admit': None, 'note': None}
            for k, h in enumerate(header):
                if col['cand'] is None and ('准考证' in h or '考生编号' in h):
                    col['cand'] = k
                elif col['code'] is None and '专业代码' in h and '名称' not in h:
                    col['code'] = k
                elif col['major'] is None and h in ('专业名称', '专业', '报考专业', '拟录取专业', '录取专业'):
                    col['major'] = k
                elif col['mode'] is None and '学习方式' in h:
                    col['mode'] = k
                elif col['admit'] is None and (('是否' in h and '录取' in h) or h in ('拟录取', '录取结果', '录取情况')):
                    col['admit'] = k
                elif col['note'] is None and h in ('备注', '定向'):
                    col['note'] = k
            inh = col
            data = t[hi + 1:]
            if col['major'] is None and col['code'] is None:
                sec = section_for(pno, ty)
                if sec and sec is not last_sec:
                    last_sec = sec
                    cur_code, cur_major = sec[2], sec[3]
        elif inh and CAND_RE2.search(' '.join(t[0])):
            col = inh
            data = t  # 跨页续页：继承列映射与当前专业段
        else:
            j1 = norm(' '.join(' '.join(r) for r in t[:3]))
            m1 = SEC_RE.search(j1)
            if m1:
                cur_code, cur_major = m1.group(1), norm(m1.group(2))
            continue
        for r in data:
            line = norm(''.join(r))
            if not line:
                continue
            cand = None
            for c in r:
                m = CAND_RE2.search(c or '')
                if m:
                    cand = m.group(1)
                    break
            if not cand:
                m2 = SEC_RE.search(line)
                if m2:
                    cur_code, cur_major = m2.group(1), norm(m2.group(2))
                continue
            cand_rows += 1
            code = norm(r[col['code']]) if col['code'] is not None and col['code'] < len(r) else ''
            major = norm(r[col['major']]) if col['major'] is not None and col['major'] < len(r) else ''
            if not code and not major:
                code, major = cur_code, cur_major
            if not code:
                m3 = re.search(r'(\d{6}|\d{4}Z\d|\d{5}[A-Z]\d)', major)
                if m3:
                    code = m3.group(1)
                    major = major.replace(m3.group(1), '')
            if code and code in major:
                major = major.replace(code, '').strip('（）()')
            mode = norm(r[col['mode']]) if col['mode'] is not None and col['mode'] < len(r) else ''
            note = norm(r[col['note']]) if col['note'] is not None and col['note'] < len(r) else ''
            if '单独考试' in (major + note):
                cand_rows -= 1
                continue
            direction = '非全日制' if '非全' in (mode + note + major + fdir) else '全日制'
            major_c = re.sub(r'[（(](非全|单独).*?[）)]', '', major)
            admit_v = norm(r[col['admit']]) if col['admit'] is not None and col['admit'] < len(r) else ''
            if col['admit'] is None:
                out.append({'college': college, 'code': code, 'major': major_c,
                            'direction': direction, 'cand': cand, 'kind': '拟录取', 'note': note})
                continue
            is_yes = any(k in admit_v for k in YES) and not any(k in admit_v for k in NO_KW)
            if not is_yes:
                non_yes += 1
            out.append({'college': college, 'code': code, 'major': major_c,
                        'direction': direction, 'cand': cand, 'kind': '复试', 'note': ''})
            if is_yes:
                out.append({'college': college, 'code': code, 'major': major_c,
                            'direction': direction, 'cand': cand, 'kind': '拟录取', 'note': note})
    admit_only = cand_rows > 0 and non_yes == 0
    if admit_only:
        out = [r for r in out if r['kind'] == '拟录取']
    return out, admit_only


seen_files = sorted(glob.glob(os.path.join(RAW, 'att_*.pdf')))
for p in seen_files:
    fn = os.path.basename(p)
    m = re.match(r'att_([a-z]+)_(\d+)(?:_\d+)?\.pdf$', fn)
    if not m:
        continue
    sub, idx = m.group(1), int(m.group(2))
    if sub in SKIP:
        problems.append(f'{CNAME.get(sub, sub)}: 名单为扫描件无文字层，未解析')
        continue
    if os.path.getsize(p) == 0:
        problems.append(f'{CNAME.get(sub, sub)} {fn}: 下载为空（链接失效），跳过')
        continue
    cname = CNAME.get(sub, sub)
    fmajor, fdir = FILE_HINT.get((sub, idx), ('', ''))
    rows, admit_only = parse_pdf(p, cname, fmajor, fdir)
    n_a = sum(1 for r in rows if r['kind'] == '拟录取')
    n_f = sum(1 for r in rows if r['kind'] == '复试')
    print(f'[{cname}] {fn}: 复试{n_f} 录取{n_a} admit_only={admit_only}')
    if admit_only:
        problems.append(f'{cname} {fn}: 名单全为录取行（仅拟录取名单，无复试端），相关组不产出')
    rows_all.extend(rows)

agg = aggregate(rows_all, CODE)
bad = []
for k, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        bad.append((k, a['fushi'], tongkao))
for k, f, l in bad:
    problems.append(f'{k}: 统考录取{l} > 复试{f}（复试端不全/单端），该组不产出')
agg2 = {k: a for k, a in agg.items() if k not in {b[0] for b in bad}}

probs2, rep = verify(agg2, SCH)
problems.extend(probs2)
print(rep[0])
print('groups:', len(agg2), 'dropped:', len(bad))

src = {'site': 'hfut.edu.cn', 'label': '各学院2026硕士一志愿复试结果/拟录取名单公示',
       'article_url': 'https://yjszs.hfut.edu.cn/13533/list.htm',
       'title': '合肥工业大学各学院2026年硕士研究生招生考试一志愿复试结果公示（学院官网附件）',
       'file': '原始件/合肥工业大学/'}
path, n = emit_migration(SCH, CODE, agg2, src, MIG,
                         scope_extra='一志愿名单（无调剂混入）；单独考试行已剔除；'
                                     '双端判定：名单含未录取行方为双端，全录取名单按单端剔除')
print('migration:', path, 'rows:', n)
out_json(SCH, {'report': rep, 'problems': problems,
               'agg': {str(k): {kk: vv for kk, vv in a.items() if kk != 'names'}
                       for k, a in agg.items()}}, '聚合.json')
log_source(SCH, ['==== 2026 复录比离线重建（0133） ====', f'groups={len(agg2)} rows={n}'] + problems)
print('DONE', n)
