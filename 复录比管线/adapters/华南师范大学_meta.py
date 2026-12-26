#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""华南师范大学 2026 复录比推算适配器。
来源: https://yz.scnu.edu.cn/a/20260407/672.html（拟录取名单公示页，2026-04-07）
      35 个学院「复试及拟录取情况汇总表.pdf」——单文件含复试+拟录取两端。
字段: 考生编号/考试方式/调剂类别(一志愿|调剂)/初试成绩/复试成绩/拟录取专业代码及名称/学习方式/是否拟录取(是|否|候补)
口径: 复试人数=复试成绩为数字的行数；统考录取=是否拟录取'是' 且 调剂类别!='调剂'；
      direction=学习方式(全日制/非全日制)；专业从「(代码)名称」解析。
"""
import sys, os, re, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, pdf_text_lines, aggregate, verify,
                      emit_migration, out_json, log_source, next_mig_no)

SCHOOL = '华南师范大学'
CODE = '10574'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL, 'colleges')

PRO_RE = re.compile(r'[（(]([0-9A-Z]{6})[）)]\s*(.+)')

def parse_pdf(path):
    """→ (college_name, rows[标准行])"""
    college = ''
    for pno, ln in pdf_text_lines(path):
        m = re.search(r'招生单位名称（盖章）：\s*(.+?)\s*(?:\(\d+\))?$', ln)
        if m:
            college = m.group(1).strip()
            break
    rows = []
    for pno, table in parse_pdf_tables(path):
        if not table:
            continue
        header = ''.join(table[0])
        if '考生编号' not in header:
            continue
        for r in table[1:]:
            if len(r) < 13:
                continue
            cand = re.sub(r'\D', '', r[1] or '')
            if len(cand) != 15:
                continue
            exam_way = (r[3] or '').strip()
            tiaoji = (r[4] or '').replace('\n', '').strip()
            fs_score = (r[7] or '').strip()
            pro = (r[9] or '').replace('\n', '')
            m = PRO_RE.search(pro)
            code, major = (m.group(1), m.group(2).strip()) if m else ('', pro)
            mode = (r[10] or '').replace('\n', '').strip()
            admit = (r[12] or '').replace('\n', '').strip()
            attended = bool(re.fullmatch(r'\d+(\.\d+)?', fs_score))
            rows.append({
                'college': college, 'code': code, 'major': major,
                'direction': mode, 'cand': cand,
                'kind': '复试' if attended else '复试缺考',
                'admit': admit, 'tiaoji': tiaoji, 'exam_way': exam_way,
            })
    return college, rows

def main():
    all_rows = []
    per_file = {}
    for path in sorted(glob.glob(os.path.join(RAW, 'c*.pdf'))):
        college, rows = parse_pdf(path)
        per_file[os.path.basename(path)] = {'college': college, 'rows': len(rows)}
        all_rows.extend(rows)
    # 转标准 kind：复试(出席) + 拟录取(是)
    std = []
    n_skip_examway = 0
    for r in all_rows:
        if r['exam_way'] not in ('全国统考', ''):
            n_skip_examway += 1
            continue
        direction = r['direction'] if r['direction'] in ('全日制', '非全日制') else '全日制'
        base = {'college': r['college'], 'code': r['code'], 'major': r['major'],
                'direction': direction, 'cand': r['cand'], 'name': ''}
        if r['kind'] == '复试':
            std.append({**base, 'kind': '复试'})
        if r['admit'] == '是':
            std.append({**base, 'kind': '拟录取',
                        'note': 'tiaoji' if r['tiaoji'] == '调剂' else ''})
    # aggregate 需要调剂标记走 cand 推断，这里名单直接给「调剂类别」→ 临时把 cand 前5位改写
    for r in std:
        if r.get('note') == 'tiaoji':
            r['cand'] = '00000' + r['cand'][5:]  # 强制识别为调剂
    agg = aggregate(std, CODE)
    problems, report = verify(agg, SCHOOL)
    out_json(SCHOOL, {'per_file': per_file, 'agg': {str(k): {kk: (list(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()} for k, v in agg.items()}, 'problems': problems, 'report': report, 'skipped_examway': n_skip_examway})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    mig = next_mig_no()
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '华南师范大学研究生招生信息网',
        'label': '华南师范大学2026年硕士研究生拟录取名单公示(35个学院复试及拟录取汇总表)',
        'article_url': 'https://yz.scnu.edu.cn/a/20260407/672.html',
        'title': '华南师范大学2026年硕士研究生拟录取名单公示',
        'file': '复录比管线/原始件/华南师范大学/colleges/',
    }, mig, scope_extra='学院汇总表含复试成绩与是否拟录取,单文件两端;调剂按名单「调剂类别」列剔除')
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[pipeline] {len(all_rows)} rows from {len(per_file)} college PDFs -> {n} agg rows, mig {mig:04d}'])

if __name__ == '__main__':
    main()
