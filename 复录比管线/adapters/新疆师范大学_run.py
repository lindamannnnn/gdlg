#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新疆师范大学 0230：校级 复试名单(普通+士兵) + 一志愿拟录取(普通+士兵) PDF → 复录比迁移。
跨页续页检查：普通计划复试名单 30 页、拟录取 19 页，每页均重复表头，按首列'序号'跳过头行。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import parse_pdf_tables, aggregate, verify, emit_migration, out_json, log_source

SCHOOL, CODE, MIG = '新疆师范大学', '10762', 230
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)


def split_cm(s):
    """'001 马克思主义学院' → (code, name)"""
    m = re.match(r'\s*(\d{3})\s*(.+)', s or '')
    return (m.group(1), m.group(2).strip()) if m else ('', (s or '').strip())


def rows_fushi(fname):
    rows = []
    for pno, tab in parse_pdf_tables(os.path.join(RAW, fname)):
        for r in tab:
            if not r or not re.fullmatch(r'\d+', (r[0] or '').strip()):
                continue  # 表头/标题行（跨页续页：每页重复表头，列序一致）
            ccode, cname = split_cm(r[3])
            m = re.match(r'\s*(\d{6})\s*(.+)', (r[4] or '').strip())
            mcode, mname = (m.group(1), m.group(2).strip()) if m else ('', r[4].strip())
            rows.append({'college': cname, 'code': mcode, 'major': mname, 'direction': '',
                         'cand': (r[1] or '').strip(), 'name': (r[2] or '').strip(), 'kind': '复试',
                         'note': ''})
    return rows


def rows_luqu(fname):
    rows = []
    for pno, tab in parse_pdf_tables(os.path.join(RAW, fname)):
        for r in tab:
            if not r or not re.fullmatch(r'\d+', (r[0] or '').strip()):
                continue  # 跨页续页：拟录取 19 页每页重复表头，列序一致
            major = (r[7] or '').strip()
            # 口径对齐：复试端 071000 生物学未分方向，拟录取端分方向（生物学（动物学）等）→ 归并
            major = re.sub(r'^生物学（[^）]*）$', '生物学', major)
            rows.append({'college': (r[5] or '').strip(), 'code': (r[6] or '').strip(),
                         'major': major, 'direction': '',
                         'cand': (r[1] or '').strip(), 'name': (r[2] or '').strip(), 'kind': '拟录取',
                         'note': r[15] if len(r) > 15 else ''})
    return rows


def main():
    rows = (rows_fushi('复试名单_普通计划.pdf') + rows_fushi('复试名单_士兵计划.pdf')
            + rows_luqu('一志愿拟录取_普通计划.pdf') + rows_luqu('一志愿拟录取_士兵计划.pdf'))
    nf = sum(1 for r in rows if r['kind'] == '复试')
    nl = sum(1 for r in rows if r['kind'] == '拟录取')
    print(f'复试 {nf} / 拟录取 {nl}')
    agg = aggregate(rows, CODE)
    # 质量红线：统考录取 > 复试 的组不产出，记 problems
    problems = []
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if tongkao > a['fushi'] and a['fushi'] >= 0 and tongkao > 0:
            problems.append({'group': k, 'fushi': a['fushi'], 'luqu': a['luqu'],
                             'tiaoji': a['luqu_tiaoji'], 'reason': '统考录取>复试，复试端不全，剔除'})
            del agg[k]
    probs, rep = verify(agg, SCHOOL)
    for l in rep:
        print(l)
    src = {'site': 'yjsc.xjnu.edu.cn', 'label': '新疆师范大学研究生院',
           'article_url': 'https://yjsc.xjnu.edu.cn/info/1040/6991.htm;https://yjsc.xjnu.edu.cn/info/1040/7121.htm',
           'title': '2026年硕士研究生招生考试进入复试考生名单 / 拟录取名单公示（一志愿）',
           'file': '原始件/新疆师范大学/复试名单_普通计划.pdf等4件'}
    path, n = emit_migration(SCHOOL, CODE, agg, src, MIG,
                             scope_extra='校级双端名单(普通计划+士兵计划)；推免另公示已排除')
    print('migration:', path, n, 'rows; problems:', len(problems) + len(probs))
    out_json(SCHOOL, {'red_line_dropped': problems, 'verify': probs}, 'problems.json')
    log_source(SCHOOL, ['[0230] 复试名单 https://yjsc.xjnu.edu.cn/info/1040/6991.htm（验证码人工识别下载）',
                        '[0230] 一志愿拟录取 https://yjsc.xjnu.edu.cn/info/1040/7121.htm（同上）',
                        f'[0230] 复试{nf}/拟录取{nl} → {n} 行'])


if __name__ == '__main__':
    main()
