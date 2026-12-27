#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云南民族大学 0232：学院级双端名单 → 复录比迁移。
覆盖：文学院(13专业xls) / 教育学院(一志愿xls) / 社会学院(pdf) / 马克思主义学院(pdf)。
双端表内全部行=复试人数，'是否拟录取=是'/'录取情况=拟录取'=录取端。
跨页续页检查：社会学院/马克思学院 PDF 每页重复表头，按首列数字跳过头行。"""
import sys, os, re, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import parse_pdf_tables, aggregate, verify, emit_migration, out_json, log_source
import xlrd

SCHOOL, CODE, MIG = '云南民族大学', '10691', 232
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)


def clean(s):
    return re.sub(r'\s+', '', str(s or '').replace(' ', ''))


def rows_xls(path, college, col_sf=9):
    """文学院/教育学院 xls 双端：找'是否拟录取'表头行，序号数字行为数据行。"""
    wb = xlrd.open_workbook(path)
    sh = wb.sheet_by_index(0)
    hdr = None
    for r in range(min(8, sh.nrows)):
        vals = [clean(sh.cell_value(r, c)) for c in range(sh.ncols)]
        if '是否拟录取' in vals:
            hdr = r
            sf = vals.index('是否拟录取')
            break
    if hdr is None:
        print('  !! 无表头', os.path.basename(path)); return []
    rows = []
    for r in range(hdr + 1, sh.nrows):
        v0 = sh.cell_value(r, 0)
        if not (isinstance(v0, float) and v0 == int(v0)) and not clean(v0).isdigit():
            continue
        major = clean(sh.cell_value(r, 1))
        name = clean(sh.cell_value(r, 2))
        cand = clean(sh.cell_value(r, 3))
        if not major or not cand:
            continue
        admit = clean(sh.cell_value(r, sf)) == '是'
        rows.append({'college': college, 'code': '', 'major': major, 'direction': '',
                     'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
        if admit:
            rows.append({'college': college, 'code': '', 'major': major, 'direction': '',
                         'cand': cand, 'name': name, 'kind': '拟录取', 'note': ''})
    return rows


def rows_pdf_shxy(path):
    rows = []
    for pno, tab in parse_pdf_tables(path):
        for r in tab:
            if not r or not clean(r[0]).isdigit():
                continue  # 跨页续页：每页重复表头，列序一致
            major, name, cand = clean(r[1]), clean(r[2]), clean(r[3])
            if not cand:
                continue
            admit = len(r) > 13 and clean(r[13]) == '是'
            rows.append({'college': '社会学院', 'code': '', 'major': major, 'direction': '',
                         'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
            if admit:
                rows.append({'college': '社会学院', 'code': '', 'major': major, 'direction': '',
                             'cand': cand, 'name': name, 'kind': '拟录取', 'note': ''})
    return rows


def rows_pdf_mks(path):
    rows = []
    for pno, tab in parse_pdf_tables(path):
        for r in tab:
            if not r or not clean(r[0]).isdigit():
                continue  # 跨页续页：每页重复表头，列序一致
            cand, name, mcode, major = clean(r[1]), clean(r[2]), clean(r[3]), clean(r[4])
            if not cand:
                continue
            admit = len(r) > 11 and clean(r[11]) == '拟录取'
            rows.append({'college': '马克思主义学院', 'code': mcode, 'major': major, 'direction': '',
                         'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
            if admit:
                rows.append({'college': '马克思主义学院', 'code': mcode, 'major': major, 'direction': '',
                             'cand': cand, 'name': name, 'kind': '拟录取', 'note': ''})
    return rows


def main():
    rows = []
    # 文学院 13 个专业双端 xls（附件1-13）
    for f in sorted(glob.glob(os.path.join(RAW, '文学院', '*.xls'))):
        if '调剂' in os.path.basename(f):
            continue  # 调剂批次双端表不入库（口径：一志愿复试端）
        rs = rows_xls(f, '文学院')
        print('文学院', os.path.basename(f)[:40], len(rs))
        rows += rs
    # 教育学院 一志愿双端 xls
    rows += rows_xls(os.path.join(RAW, '教育学院',
                     'att_E3D3D3CA_附件_教育学院2026年硕士研究生拟录取名单_xls.xls'), '教育学院', col_sf=13)
    # 社会学院 双端 pdf
    rows += rows_pdf_shxy(os.path.join(RAW, '社会学院', '拟录取情况表.pdf'))
    # 马克思主义学院 双端 pdf
    rows += rows_pdf_mks(glob.glob(os.path.join(RAW, '马克思主义学院', 'att_*.pdf'))[0])
    nf = sum(1 for r in rows if r['kind'] == '复试')
    nl = sum(1 for r in rows if r['kind'] == '拟录取')
    print(f'复试 {nf} / 拟录取 {nl}')
    agg = aggregate(rows, CODE)
    problems = []
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if tongkao > a['fushi'] and tongkao > 0:
            problems.append({'group': k, 'fushi': a['fushi'], 'luqu': a['luqu'],
                             'tiaoji': a['luqu_tiaoji'], 'reason': '统考录取>复试，复试端不全，剔除'})
            del agg[k]
    probs, rep = verify(agg, SCHOOL)
    for l in rep:
        print(l)
    src = {'site': 'web.ymu.edu.cn', 'label': '云南民族大学各学院公示',
           'article_url': 'https://web.ymu.edu.cn/whycm/info/1411/10872.htm;jyxy/info/1042/6883.htm;shxy/info/1461/5671.htm;mks/info/1301/6321.htm',
           'title': '2026年硕士研究生复试成绩及拟录取情况表（学院级双端名单）',
           'file': '原始件/云南民族大学/{文学院,教育学院,社会学院,马克思主义学院}/'}
    path, n = emit_migration(SCHOOL, CODE, agg, src, MIG,
                             scope_extra='学院级双端名单(仅文/教育/社会/马克思4学院,非全校)；双端表内全部行=复试人数')
    print('migration:', path, n, 'rows; problems:', len(problems) + len(probs))
    out_json(SCHOOL, {'red_line_dropped': problems, 'verify': probs}, 'problems.json')
    log_source(SCHOOL, ['[0232] 文学院13专业双端xls https://web.ymu.edu.cn/whycm/info/1411/10872.htm',
                        '[0232] 教育学院一志愿双端xls https://web.ymu.edu.cn/jyxy/info/1042/6883.htm',
                        '[0232] 社会学院双端pdf https://web.ymu.edu.cn/shxy/info/1461/5671.htm',
                        '[0232] 马克思主义学院双端pdf https://web.ymu.edu.cn/mks/info/1301/6321.htm',
                        f'[0232] 复试{nf}/拟录取{nl} → {n} 行（4学院部分覆盖）'])


if __name__ == '__main__':
    main()
