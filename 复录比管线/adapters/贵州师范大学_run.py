#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""贵州师范大学 2026 复录比推算（迁移号 0181）。
复试端: 4 个学院《2026年硕士研究生(第一志愿)复试成绩》HTML（其余学院页 404/内容缺失）。
录取端: 全校拟录取名单(第一批,JPG贴页) → OCR 行（luqu_ocr_rows.json）。
配对: 复试考生编号 ∩ 拟录取编号 = 统考录取。partial：仅 4/20+ 学院有可用复试名单。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (html_tables, aggregate, verify, emit_migration,
                      out_json, log_source)

SCHOOL = '贵州师范大学'
CODE = '10663'
MIG_NO = 181
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

CAND_RE = re.compile(r'(1\d{14})')
ABSENT = ('缺考', '放弃', '未参加')

SOURCES = [
    ('fushi_art.html', '美术学院'),
    ('fushi_tyxy.html', '体育学院'),
    ('fushi_cjxy.html', '材料与建筑工程学院'),
    ('fushi_cmee.html', '机械与电气工程学院'),
]

def parse_fushi_html(fn, college):
    h = open(os.path.join(RAW, fn), encoding='utf-8', errors='ignore').read()
    rows, skipped = [], 0
    for t in html_tables(h):
        # 找表头确定专业列
        major_col = None
        for r in t[:3]:
            for j, c in enumerate(r):
                if re.sub(r'\s', '', c or '') in ('复试专业', '报考专业', '复试专业名称', '专业'):
                    major_col = j
        for r in t:
            line = ' '.join(c for c in r if c)
            m = CAND_RE.search(line)
            if not m:
                continue
            cand = m.group(1)
            if any(k in line for k in ABSENT):
                skipped += 1
                continue
            major = ''
            if major_col is not None and major_col < len(r):
                major = re.sub(r'\s+', '', r[major_col] or '')
            mode = '非全日制' if '非全' in line else '全日制'
            rows.append({'college': college, 'code': '', 'major': major,
                         'direction': mode, 'cand': cand, 'kind': '复试', 'note': ''})
    return rows, skipped

def luqu_set():
    data = json.load(open(os.path.join(RAW, 'luqu_ocr_rows.json'), encoding='utf-8'))
    return {r['cand'] for r in data}, len(data)

def main():
    all_rows, stats, problems = [], {}, []
    for fn, college in SOURCES:
        rows, sk = parse_fushi_html(fn, college)
        stats[fn] = {'rows': len(rows), 'absent_skip': sk}
        all_rows.extend(rows)
        print(fn, college, 'rows', len(rows), 'skip', sk, flush=True)
    lq, n_lq = luqu_set()
    print('拟录取OCR行', n_lq, '唯一编号', len(lq), flush=True)
    n_match = 0
    for r in list(all_rows):
        if r['cand'] in lq:
            all_rows.append(dict(r, kind='拟录取'))
            n_match += 1
    print('配对录取', n_match, flush=True)
    problems.append('partial: 全校20+学院仅美术/体育/材料与建筑工程/机械与电气4学院复试名单可用'
                    '(其余学院公示页404或内容缺失)；录取端为第一批拟录取(图片OCR),第二批已撤无法获取')
    agg = aggregate(all_rows, CODE)
    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '贵州师范大学研究生院',
        'label': '贵州师范大学2026年硕士研究生拟录取名单公示(第一批)+学院复试成绩公示(第一志愿)',
        'article_url': 'https://yjsc.gznu.edu.cn/info/1553/97986.htm',
        'title': '贵州师范大学2026年硕士研究生拟录取名单公示(第一批)',
        'file': f'复录比管线/原始件/{SCHOOL}/',
    }, MIG_NO, scope_extra=('partial仅4学院；复试端=学院一志愿复试成绩公示HTML；录取端=第一批拟录取名单'
                            '(JPG图片OCR)；配对法:复试考生编号∩拟录取编号=统考录取,'
                            '一志愿复试名单不含调剂生'))
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'luqu_ocr_rows': n_lq, 'matched': n_match, 'mig': MIG_NO, 'rows': n})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[run] mig {MIG_NO:04d} rows {n} matched {n_match}'])

if __name__ == '__main__':
    main()
