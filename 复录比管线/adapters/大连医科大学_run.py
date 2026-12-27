#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""大连医科大学(10161) 2026 复录比推算。
路线C: 一志愿复试名单.zip(16个院系PDF,含院系代码/专业/方向)
  + 一志愿拟录取名单.pdf(26页,含是否拟录取列,取'是') + 一志愿士兵专项复试/拟录取PDF
  + 调剂拟录取名单.pdf(20页,含第一批/第二批,本校编号计统考,外校剔除)。
聚合键: (院系名称,专业代码,专业,研究方向)。拟录取侧用(院系代码,代码,方向)对齐院系名称。
跨页: 每页自带表头;并用全文编号计数交叉校验。届次: 编号第6位='6'。
"""
import os, re, sys, glob
import pymupdf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import (parse_pdf_tables, emit_migration, out_json, log_source)

SCHOOL, CODE = '大连医科大学', '10161'
RAW = os.path.join(BASE, '原始件', SCHOOL)
CAND = re.compile(r'\b(1\d{14})\b')


def norm(s):
    return re.sub(r'\s+', '', (s or '').replace('\n', ''))


def year_check(path):
    doc = pymupdf.open(path)
    txt = ''.join(p.get_text() for p in doc)
    cands = CAND.findall(txt)
    bad = [c for c in cands if c[5] != '6']
    assert not bad, f'{os.path.basename(path)} 含非2026届编号: {bad[:5]}'
    return len(set(cands))


def parse_rows(path, layout, admit_col=None, admit_yes=None):
    rows, seen = [], set()
    for pno, t in parse_pdf_tables(path):
        for r in t:
            cells = [norm(c) for c in r]
            if len(cells) <= max(layout.values()):
                continue
            m = CAND.search(cells[layout['cand']]) if layout['cand'] < len(cells) else None
            if not m:
                continue
            cand = m.group(1)
            if cand in seen:
                continue
            seen.add(cand)
            d = {'cand': cand}
            for k, j in layout.items():
                if k != 'cand':
                    d[k] = cells[j] if j < len(cells) else ''
            rows.append(d)
    return rows, len(seen)


def main():
    fs_dir = os.path.join(RAW, '一志愿复试zip')
    lq_path = os.path.join(RAW, '一志愿拟录取名单.pdf')
    tj_path = os.path.join(RAW, '调剂拟录取名单.pdf')

    fs_layout = dict(collegecode=0, college=1, code=2, major=3, dircode=4,
                     direction=5, name=6, cand=7, note=12)
    lq_layout = dict(collegecode=0, college=1, code=2, major=3, dircode=4,
                     direction=5, name=6, cand=7, admit=13)

    fs_rows, n_fs = [], 0
    n_fs_txt = 0
    fs_layout_n = {k: v for k, v in fs_layout.items() if k != 'note'}
    for p in sorted(glob.glob(os.path.join(fs_dir, '*.pdf'))):
        n_full = year_check(p)
        n_fs_txt += n_full
        rs, n = parse_rows(p, fs_layout)
        if n == 0 and n_full > 0:  # 无备注列的12列布局
            rs, n = parse_rows(p, fs_layout_n)
            for r in rs:
                r['note'] = ''
        assert n == n_full, f'{os.path.basename(p)} 解析{n}!=全文{n_full}'
        fs_rows.extend(rs)
        n_fs += n
    # 士兵专项复试/拟录取(布局: 复试无备注列; 拟录取含是否列)
    sp_fs_path = os.path.join(RAW, '一志愿士兵复试名单.pdf')
    sp_lq_path = os.path.join(RAW, '一志愿士兵拟录取.pdf')
    n_sp_txt = year_check(sp_fs_path)
    n_splq_txt = year_check(sp_lq_path)
    sp_rows, n_sp = parse_rows(sp_fs_path, dict(collegecode=0, college=1, code=2,
                                                major=3, dircode=4, direction=5,
                                                name=6, cand=7))
    splq_rows, n_splq = parse_rows(sp_lq_path, lq_layout)

    n_lq_txt = year_check(lq_path)
    n_tj_txt = year_check(tj_path)
    lq_rows, n_lq = parse_rows(lq_path, lq_layout)
    tj_rows, n_tj = parse_rows(tj_path, dict(batch=0, collegecode=1, college=2,
                                             code=3, major=4, dircode=5, direction=6,
                                             name=7, cand=8, note=12))
    print(f'复试 rows={n_fs}(全文{n_fs_txt}) 士兵复试 rows={n_sp}(全文{n_sp_txt}) '
          f'一志愿拟录取 rows={n_lq}(全文{n_lq_txt}) 调剂拟录取 rows={n_tj}(全文{n_tj_txt})')
    assert n_fs == n_fs_txt, '复试名单跨页漏行'

    problems = []
    # 拟录取名单只取 是否拟录取=是
    yes_rows = [r for r in lq_rows if r.get('admit') == '是']
    no_rows = [r for r in lq_rows if r.get('admit') != '是']
    sp_yes = [r for r in splq_rows if r.get('admit') == '是']
    print(f'拟录取名单: 是={len(yes_rows)} 否={len(no_rows)} 士兵拟录取是={len(sp_yes)}')
    yes_rows = yes_rows + sp_yes

    agg = {}

    def add(kind, college, code, major, direction, cand):
        k = (college, code, major, direction)
        a = agg.setdefault(k, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0})
        if kind == 'fushi':
            a['fushi'] += 1
        else:
            a['luqu'] += 1
            if not cand.startswith(CODE):
                a['luqu_tiaoji'] += 1

    for r in fs_rows:
        if any(k in r.get('note', '') for k in ('放弃', '缺考', '未参加')):
            continue
        add('fushi', r['college'], r['code'], r['major'], r['direction'], r['cand'])
    for r in sp_rows:
        add('fushi', r['college'], r['code'], r['major'], r['direction'], r['cand'])
    # (院系代码,代码,方向) -> 院系名称 映射(以复试侧为准)
    cmap = {}
    for r in fs_rows + sp_rows:
        cmap.setdefault((r['collegecode'], r['code'], r['direction']), r['college'])
    not_own = [r for r in yes_rows if not r['cand'].startswith(CODE)]
    if not_own:
        problems.append(f'一志愿拟录取含外校编号{len(not_own)}人,按调剂剔除')
    for r in yes_rows:
        col = cmap.get((r['collegecode'], r['code'], r['direction']), r['college'])
        add('luqu', col, r['code'], r['major'], r['direction'], r['cand'])
    tj_own = tj_out = 0
    for r in tj_rows:
        col = cmap.get((r['collegecode'], r['code'], r['direction']), r['college'])
        add('luqu', col, r['code'], r['major'], r['direction'], r['cand'])
        if r['cand'].startswith(CODE):
            tj_own += 1
        else:
            tj_out += 1
    print(f'调剂拟录取: 本校编号{tj_own}(计入统考) 外校{tj_out}(剔除)')

    bad = [(k, a['fushi'], a['luqu'] - a['luqu_tiaoji'])
           for k, a in agg.items()
           if a['fushi'] > 0 and a['luqu'] - a['luqu_tiaoji'] > a['fushi']]
    for k, tf, tk in bad:
        problems.append(f'组级录取>复试,剔除: {k} 复试{tf}/统考录取{tk}')
        del agg[k]
    zero = [k for k, a in agg.items() if a['fushi'] == 0]
    for k in zero:
        problems.append(f'仅有录取无复试端(调剂新增专业/方向),剔除: {k}')
        del agg[k]

    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    ttj = sum(a['luqu_tiaoji'] for a in agg.values())
    print(f'组数={len(agg)} 复试合计={tf} 拟录取合计={tl}(含调剂{ttj}) 统考录取={tl-ttj} 全校比={tf/(tl-ttj):.2f}')
    scope = ('一志愿复试名单zip(16个院系PDF,全编号,含院系代码/专业/方向)+一志愿士兵专项复试名单;'
             '录取端=一志愿拟录取名单PDF(26页,含是否拟录取列,取"是")+一志愿士兵拟录取+'
             f'调剂拟录取PDF(第一批+第二批,本校编号{tj_own}人计入统考,外校{tj_out}人剔除);'
             '聚合键(院系,专业代码,专业,研究方向);每页自带表头并按全文编号计数交叉校验;'
             '编号第6位年份码全为6确认2026届;推免13人走单独公示不在统考名单内;'
             '官方通报统考一志愿955人/调剂935人可作交叉验证')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '大连医科大学研究生院',
        'label': '大连医科大学2026年硕士研究生一志愿复试名单(zip分院系)+一志愿/调剂拟录取名单',
        'article_url': 'https://yjs.dmu.edu.cn/info/1017/9273.htm',
        'title': '大连医科大学2026年硕士研究生招生考试第一志愿考生复试公告/拟录取名单公示',
        'file': '复录比管线/原始件/大连医科大学/',
    }, 304, scope_extra=scope)
    out_json(SCHOOL, {'stats': {'fushi': tf, 'luqu': tl, 'tiaoji': ttj,
                                'tongkao': tl - ttj, 'groups': len(agg),
                                'ratio': round(tf / max(1, tl - ttj), 2)},
                      'problems': problems, 'rows': n})
    log_source(SCHOOL, [
        'https://yjs.dmu.edu.cn/info/1017/9273.htm | 一志愿复试公告 | 附件1=分院系复试名单.zip(16个PDF,全编号)',
        'https://yjs.dmu.edu.cn/info/1017/9295.htm | 一志愿拟录取公示 | 附件1 PDF 26页(含是否拟录取列)',
        'https://yjs.dmu.edu.cn/info/1017/9309.htm | 调剂拟录取公示 | 附件1 PDF 20页(第一+二批)',
        '同页附件2=士兵专项复试/拟录取名单(已计入)',
        '交叉验证: 官网通报2026统考一志愿955人/调剂935人(info/1068/9311.htm)'])
    print('PROBLEMS:', len(problems))
    for p in problems[:15]:
        print(' !', p)
    print('migration:', path, 'rows:', n)


if __name__ == '__main__':
    main()
