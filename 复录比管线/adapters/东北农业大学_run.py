# -*- coding: utf-8 -*-
"""东北农业大学 2026 复录比推算（迁移号 0214）
来源: yjs.neau.edu.cn / graduate.neau.edu.cn
  - 一志愿进入复试考生名单 PDF: /__local/F/37/2F/77787C4ECBF186F28FD857D5F7B_82D1340A_3148FF.pdf
    (姓名/考生编号/报考学院/报考专业/研究方向/政治理论/外国语/业务课1/业务课2/总分/备注)
  - 一志愿拟录取名单(yjs.neau.edu.cn/info/1146/4404.htm)附件 PDF:
    /__local/E/5A/FE/4C0FA1DE414F72D83B956AE05EA_D132A94A_224D75.pdf
    (姓名/考生编号/学院/专业/研究方向/学习方式/初试成绩/复试成绩/录取成绩/备注)
口径: 复录比=复试人数÷统考录取; 两端均为一志愿(考生编号前5位=10224),调剂批另行公示不纳入。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, aggregate, verify,
                      emit_migration, out_json, log_source, CAND_RE2)

SCHOOL = '东北农业大学'
CODE = '10224'
MIG = 214
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)

FUSHI_URL = 'https://yjs.neau.edu.cn/__local/F/37/2F/77787C4ECBF186F28FD857D5F7B_82D1340A_3148FF.pdf'
LUQU_URL = 'https://graduate.neau.edu.cn/__local/E/5A/FE/4C0FA1DE414F72D83B956AE05EA_D132A94A_224D75.pdf'
PAGE = 'https://yjs.neau.edu.cn/info/1146/4404.htm'


def load(url, name):
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        d = fetch(url)
        assert d[:4] == b'%PDF', d[:40]
        save_raw(SCHOOL, name, d)
    return p


def parse(path, kind, has_mode):
    """跨页续页处理：仅第 0 页有表头，后续页无表头 → 继承第 0 页列映射。"""
    rows = []
    inherited = None  # (i_cand, i_college, i_major, i_mode)
    for pno, t in parse_pdf_tables(path):
        if not t:
            continue
        head = ''.join(t[0])
        if '考生编号' in head:
            h = [re.sub(r'\s+', '', c) for c in t[0]]
            try:
                i_cand = h.index('考生编号')
                i_college = next(i for i, x in enumerate(h) if x in ('报考学院', '学院'))
                i_major = next(i for i, x in enumerate(h) if x in ('报考专业', '专业'))
                i_mode = h.index('学习方式') if has_mode else None
            except (ValueError, StopIteration):
                continue
            inherited = (i_cand, i_college, i_major, i_mode)
            data = t[1:]
        elif inherited and CAND_RE2.search(' '.join(t[0])):
            i_cand, i_college, i_major, i_mode = inherited
            data = t
        else:
            continue
        for r in data:
            cells = [(c or '').strip() for c in r]
            if len(cells) <= max(i_cand, i_college, i_major):
                continue
            cand = cells[i_cand]
            if not CAND_RE2.search(cand):
                m = CAND_RE2.search(' '.join(cells))
                if not m:
                    continue
                cand = m.group(1)
            direction = ''
            if i_mode is not None and i_mode < len(cells):
                direction = '非全日制' if '非全' in cells[i_mode] else '全日制'
            rows.append({'college': re.sub(r'\s+', '', cells[i_college]),
                         'code': '',
                         'major': re.sub(r'\s+', '', cells[i_major]),
                         'direction': direction,
                         'cand': cand, 'kind': kind, 'note': ''})
    return rows


def main():
    os.makedirs(RAW, exist_ok=True)
    fu_path = load(FUSHI_URL, '一志愿复试名单.pdf')
    lu_path = load(LUQU_URL, '一志愿拟录取名单.pdf')
    fu_rows = parse(fu_path, '复试', has_mode=False)
    lu_rows = parse(lu_path, '拟录取', has_mode=True)
    # 复试名单无学习方式列 → 两端统一不区分学习方式, 按学院+专业聚合
    for r in fu_rows + lu_rows:
        r['direction'] = ''
    print(f'复试 {len(fu_rows)} 行, 拟录取 {len(lu_rows)} 行')
    agg = aggregate(fu_rows + lu_rows, CODE)
    problems, report = verify(agg, SCHOOL)
    bad = []
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['luqu'] > 0 and tongkao > a['fushi']:
            bad.append((k, a['fushi'], tongkao))
            del agg[k]
    for b in bad:
        problems.append(f'录取>复试,剔除组: {b}')
    scope_extra = ('两端均为一志愿名单(一志愿进入复试考生名单+一志愿拟录取名单,'
                   '考生编号前5位=10224);调剂批名单另行公示未纳入;'
                   '复试名单无专业代码仅学院+专业名;复试名单无学习方式列,'
                   '故按学院+专业聚合不区分全日制/非全日制;复试人数含未参加者(无法识别)')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjs.neau.edu.cn',
        'label': '东北农业大学2026年一志愿硕士研究生复试名单+拟录取名单',
        'article_url': PAGE,
        'title': '东北农业大学2026年一志愿硕士研究生考生拟录取名单',
        'file': '复录比管线/原始件/东北农业大学/',
    }, MIG, scope_extra=scope_extra)
    out_json(SCHOOL, {'fushi_rows': len(fu_rows), 'luqu_rows': len(lu_rows),
                      'problems': problems, 'report': report, 'rows': n, 'mig': MIG})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [
        f'{PAGE} | 一志愿拟录取名单页',
        f'{LUQU_URL} | 一志愿拟录取名单.pdf | {len(lu_rows)}行',
        f'{FUSHI_URL} | 一志愿进入复试考生名单.pdf | {len(fu_rows)}行',
    ])


if __name__ == '__main__':
    main()
