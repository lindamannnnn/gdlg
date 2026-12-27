#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""宁夏医科大学(10752) 2026 复录比推算。
路线C：校级一志愿复试名单.pdf(784人) + 校级一志愿拟录取名单.pdf(617人) 配对。
聚合键: (院系所码+专业代码)。调剂批(72人,均外校编号)不计入(口径上属可识别调剂)。
"""
import os, re, sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import (parse_pdf_tables, aggregate, verify, emit_migration,
                      out_json, log_source, CAND_RE2)

SCHOOL, CODE = '宁夏医科大学', '10752'
RAW = os.path.join(BASE, '原始件', SCHOOL)


def norm_college(s):
    return re.sub(r'\s+', '', (s or '').replace('\n', ''))


def parse_pdf(path, college_idx, code_idx, major_idx, kind, cand_idx=0):
    """通用: 按页表格解析, 跨页续页继承列位置(本文件每页自带表头)。"""
    rows = []
    n_tables = 0
    for pno, t in parse_pdf_tables(path):
        n_tables += 1
        for r in t:
            if not r or len(r) <= max(college_idx, code_idx, major_idx):
                continue
            m = CAND_RE2.search(r[cand_idx] or '')
            if not m:
                continue  # 表头/空行
            rows.append({
                'college': norm_college(r[college_idx]),
                'code': (r[code_idx] or '').strip(),
                'major': re.sub(r'\s+', '', (r[major_idx] or '').replace('\n', '')),
                'direction': '',
                'cand': m.group(1), 'kind': kind, 'note': ''})
    return rows, n_tables


def main():
    fs_rows, t1 = parse_pdf(os.path.join(RAW, '一志愿复试名单.pdf'), 4, 5, 6, '复试')
    lq_rows, t2 = parse_pdf(os.path.join(RAW, '一志愿拟录取名单.pdf'), 4, 6, 7, '拟录取')
    print(f'复试 rows={len(fs_rows)} (tables={t1})  拟录取 rows={len(lq_rows)} (tables={t2})')
    # 跨页校验: 与正则不依赖表头的编号计数对比
    import pymupdf
    for f, expect in [('一志愿复试名单.pdf', None), ('一志愿拟录取名单.pdf', None)]:
        doc = pymupdf.open(os.path.join(RAW, f))
        c = re.findall(r'\b1\d{14}\b', ''.join(p.get_text() for p in doc))
        print(f'{f}: regex cands={len(set(c))}')
    all_rows = fs_rows + lq_rows
    agg = aggregate(all_rows, CODE)
    # 聚合并用 院系所码 合并不可靠(名称在两端一致), 直接按现有key
    problems, report = verify(agg, SCHOOL)
    # 组级质检
    bad = []
    for k, a in agg.items():
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tongkao > a['fushi']:
            bad.append((k, a['fushi'], tongkao))
    for b in bad:
        problems.append(f'组级录取>复试: {b}')
        agg[b[0]]['fushi'] = 0  # 不产出该行(置0后emit跳过)
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '宁夏医科大学研究生院',
        'label': '宁夏医科大学2026年硕士研究生第一志愿复试名单+第一志愿拟录取名单(校级PDF)',
        'article_url': 'https://www.nxmu.edu.cn/yjsy/zsgz/ssszs.htm',
        'title': '宁夏医科大学2026年硕士研究生第一志愿考生复试名单/拟录取名单公示',
        'file': '复录比管线/原始件/宁夏医科大学/',
    }, 272, scope_extra='校级一志愿复试名单PDF(784人)+一志愿拟录取名单PDF(617人)配对;拟录取原公示页已撤(info/1010/34xx 404),PDF存于__local并经educity镜像(2026-04-01)交叉验证;调剂批72人(全外校编号)未计入;未参加复试者未能剔除(名单未标注)')
    out_json(SCHOOL, {'stats': {'fushi_rows': len(fs_rows), 'luqu_rows': len(lq_rows)},
                      'problems': problems, 'report': report, 'rows': n})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)


if __name__ == '__main__':
    main()
