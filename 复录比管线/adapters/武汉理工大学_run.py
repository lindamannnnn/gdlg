#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""武汉理工大学 2026 复录比推算（迁移号 0163）。
复试端: 16 个学院《复试成绩公示(一志愿)》PDF（原始件 fushi_*.pdf，单端）。
录取端: 全校拟录取名单扫描PDF → OCR 行（ocr_rows.json，含推免标注）。
配对: 复试考生编号 ∩ 拟录取(剔推免)考生编号 = 统考录取（一志愿复试名单天然不含调剂）。
"""
import os, re, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, aggregate, verify, emit_migration,
                      out_json, log_source)

SCHOOL = '武汉理工大学'
CODE = '10497'
MIG_NO = 163
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

CAND_RE = re.compile(r'\b(1\d{14})\b')
CODE6 = re.compile(r'^\d{6}$')
ABSENT = ('缺考', '放弃', '未参加', '弃权')

def parse_fushi_pdf(path, college):
    """按行内容正则提取（免疫跨页无表头）：cand、6位专业代码、专业名称、学习形式。"""
    rows, bad = [], 0
    for pno, t in parse_pdf_tables(path):
        for r in t:
            line = ' '.join(c for c in r if c)
            m = CAND_RE.search(line)
            if not m:
                continue
            cand = m.group(1)
            if any(k in line for k in ABSENT):
                bad += 1
                continue
            code = ''
            code_j = None
            for j, c in enumerate(r):
                c2 = (c or '').strip().replace('\n', '')
                if CODE6.match(c2):
                    code, code_j = c2, j
                    break
            major = ''
            if code_j is not None:
                for c in r[code_j + 1:]:
                    c2 = (c or '').strip().replace('\n', '')
                    if c2 and not re.fullmatch(r'[\d.]+', c2):
                        major = c2
                        break
            mode = ''
            for c in r:
                c2 = (c or '').replace('\n', '')
                if '非全' in c2:
                    mode = '非全日制'
                    break
                if '全日制' in c2:
                    mode = '全日制'
            major = re.sub(r'\s+', '', major)
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': mode or '全日制', 'cand': cand,
                         'kind': '复试', 'note': ''})
    return rows, bad

def luqu_set():
    """OCR 拟录取行 → {cand}（剔除推免行）。"""
    data = json.load(open(os.path.join(RAW, 'ocr_rows.json'), encoding='utf-8'))
    s, tm = set(), 0
    for r in data:
        if '推免' in r['text']:
            tm += 1
            continue
        s.add(r['cand'])
    return s, tm, len(data)

def main():
    all_rows, stats = [], {}
    for f in sorted(glob.glob(os.path.join(RAW, 'fushi_*.pdf'))):
        college = re.sub(r'^fushi_|\.pdf$', '', os.path.basename(f))
        rows, bad = parse_fushi_pdf(f, college)
        stats[college] = {'rows': len(rows), 'absent_skip': bad}
        all_rows.extend(rows)
        print(college, 'rows', len(rows), 'skip_absent', bad, flush=True)
    lq, n_tm, n_ocr = luqu_set()
    print(f'拟录取OCR {n_ocr} 行, 剔推免 {n_tm}, 有效编号 {len(lq)}', flush=True)
    # 复试行 + 配对产生拟录取行
    n_match = 0
    for r in list(all_rows):
        if r['cand'] in lq:
            all_rows.append(dict(r, kind='拟录取'))
            n_match += 1
    print('配对录取', n_match, flush=True)
    agg = aggregate(all_rows, CODE)
    problems, report = verify(agg, SCHOOL)
    # 组级红线：录取>复试不可能发生（交集法），但复查
    for k, a in agg.items():
        if a['luqu'] > a['fushi']:
            problems.append(f'{k}: 录取{a["luqu"]}>复试{a["fushi"]}')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '武汉理工大学研究生院',
        'label': '武汉理工大学2026年硕士研究生拟录取名单公示+各学院复试成绩公示(一志愿)',
        'article_url': 'http://gd.whut.edu.cn/zsxx/tzgg/202604/t20260430_1435254.shtml',
        'title': '武汉理工大学2026年硕士研究生招生拟录取名单公示',
        'file': f'复录比管线/原始件/{SCHOOL}/',
    }, MIG_NO, scope_extra=('复试端=各学院一志愿复试成绩公示PDF；录取端=全校拟录取名单扫描PDF(OCR),'
                            '剔除标注推免；配对法:复试考生编号∩拟录取编号=统考录取,'
                            '一志愿复试名单不含调剂生,天然剔除调剂'))
    out = {'stats': stats, 'problems': problems, 'report': report,
           'luqu_ocr': n_ocr, 'tuimian': n_tm, 'matched': n_match,
           'mig': MIG_NO, 'rows': n}
    out_json(SCHOOL, out)
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[run] mig {MIG_NO:04d} rows {n} matched {n_match}'])

if __name__ == '__main__':
    main()
