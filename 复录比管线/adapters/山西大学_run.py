# -*- coding: utf-8 -*-
"""山西大学 2026 复录比推算（校级双端名单）
复试端: 2026年硕士研究生一志愿复试名单.pdf (+少干/士兵专项复试名单,专业代码按主表映射补齐)
录取端: 2026年硕士研究生拟录取名单.pdf(一志愿) + 拟录取名单(二)(含一志愿递补/调剂一、二批次)
口径: 复录比=复试人数/统考录取; 调剂识别=考生编号前5位!=10108 或 备注含'调剂';
      立功退役军人免试生另行公示不在名单内。
跨页: 每页均重复表头; 无表头时继承上一表列映射。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables,
                      aggregate, verify, emit_migration, out_json, CAND_RE2)

SCHOOL = '山西大学'
CODE = '10108'
MIG_NO = 140  # 号段 0140-0149

FS_MAIN = 'https://yjszsw.sxu.edu.cn/docs/2026-03/afcfd9c817c3407fa48a45d8929ca9fb.pdf'
FS_SG = 'https://yjszsw.sxu.edu.cn/docs/2026-03/d136794418c24912b33e0ce86f8634d3.pdf'   # 少干
FS_SB = 'https://yjszsw.sxu.edu.cn/docs/2026-03/b3de5ee1f38d45fe95c21b3826e02748.pdf'   # 士兵
LQ_1 = 'https://yjszsw.sxu.edu.cn/docs/2026-04/57b6d19bd33948d5a5ca392067e22f55.pdf'    # 拟录取(一志愿)
LQ_2 = 'https://yjszsw.sxu.edu.cn/docs/2026-04/2c581d67d8834fae96dab21b40227981.pdf'    # 拟录取(二)
PAGE_FS = 'https://yjszsw.sxu.edu.cn/sszs.htm'
PAGE_LQ = 'https://yjszsw.sxu.edu.cn/sszs/7ed30a2f81b342e1900baa535ec78236.htm'


def load(url, name):
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     '原始件', SCHOOL, name)
    if not os.path.exists(p):
        data = fetch(url)
        assert data[:4] == b'%PDF', data[:60]
        save_raw(SCHOOL, name, data)
    return p


def norm(s):
    return re.sub(r'\s+', '', s or '')


def parse_list_pdf(path, kind):
    """解析 sxu 名单 PDF → (std_rows, unmatched_special)。kind: '复试'|'拟录取'。
    返回 (rows, n_tables, n_inherited_pages)"""
    rows = []
    col = None
    n_tab = n_inh = 0
    for _pno, tab in parse_pdf_tables(path):
        n_tab += 1
        hi = None
        for i, r in enumerate(tab[:6]):
            j = norm(''.join(r))
            if '考生编号' in j and ('专业' in j or '院所' in j or '报考学院' in j):
                hi = i
                break
        if hi is not None:
            header = [norm(c) for c in tab[hi]]
            col = {'ys': None, 'code': None, 'major': None, 'cand': None,
                   'mode': None, 'note': None}
            for j, h in enumerate(header):
                if col['cand'] is None and '考生编号' in h:
                    col['cand'] = j
                elif col['ys'] is None and ('院所名称' in h or '报考学院' in h or h == '学院名称'):
                    col['ys'] = j
                elif col['code'] is None and '专业代码' in h:
                    col['code'] = j
                elif col['major'] is None and '专业名称' in h:
                    col['major'] = j
                elif col['mode'] is None and '学习方式' in h:
                    col['mode'] = j
                elif col['note'] is None and h == '备注':
                    col['note'] = j
            data_rows = tab[hi + 1:]
        elif col is not None and tab and CAND_RE2.search(' '.join(tab[0] or [])):
            n_inh += 1
            data_rows = tab   # 跨页续页继承
        else:
            continue
        for r in data_rows:
            joined = ' '.join(c or '' for c in r)
            m = CAND_RE2.search(joined)
            if not m:
                continue
            cand = m.group(1)
            get = lambda k: (r[col[k]] if col[k] is not None and col[k] < len(r) else '') or ''
            college = norm(get('ys'))
            code = norm(get('code'))
            major = norm(get('major'))
            mode = norm(get('mode'))
            note = norm(get('note'))
            direction = '非全日制' if '非全' in mode else ('全日制' if '全' in mode else '')
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand, 'kind': kind,
                         'note': 'tiaoji' if '调剂' in note else note})
    return rows, n_tab, n_inh


def main():
    fs_rows, t1, i1 = parse_list_pdf(load(FS_MAIN, '一志愿复试名单.pdf'), '复试')
    print(f'复试主名单: tables={t1} inherited={i1} rows={len(fs_rows)}')
    # (学院,专业名称)->专业代码 映射（用于专项计划名单补代码）
    code_map = {}
    for r in fs_rows:
        if r['code'] and r['major']:
            code_map[(r['college'], r['major'])] = r['code']
    sp_rows = []
    for url, fn in ((FS_SG, '少干计划复试名单.pdf'), (FS_SB, '士兵计划复试名单.pdf')):
        try:
            rr, t2, i2 = parse_list_pdf(load(url, fn), '复试')
            for r in rr:
                if not r['code']:
                    r['code'] = code_map.get((r['college'], r['major']), '')
            print(f'{fn}: tables={t2} inherited={i2} rows={len(rr)}')
            sp_rows += rr
        except Exception as e:
            print('专项名单失败', fn, e)
    lq_rows = []
    for url, fn in ((LQ_1, '拟录取名单一志愿.pdf'), (LQ_2, '拟录取名单二.pdf')):
        rr, t3, i3 = parse_list_pdf(load(url, fn), '拟录取')
        print(f'{fn}: tables={t3} inherited={i3} rows={len(rr)}')
        lq_rows += rr
    all_rows = fs_rows + sp_rows + lq_rows
    agg = aggregate(all_rows, CODE)
    # 备注标注'调剂'但考生编号前5位=本校代码(校内调剂)的，补记为调剂
    from collections import defaultdict
    extra_tj = defaultdict(int)
    for r in lq_rows:
        if r['note'] == 'tiaoji' and r['cand'][:5] == CODE:
            extra_tj[(r['college'], r['code'], r['major'], r['direction'])] += 1
    for k, v in extra_tj.items():
        if k in agg:
            agg[k]['luqu_tiaoji'] += v
    problems, report = verify(agg, SCHOOL)
    # 逐组质量检查: 录取>复试(同key) 记录
    bad = []
    for k, a in agg.items():
        tk = a['luqu'] - a['luqu_tiaoji']
        if tk > a['fushi']:
            bad.append(f'{k}: 统考录取{tk}>复试{a["fushi"]}（剔除该校内调剂行后仍超,疑专项计划/递补错位）')
    problems += bad
    # 质量红线: 统考录取>复试的组不产出行
    bad_keys = {k for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']}
    for k in bad_keys:
        del agg[k]
    scope_extra = ('复试端=全校一志愿复试名单+少干/士兵专项复试名单(专业代码按主表映射);'
                   '录取端=拟录取名单(一志愿)+拟录取名单(二);'
                   '调剂=考生编号前5位!=10108或备注含"调剂"(含校内调剂);'
                   '立功退役军人免试生另行公示不在口径内')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjszsw.sxu.edu.cn',
        'label': '山西大学2026年硕士研究生一志愿复试名单+拟录取名单公示',
        'article_url': PAGE_LQ,
        'title': '山西大学2026年硕士研究生拟录取名单公示',
        'file': '复录比管线/原始件/山西大学/',
    }, MIG_NO, scope_extra=scope_extra)
    out_json(SCHOOL, {'report': report, 'problems': problems, 'mig': MIG_NO, 'rows': n,
                      'totals': {'fushi': sum(a['fushi'] for a in agg.values()),
                                 'luqu': sum(a['luqu'] for a in agg.values()),
                                 'tiaoji': sum(a['luqu_tiaoji'] for a in agg.values())}})
    log_source(SCHOOL, [
        f'{PAGE_LQ} | 拟录取名单公示页 | 2026-04-04',
        f'{FS_MAIN} | 一志愿复试名单.pdf | {len(fs_rows)}行',
        f'{LQ_1} | 拟录取名单.pdf(一志愿)',
        f'{LQ_2} | 拟录取名单(二).pdf | 含一志愿递补+调剂一二批次',
        f'[runner] mig {MIG_NO:04d} rows={n}'])
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)


if __name__ == '__main__':
    main()
