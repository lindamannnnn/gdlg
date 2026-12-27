# -*- coding: utf-8 -*-
"""太原理工大学 2026 复录比推算（迁移号 0213）
来源: gs.tyut.edu.cn
  - 一志愿复试名单 PDF: /__local/C/1F/02/A7456CBCCB39C9EC699BC115586_B9FF546E_F5291.pdf
    (学院代码/学院名称/专业代码/专业名称/学习方式/考生编号/姓名/政治/外语/业务课一/业务课二/总分)
  - 一志愿拟录取名单公示(info/1261/15649.htm)附件 PDF:
    /__local/3/91/82/57C0EDCA2879AD0D5B22C8623B8_581A69CE_CD34D.pdf
    (学院代码/学院名称/专业代码/专业名称/学习方式/考生编号/姓名/初试成绩/复试成绩/总成绩/备注)
口径: 复录比=复试人数÷统考录取; 两端均为一志愿名单(考生编号前5位=10112),调剂另批公示不纳入。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, aggregate, verify,
                      emit_migration, out_json, log_source, CAND_RE2)

SCHOOL = '太原理工大学'
CODE = '10112'
MIG = 213
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)

FUSHI_URL = 'https://www.gs.tyut.edu.cn/__local/C/1F/02/A7456CBCCB39C9EC699BC115586_B9FF546E_F5291.pdf'
LUQU_URL = 'https://www.gs.tyut.edu.cn/__local/3/91/82/57C0EDCA2879AD0D5B22C8623B8_581A69CE_CD34D.pdf'
PAGE = 'https://www.gs.tyut.edu.cn/info/1261/15649.htm'


def load(url, name):
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        d = fetch(url)
        assert d[:4] == b'%PDF', d[:40]
        save_raw(SCHOOL, name, d)
    return p


def parse(path, kind):
    """每页一张表且带表头。返回标准行。"""
    rows = []
    n_pages = 0
    for pno, t in parse_pdf_tables(path):
        n_pages += 1
        if not t:
            continue
        head = ''.join(t[0])
        if '考生编号' not in head:
            # 跨页无表头的防御: 该校名单每页均有表头; 若无则沿用固定列位
            col = {'xueyuan': 1, 'code': 2, 'major': 3, 'mode': 4, 'cand': 5, 'name': 6}
            data = t
        else:
            h = [re.sub(r'\s+', '', c) for c in t[0]]
            col = {'xueyuan': h.index('学院名称'), 'code': h.index('专业代码'),
                   'major': h.index('专业名称'), 'mode': h.index('学习方式'),
                   'cand': h.index('考生编号'), 'name': h.index('姓名')}
            data = t[1:]
        for r in data:
            cells = [(c or '').strip() for c in r]
            if len(cells) <= max(col.values()):
                continue
            cand = cells[col['cand']]
            if not CAND_RE2.search(cand):
                m = CAND_RE2.search(' '.join(cells))
                if not m:
                    continue
                cand = m.group(1)
            direction = cells[col['mode']]
            direction = '非全日制' if '非全' in direction else '全日制'
            rows.append({'college': re.sub(r'\s+', '', cells[col['xueyuan']]),
                         'code': cells[col['code']].strip(),
                         'major': re.sub(r'\s+', '', cells[col['major']]),
                         'direction': direction,
                         'cand': cand, 'kind': kind, 'note': ''})
    return rows, n_pages


def main():
    os.makedirs(RAW, exist_ok=True)
    fu_path = load(FUSHI_URL, '一志愿复试名单.pdf')
    lu_path = load(LUQU_URL, '一志愿拟录取名单.pdf')
    fu_rows, np1 = parse(fu_path, '复试')
    lu_rows, np2 = parse(lu_path, '拟录取')
    print(f'复试 {len(fu_rows)} 行 ({np1}页), 拟录取 {len(lu_rows)} 行 ({np2}页)')
    all_rows = fu_rows + lu_rows
    agg = aggregate(all_rows, CODE)
    problems, report = verify(agg, SCHOOL)
    # 组级红线: 录取>复试(剔调剂后) 的组剔除
    bad = []
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['luqu'] > 0 and tongkao > a['fushi']:
            bad.append((k, a['fushi'], tongkao))
            del agg[k]
    for b in bad:
        problems.append(f'录取>复试,剔除组: {b}')
    scope_extra = ('两端均为一志愿名单(复试名单+拟录取名单,考生编号前5位=10112);'
                   '调剂考生另行公示未纳入;推免名单不在本口径;'
                   '复试人数=进入复试名单人数(含缺考未参加者,无法识别)')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'gs.tyut.edu.cn',
        'label': '太原理工大学2026年硕士研究生招生一志愿复试名单+一志愿拟录取名单公示',
        'article_url': PAGE,
        'title': '太原理工大学2026年硕士研究生招生一志愿拟录取名单公示',
        'file': '复录比管线/原始件/太原理工大学/',
    }, MIG, scope_extra=scope_extra)
    out_json(SCHOOL, {'fushi_rows': len(fu_rows), 'luqu_rows': len(lu_rows),
                      'problems': problems, 'report': report, 'rows': n, 'mig': MIG})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [
        f'{PAGE} | 一志愿拟录取名单公示页',
        f'{LUQU_URL} | 一志愿拟录取名单.pdf | {len(lu_rows)}行',
        f'{FUSHI_URL} | 一志愿复试名单.pdf | {len(fu_rows)}行',
    ])


if __name__ == '__main__':
    main()
