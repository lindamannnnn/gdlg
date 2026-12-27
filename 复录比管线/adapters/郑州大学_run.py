#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""郑州大学(10459) 2026 复录比推算。
复试端: 各学院一志愿复试名单 PDF (原始件/郑州大学/, 文件名=学院_slug, 剔除「调剂」文件)
录取端: 校级_2026硕士统考拟录取公示名单.pdf (133页, 锚点模式解析)
分组对齐: 拟录取 cand → (院系,专业代码,专业,学习方式); 复试 cand 命中拟录取表则精确归组,
          未命中按 (学院, 专业名归一化, 方向) 匹配同学院拟录取组。
质量红线: tongkao > fushi 的组不产出, 记 problems。
产出: migrations/0113_郑州大学2026复录比推算.py + 输出/郑州大学/聚合.json
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (pdf_text_lines, parse_any, aggregate, emit_migration,
                      out_json, log_source, CAND_RE2, CODE_RE, _norm)

SCH, CODE, MIG_NO = '郑州大学', '10459', 113
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

CAND = re.compile(r'^1\d{14}$')
NORM_KUOHAO = str.maketrans({'（': '(', '）': ')', '　': ' ', ' ': ''})

def norm(s):
    return (s or '').translate(NORM_KUOHAO).strip()

# ---------- 1. 录取端: 校级拟录取名单 ----------
def parse_admit(path):
    toks = [l for _, l in pdf_text_lines(path)]
    rows, cand2grp = [], {}
    i = 0
    while i < len(toks) - 5:
        if (re.fullmatch(r'\d{3}', toks[i]) and re.fullmatch(r'\d{6}', toks[i + 2] or '')
                and toks[i + 4] in ('全日制', '非全日制') and CAND.match(toks[i + 5] or '')):
            college, code, major, mode, cand = toks[i + 1], toks[i + 2], norm(toks[i + 3]), toks[i + 4], toks[i + 5]
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': mode, 'cand': cand, 'kind': '拟录取', 'note': ''})
            cand2grp[cand] = (college, code, major, mode)
            i += 6
        else:
            i += 1
    return rows, cand2grp

# ---------- 2. 复试端: 学院复试名单 ----------
HDR_KEYS = {'cand': ('考生编号', '准考证'), 'name': ('姓名',),
            'major': ('专业',), 'mode': ('学习方式', '学习形式'), 'note': ('备注', '说明')}

def map_header(header):
    col = {k: None for k in HDR_KEYS}
    for j, h in enumerate(header):
        h = _norm(h)
        for k, kws in HDR_KEYS.items():
            if col[k] is None and any(kw in h for kw in kws):
                if k == 'major' and not ('专业' in h):
                    continue
                col[k] = j
    return col if col['cand'] is not None else None

def parse_fushi_file(path, college):
    """表头驱动 + 跨页继承。返回 (rows, stats)。"""
    tables = parse_any(path)
    rows, inherited = [], None
    n_absent = 0
    for t in tables:
        hi = None
        for k, row in enumerate(t[:4]):
            if any('考生编号' in _norm(c) or '准考证' in _norm(c) for c in row):
                hi = k
                break
        if hi is not None:
            col = map_header([_norm(c) for c in t[hi]])
            if col is None:
                continue
            inherited = col
            data = t[hi + 1:]
        elif inherited is not None and t and CAND_RE2.search(' '.join(t[0] or [])):
            col, data = inherited, t
        else:
            continue
        cur_major, cur_mode = '', ''
        for r in data:
            m = CAND_RE2.search(' '.join(c or '' for c in r))
            if not m:
                # 行内专业列非空(合并单元格续行)则更新
                if col['major'] is not None and col['major'] < len(r) and _norm(r[col['major']]):
                    cur_major = _norm(r[col['major']])
                continue
            cand = m.group(1)
            def cell(k):
                j = col[k]
                return _norm(r[j]) if j is not None and j < len(r) else ''
            mj, md, note = cell('major'), cell('mode'), cell('note')
            if mj:
                cur_major = mj
            if md:
                cur_mode = md
            if '放弃' in note or '缺考' in note or '未参加' in note:
                n_absent += 1
                continue
            code, major = '', cur_major
            cm = CODE_RE.search(cur_major or '')
            if cm:
                code = cm.group(1)
                major = _norm((cur_major or '').replace(cm.group(0), ''))
            direction = '非全日制' if '非全' in cur_mode else '全日制'
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand, 'kind': '复试', 'note': note})
    return rows, {'tables': len(tables), 'rows': len(rows), 'absent': n_absent}

# 手工补录: 护理与健康学院_5514_内嵌PDF.pdf 为3页扫描件(无文本层),
# 已人工读图计数: p0=学硕护理学101100复试16人, p1-2=专硕护理105400复试34人(序号1-34连续)。
SUPPLEMENT = [
    ('护理与健康学院', '101100', '护理学', '全日制', 16),
    ('护理与健康学院', '105400', '护理', '全日制', 34),
]
# 已核实非名单文件(实施细则/进群通知), 跳过并记 problems
NOT_A_LIST = {
    '化工学院_5782_内嵌PDF.pdf': '化工学院内嵌PDF为复试录取工作实施细则,名单在download.jsp附件(验证码门需登录,不可过)',
    '考古与文化遗产学院_5527_内嵌PDF.pdf': '考古学院内嵌PDF为进群通知,名单在download.jsp附件(验证码门需登录,不可过)',
}

# ---------- 3. 主流程 ----------
def main():
    admit_path = os.path.join(RAW, '校级_2026硕士统考拟录取公示名单.pdf')
    admit_rows, cand2grp = parse_admit(admit_path)
    print(f'录取端: {len(admit_rows)} 条拟录取')
    # 学院归一化名 → 拟录取端院系名 (按出现集合)
    admit_colleges = sorted({r['college'] for r in admit_rows})
    # 拟录取组目录: (college, major_norm, direction) -> (college, code, major, direction)
    grp_dir = {}
    for r in admit_rows:
        grp_dir.setdefault((r['college'], norm(r['major']), r['direction']),
                           (r['college'], r['code'], r['major'], r['direction']))
    def college_match(slug):
        n = norm(re.sub(r'^\d+', '', slug))
        cands = [c for c in admit_colleges if norm(c) == n]
        if not cands:
            cands = [c for c in admit_colleges if n in norm(c) or norm(c) in n]
        return cands[0] if cands else re.sub(r'^\d+', '', slug)

    fushi_rows, stats, orphans = [], {}, {}
    for fn in sorted(os.listdir(RAW)):
        if not fn.lower().endswith(('.pdf', '.htm', '.html')) or fn.startswith('校级') or fn.startswith('索引页'):
            continue
        if '调剂' in fn:
            stats[fn] = 'skip:调剂复试名单(口径只取一志愿复试)'
            continue
        if fn in NOT_A_LIST:
            stats[fn] = 'skip:非名单文件'
            continue
        parts = fn.split('_')
        slug = parts[1] if fn.startswith('page_') and len(parts) > 1 else parts[0]
        college = college_match(slug)
        rows, st = parse_fushi_file(os.path.join(RAW, fn), college)
        stats[fn] = st
        fushi_rows.extend(rows)
    # 手工补录(扫描件读图计数)
    for college, code, major, mode, cnt in SUPPLEMENT:
        for k in range(cnt):
            fushi_rows.append({'college': college, 'code': code, 'major': major,
                               'direction': mode, 'cand': '', 'kind': '复试',
                               'name': f'扫描件人工计数{k + 1}', 'note': '扫描件人工计数'})
        stats[f'手工补录_{college}_{major}'] = {'rows': cnt}
    print(f'复试端: {len(fushi_rows)} 条 ({len(stats)} 来源)')

    problems0 = [NOT_A_LIST[k] for k in NOT_A_LIST]
    problems0.append('复试端缺口: 全校53个院系仅6院可获取复试名单; 40+学院复试名单附件走download.jsp验证码门, '
                     '2026-12-27该门createimage.jsp返回"您需要登录后才可访问系统"(站群认证升级), 无法过; '
                     '另7个学院页面404(材料/土木/水利交通/建筑/力安/橡塑/农学院)')

    # cand 精确归组 + 同学院同专业名归组
    fixed, unmatched = [], []
    for r in fushi_rows:
        g = cand2grp.get(r['cand'])
        if g:
            r['college'], r['code'], r['major'], r['direction'] = g
            fixed.append(r)
        else:
            key = (r['college'], norm(r['major']), r['direction'])
            g = grp_dir.get(key)
            if g:
                r['college'], r['code'], r['major'], r['direction'] = g
                fixed.append(r)
            else:
                unmatched.append(r)
    # 未匹配的复试行按原样保留(形成 luqu=0 的组, emit 时自动跳过, 这里统计)
    for r in unmatched:
        orphans.setdefault((r['college'], r['major'], r['direction']), 0)
        orphans[(r['college'], r['major'], r['direction'])] += 1

    all_rows = admit_rows + fixed + unmatched
    agg = aggregate(all_rows, CODE)
    # 质量红线: tongkao > fushi 的组剔除并记 problems
    problems, clean = [], {}
    problems.extend(problems0)
    for k, a in agg.items():
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tongkao > a['fushi']:
            problems.append(f'{k}: 统考录取{tongkao} > 复试{a["fushi"]} (拟录取{a["luqu"]}/调剂{a["luqu_tiaoji"]}), 复试端不全, 该组不产出')
        else:
            clean[k] = a
    path, n = emit_migration(SCH, CODE, clean, {
        'site': '郑州大学研究生招生网',
        'label': '郑州大学2026年硕士统考拟录取公示名单(校级)+各学院一志愿复试名单',
        'article_url': 'https://yz.zzu.edu.cn/info/1070/2379.htm',
        'title': '郑州大学2026年硕士研究生复试名单(学院)+统考拟录取公示名单(校级)',
        'file': '复录比管线/原始件/郑州大学/',
    }, MIG_NO, scope_extra='校级统考拟录取名单(已不含推免)按考生编号前5位!=10459剔除调剂;复试端为各学院一志愿复试名单,调剂复试未计入')
    tf = sum(a['fushi'] for a in clean.values())
    tl = sum(a['luqu'] for a in clean.values())
    ttj = sum(a['luqu_tiaoji'] for a in clean.values())
    report = [f'{SCH}: 复试{tf} / 拟录取{tl} (含可识别调剂{ttj}) → 统考录取{tl - ttj}, 全校复录比 {tf / max(1, tl - ttj):.2f}']
    out_json(SCH, {'stats': stats, 'problems': problems, 'report': report,
                   'orphans': {str(k): v for k, v in sorted(orphans.items())},
                   'mig': MIG_NO, 'rows': n,
                   'admit_total': len(admit_rows), 'fushi_total': len(fushi_rows)})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print(f'未录取复试生未归组: {len(unmatched)} 人, {len(orphans)} 组')
    print('migration:', path, 'rows:', n)
    log_source(SCH, [f'[run] 拟录取{len(admit_rows)}条 复试{len(fushi_rows)}条 -> {n}行 mig {MIG_NO:04d}',
                     'https://yz.zzu.edu.cn/info/1070/2379.htm (各学院一志愿复试名单索引)'])

if __name__ == '__main__':
    main()
