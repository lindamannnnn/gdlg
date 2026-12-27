#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""广东外语外贸大学 11846 复录比推算（迁移 0242）。
复试端: 原始件/广东外语外贸大学/2026拟复试名单.pdf（81页, 每页重复表头, 含专业代码）
录取端: 原始件/广东外语外贸大学/统考拟录取名单第一批.pdf（88页, 每页重复表头, 无专业代码）
配对: 录取端考生编号 → 复试端查 (college, code, major, direction)；查不到记 unknown。
口径: 仅一志愿批次（拟复试名单 vs 统考拟录取第一批），不含第二批(调剂)。
红线: 逐组 统考录取>复试 → 丢弃该组并记 problems。
"""
import os, sys, json, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fitz
from pipeline import aggregate, verify, emit_migration, out_json, is_tiaoji

SCHOOL, CODE = '广东外语外贸大学', '11846'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)


def dump_tables(path):
    doc = fitz.open(path)
    rows = []
    for page in doc:
        for t in page.find_tables().tables:
            rows.extend(t.extract())
    return rows


def main():
    # ---- 复试端 ----
    fs_rows = dump_tables(os.path.join(RAW, '2026拟复试名单.pdf'))
    fushi = []          # 标准行
    by_cand = {}        # cand -> (college, code, major, direction)
    seen_h = 0
    for r in fs_rows:
        if not r or (r[0] or '').strip() in ('姓名', ''):
            seen_h += 1
            continue
        name = (r[0] or '').strip()
        cand = (r[1] or '').strip().replace('\n', '')
        college = (r[2] or '').strip().replace('\n', '')
        code = (r[3] or '').strip()
        major = (r[4] or '').strip().replace('\n', '')
        direction = (r[6] or '').strip().replace('\n', '')
        if not cand or not cand.isdigit():
            continue
        key = (college, code, major, direction)
        by_cand[cand] = key
        fushi.append({'college': college, 'code': code, 'major': major,
                      'direction': direction, 'cand': cand, 'name': name, 'kind': '复试', 'note': ''})

    # ---- 录取端 ----
    lq_rows = dump_tables(os.path.join(RAW, '统考拟录取名单第一批.pdf'))
    luqu, unmatched = [], []
    for r in lq_rows:
        if not r or (r[0] or '').strip() in ('考生编号', ''):
            continue
        cand = (r[0] or '').strip().replace('\n', '')
        name = (r[1] or '').strip()
        if not cand or not cand.isdigit():
            continue
        college = (r[2] or '').strip().replace('\n', '')
        major = (r[3] or '').strip().replace('\n', '')
        direction = (r[5] or '').strip().replace('\n', '')
        if cand in by_cand:
            c2, code, m2, d2 = by_cand[cand]
            luqu.append({'college': c2, 'code': code, 'major': m2,
                         'direction': d2, 'cand': cand, 'name': name, 'kind': '拟录取', 'note': ''})
        else:
            unmatched.append({'cand': cand, 'name': name, 'college': college, 'major': major})
            luqu.append({'college': college, 'code': '', 'major': major,
                         'direction': direction, 'cand': cand, 'name': name, 'kind': '拟录取', 'note': '复试名单查无此人'})

    rows = fushi + luqu
    agg = aggregate(rows, CODE)

    # ---- 红线: 逐组 统考录取>复试 → 丢弃 ----
    problems, dropped = [], []
    for key in list(agg.keys()):
        a = agg[key]
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if tongkao > a['fushi']:
            problems.append(f'{key}: 统考录取{tongkao}>复试{a["fushi"]}，丢弃')
            dropped.append(key)
            del agg[key]

    pr, rep = verify(agg, SCHOOL)
    problems.extend(pr)
    for ln in rep:
        print(ln)
    print(f'复试行 {len(fushi)} / 录取行 {len(luqu)}（其中复试名单查无此人 {len(unmatched)}）/ 丢弃组 {len(dropped)}')

    meta = {'site': '广东外语外贸大学研究生招生网', 'label': '2026拟复试名单+统考拟录取名单第一批(镜像)',
            'article_url': 'https://yz.gdufs.edu.cn/info/1017/2796.htm',
            'title': '广东外语外贸大学2026年硕士研究生拟复试名单 / 统考拟录取名单（第一批）',
            'file': '原始件/广东外语外贸大学/2026拟复试名单.pdf;统考拟录取名单第一批.pdf'}
    path, n = emit_migration(SCHOOL, CODE, agg, meta, 242,
                             scope_extra='仅一志愿批次(拟复试名单vs统考拟录取第一批),不含调剂批;录取端无专业代码列,按考生编号回查复试名单映射')
    print('migration:', path, 'rows:', n)
    out_json(SCHOOL, {'problems': problems, 'dropped': [list(map(str, d)) for d in dropped],
                      'unmatched': unmatched[:50],
                      'fushi_total': len(fushi), 'luqu_total': len(luqu),
                      'groups': {str(k): {kk: (list(vv) if kk == 'names' else vv) for kk, vv in a.items() if kk != 'names'}
                                 for k, a in agg.items()}}, name='聚合.json')
    # 抽查热门专业
    for k, a in sorted(agg.items(), key=lambda kv: -kv[1]['fushi'])[:8]:
        tk = a['luqu'] - a['luqu_tiaoji']
        print(' 热门', k[0], k[1], k[2], '复试', a['fushi'], '统考录取', tk)


if __name__ == '__main__':
    main()
