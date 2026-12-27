#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中南财经政法大学 2026 复录比推算。
数据形态：学院级《硕士研究生入学考试拟录取信息汇总表》PDF = 双端单表
（全体复试考生 + 是否拟录取列，空白=未录取）。页面有瑞数盾，附件 _upload 直连可下，
链接经 playwright(Edge) 渲染学院公示页/校级复试信息汇总页提取。
口径：复录比=复试人数/统考录取；ZUEL 各学院 2026 均不接受调剂（实施细则明示），
考生编号前5位!=10520 者仍按调剂识别兜底；少骨/士兵专项计划不单独剔除（计入统考录取，
与一般批次口径一致，见 ratio_scope）。
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, parse_both_ends_table, aggregate, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '中南财经政法大学'
CODE = '10520'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

# 文件名 -> (学院名, 备注)
DUAL = {  # 双端汇总表
 '经济学院.pdf': '经济学院',
 '金融学院.pdf': '金融学院', '经济贸易.pdf': '经济贸易学院',
 '文澜学院.pdf': '文澜学院', '法学院_学硕.pdf': '法学院',
 '法学院_专硕.pdf': '法学院', '刑事司法.pdf': '刑事司法学院',
 '纪检监察.pdf': '纪检监察学院', '工商管理.pdf': '工商管理学院',
 'MBA非全.pdf': '工商管理学院(MBA)', '公管_学硕.pdf': '公共管理学院',
 '外国语.pdf': '外国语学院', '外国语_调剂.pdf': '外国语学院',
 '信息工程.pdf': '信息工程学院', '统数_补录三.pdf': '统计与数学学院',
 '公管MPA_补录.pdf': '公共管理学院(MPA)',
 # probe2 追加（下载后并入）
 '马克思主义学院.pdf': '马克思主义学院', '哲学院.pdf': '哲学院',
 '经济学院_名单2.pdf': '经济学院', '经济学院_名单3.pdf': '经济学院',
 '经济学院_名单4.pdf': '经济学院',
 '金融_非全调剂.pdf': '金融学院', '经济贸易_名单2.pdf': '经济贸易学院',
 '经济贸易_名单3.pdf': '经济贸易学院', '法学院_名单2.pdf': '法学院',
 '知识产权.pdf': '知识产权学院', '法与经济.pdf': '法与经济学院',
 'MBA调剂.pdf': '工商管理学院(MBA)', '会计_名单2补录.pdf': '会计学院',
 '会计_非全调剂.pdf': '会计学院', '公管_不含MPA.pdf': '公共管理学院',
 'MPA名单1.pdf': '公共管理学院(MPA)', '外国语_非全调剂.pdf': '外国语学院',
 '新闻_名单1.pdf': '新闻与文化传播学院', '统数_名单1.pdf': '统计与数学学院',
 '统数_名单2.pdf': '统计与数学学院', '统数_名单3.pdf': '统计与数学学院',
 '国际法学.pdf': '国际法学院',
}
ADMIT_ONLY = {'财政税务_拟录取.pdf': '财政税务学院',  # 财税拟录取表(编号截断)→只取录取行
              '财政税务_名单2.pdf': '财政税务学院'}
FUSHI_ONLY = {'财政税务_复试名单.pdf': '财政税务学院'}  # 仅复试端(财税拟录取表编号截断,配对用)


def norm_tables(tables):
    """折叠每个单元格内全部空白（ZUEL PDF 单元格内换行严重）。"""
    return [[re.sub(r'\s+', '', c or '') for c in row] for row in tables]


def parse_dual(path, college):
    rows = []
    inherited = None
    stats_all = []
    for pno, t in parse_pdf_tables(path):
        t = norm_tables(t)
        r, st = parse_both_ends_table(t, college=college, inherited_cols=inherited)
        if '_cols' in st:
            inherited = st['_cols']
        stats_all.append(st)
        rows.extend(r)
    return rows, stats_all


MAJOR2CODE = {'财政学': '020203', '税收学': '0202Z2', '税务': '025300'}

def parse_fushi_only(path, college):
    """财税复试名单: 考生编号/专业名称/姓名/专项计划 4列 → kind=复试"""
    rows = []
    for pno, t in parse_pdf_tables(path):
        t = norm_tables(t)
        for r in t:
            joined = ''.join(r)
            m = re.search(r'(1\d{14})', joined)
            if not m or len(r) < 3:
                continue
            cand = m.group(1)
            major = r[1] if len(r) > 1 else ''
            rows.append({'college': college, 'code': MAJOR2CODE.get(major, ''),
                         'major': major, 'name': r[2] if len(r) > 2 else '',
                         'direction': '全日制', 'cand': cand, 'kind': '复试', 'note': ''})
    return rows


def parse_csxy_admit(path, college):
    """财税拟录取表：编号列换行截断，改用 序号+专业代码 锚定行，姓名单独保留供回查。"""
    rows = []
    for pno, t in parse_pdf_tables(path):
        t = norm_tables(t)
        for r in t:
            if len(r) < 19 or not re.fullmatch(r'\d{1,3}', r[0] or ''):
                continue
            if not re.fullmatch(r'\d{4}[\dA-Z]\d', r[3] or ''):
                continue
            admit = (r[18] or '').strip()
            rows.append({'college': college, 'code': r[3], 'major': r[4],
                         'direction': '非全日制' if '非全' in r[10] else '全日制',
                         'cand': '', 'name': r[7],
                         'kind': '拟录取' if admit == '是' else '复试', 'note': ''})
    return rows


def main():
    import hashlib
    all_rows, report = [], []
    seen_md5 = set()
    for fn, college in DUAL.items():
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            continue
        h = hashlib.md5(open(p, 'rb').read()).hexdigest()
        if h in seen_md5:
            report.append(f'{fn}: 与已处理文件重复, 跳过')
            continue
        seen_md5.add(h)
        rows, stats = parse_dual(p, college)
        yes = sum(s.get('yes', 0) for s in stats)
        no = sum(s.get('no', 0) for s in stats)
        report.append(f'{fn}: 复试+录取行{len(rows)} (录取{yes}/未录取{no})')
        all_rows.extend(rows)
    for fn, college in ADMIT_ONLY.items():
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            continue
        rows = [r for r in parse_csxy_admit(p, college) if r['kind'] == '拟录取']
        report.append(f'{fn}: 仅录取行{len(rows)}')
        all_rows.extend(rows)
    # 财税：先解析复试名单，再为拟录取行按 姓名+专业 回查补编号
    csxy_fushi = []
    for fn, college in FUSHI_ONLY.items():
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            continue
        rows = parse_fushi_only(p, college)
        report.append(f'{fn}: 复试行{len(rows)}')
        csxy_fushi.extend(rows)
    name2cand = {(r['name'], r['major']): r['cand'] for r in csxy_fushi if r.get('name')}
    n_backfill = 0
    for r in all_rows:
        if r['college'] == '财政税务学院' and r['kind'] == '拟录取' and not r.get('cand'):
            c = name2cand.get((r.get('name', ''), r['major']))
            if c:
                r['cand'] = c
                n_backfill += 1
    report.append(f'财税编号回查补齐: {n_backfill}')
    all_rows.extend(csxy_fushi)

    agg = aggregate(all_rows, CODE)
    problems, rep = verify(agg, SCHOOL)
    for l in rep + report:
        print(l)
    for p_ in problems:
        print('PROBLEM:', p_)

    src = {'site': '中南财经政法大学研究生院/各学院官网',
           'label': '中南财经政法大学各学院2026年硕士研究生入学考试拟录取信息汇总表(含复试成绩)',
           'article_url': 'https://yzb.zuel.edu.cn/_t400/2026/0321/c4639a425103/page.htm',
           'title': '2026年硕士研究生复试信息汇总(各学院复试成绩及拟录取名单公示)',
           'file': '复录比管线/原始件/中南财经政法大学/'}
    out_json(SCHOOL, {'groups': {str(k): {kk: (list(vv) if kk == 'names' else vv)
                                          for kk, vv in v.items() if kk != 'names'}
                                 for k, v in agg.items()},
                      'problems': problems, 'report': report})
    return agg, src, problems


if __name__ == '__main__':
    main()
