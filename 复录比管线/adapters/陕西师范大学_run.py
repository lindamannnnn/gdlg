#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""陕西师范大学 2026 复录比推算。
录取端: 研招网校级《2026复试成绩拟录取名单》128页3452人(含调剂,按编号前5位!=10718识别)。
复试端: 各学院复试方案页所附《复试名单》(统一12列格式, 一志愿为主), 按(学院,专业,学习方式)配对。
缺口: 文学院(主站502,镜像编号打码)/教育学部/新闻传播/地理/食品/材料/体育/商学院专硕复试名单未获取 → partial。
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import parse_pdf_tables, aggregate, verify, emit_migration, out_json

SCHOOL = '陕西师范大学'
CODE = '10718'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
SKIP_FILES = {'mse_附件1.pdf', 'ibs_专硕复试方案.pdf'}  # 安排表/方案, 非名单


def norm(c):
    return re.sub(r'\s+', '', c or '')


def parse_fushi(path):
    """学院复试名单 → 复试行。表头: 学习方式/学院名称/专业代码/专业名称/考生编号/姓名/..."""
    rows = []
    for pno, t in parse_pdf_tables(path):
        for r in t:
            r = [norm(c) for c in r]
            joined = ''.join(r)
            m = re.search(r'(1\d{14})', joined)
            if not m:
                continue
            if '考生编号' in joined:
                continue
            # 固定列序(个别表多 学院代码/研究方向 列 → 按表头特征定位)
            try:
                i_mode = next(i for i, c in enumerate(r) if c in ('全日制', '非全日制'))
            except StopIteration:
                i_mode = 0
            # 专业代码/名称: 在学习方式之后
            code = ''
            major = ''
            college = ''
            for i in range(i_mode + 1, min(i_mode + 8, len(r))):
                c = r[i]
                if not code and re.fullmatch(r'\d{4}[\dA-Z]\d', c):
                    code = c
                    major = r[i + 1] if i + 1 < len(r) else ''
                    continue
                if not college and ('学院' in c or '研究院' in c or '实验室' in c
                                    or '学部' in c or '研修中心' in c):
                    college = c
            direction = '非全日制' if '非全' in (r[i_mode] if r else '') else '全日制'
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': m.group(1),
                         'kind': '复试', 'note': ''})
    return rows


def parse_school_admit(path):
    """校级拟录取 → 拟录取行。"""
    rows = []
    for pno, t in parse_pdf_tables(path):
        for r in t:
            r = [norm(c) for c in r]
            if len(r) < 6 or not re.fullmatch(r'1\d{14}', r[3] or ''):
                continue
            rows.append({'college': r[0], 'code': '', 'major': r[1],
                         'direction': '非全日制' if '非全' in r[2] else '全日制',
                         'cand': r[3], 'kind': '拟录取', 'note': r[12] if len(r) > 12 else ''})
    return rows


def main():
    fushi, admit, report = [], [], []
    for fn in sorted(os.listdir(RAW)):
        if not fn.endswith('.pdf'):
            continue
        if fn.startswith('校级'):
            admit = parse_school_admit(os.path.join(RAW, fn))
            report.append(f'{fn}: 拟录取行{len(admit)}')
        elif fn in SKIP_FILES:
            report.append(f'{fn}: 跳过(非名单)')
        else:
            rows = parse_fushi(os.path.join(RAW, fn))
            report.append(f'{fn}: 复试行{len(rows)}')
            fushi.extend(rows)
    # 专业代码回填: 校级录取端无代码, 用复试端 (college,major) → code
    key2code = {}
    for r in fushi:
        if r['code']:
            key2code[(r['college'], r['major'])] = r['code']
    for r in admit:
        r['code'] = key2code.get((r['college'], r['major']), '')

    agg_all = aggregate(admit, CODE)          # 全校录取端(用于学院齐全度参考)
    agg = aggregate(fushi + admit, CODE)
    # 只保留有复试端的组
    agg = {k: v for k, v in agg.items() if v['fushi'] > 0}
    problems, rep = verify(agg, SCHOOL)
    for l in rep + report:
        print(l)
    # 组级质量: 统考录取>复试 → 剔除并记
    bad = [k for k, v in agg.items() if v['luqu'] - v['luqu_tiaoji'] > v['fushi']]
    for k in bad:
        problems.append(f'{k}: 统考录取{agg[k]["luqu"]-agg[k]["luqu_tiaoji"]}>复试{agg[k]["fushi"]}, 该组剔除')
        del agg[k]
    print('剔除组:', len(bad))
    for p in problems:
        print('PROBLEM:', p)

    src = {'site': '陕西师范大学研究生招生信息网',
           'label': '陕西师范大学2026年硕士研究生复试成绩拟录取名单(校级)+各学院复试名单',
           'article_url': 'https://yz.snnu.edu.cn/info/1008/7961.htm',
           'title': '陕西师范大学2026年硕士研究生招生复试录取办法(附各学院复试方案及复试名单)',
           'file': '复录比管线/原始件/陕西师范大学/'}
    out_json(SCHOOL, {'groups': {str(k): {kk: vv for kk, vv in v.items() if kk != 'names'}
                                 for k, v in agg.items()},
                      'problems': problems, 'report': report})
    return agg, src, problems


if __name__ == '__main__':
    main()
