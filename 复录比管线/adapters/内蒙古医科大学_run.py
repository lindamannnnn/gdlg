#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内蒙古医科大学(10132) 2026 复录比推算。
路线C: 一志愿复试名单.pdf(33页,含报考院系/专业代码/研究方向)
  + 一志愿拟录取.pdf(38页,专业代码+研究方向)
  + 第一次/第二次调剂拟录取.pdf(识别本校编号计入统考录取,外校编号记调剂剔除)。
聚合键: (报考院系, 专业代码, 专业, 研究方向)。拟录取侧无院系列,按(代码,研究方向)对齐复试侧院系。
跨页续页: 第2页起无表头,列位置固定,按列索引解析,并用全文正则编号计数交叉校验。
届次校验: 编号第6位(0基索引5)年份码='6'。
"""
import os, re, sys, collections
import pymupdf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import (parse_pdf_tables, emit_migration, out_json, log_source)

SCHOOL, CODE = '内蒙古医科大学', '10132'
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


def parse_rows(path, layout):
    """layout: dict(col -> idx)。返回 list[dict]。跨页表无表头,列位置固定。"""
    rows, seen = [], set()
    for pno, t in parse_pdf_tables(path):
        for r in t:
            cells = [norm(c) for c in r]
            if len(cells) <= max(layout.values()):
                continue
            ci = layout['cand']
            m = CAND.search(cells[ci]) if ci < len(cells) else None
            if not m:
                continue  # 表头行/空行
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
    fs_path = os.path.join(RAW, '一志愿复试名单.pdf')
    lq_path = os.path.join(RAW, '一志愿拟录取.pdf')
    tj_paths = [os.path.join(RAW, '第一次调剂拟录取.pdf'),
                os.path.join(RAW, '第二次调剂拟录取.pdf')]

    n_fs_txt = year_check(fs_path)
    n_lq_txt = year_check(lq_path)
    n_tj_txt = sum(year_check(p) for p in tj_paths)

    fs_rows, n_fs = parse_rows(fs_path, dict(cand=0, name=1, college=2, code=3,
                                             major=4, direction=5, note=11))
    lq_rows, n_lq = parse_rows(lq_path, dict(cand=0, name=1, code=2, major=3,
                                             dircode=4, direction=5, note=9))
    tj_rows = []
    for p in tj_paths:
        # 调剂拟录取PDF列布局含复试院系列: cand,name,院系,code,major,dircode,direction,...,note
        rs, _ = parse_rows(p, dict(cand=0, name=1, college=2, code=3, major=4,
                                   dircode=5, direction=6, note=10))
        tj_rows.extend(rs)
    print(f'复试 rows={n_fs} (全文编号{n_fs_txt})  一志愿拟录取 rows={n_lq} (全文{n_lq_txt})  调剂拟录取 rows={len(tj_rows)} (全文{n_tj_txt})')
    assert n_fs == n_fs_txt, '复试名单跨页漏行'
    assert n_lq == n_lq_txt, '拟录取名单跨页漏行'

    # 研究方向归一: 复试侧形如 '00|不区分研究方向'
    def dtext(s):
        s = norm(s)
        return s.split('|', 1)[-1] if '|' in s else s

    # 院系映射: (code, dirtext) -> 院系 (来自复试侧)
    college_map = {}
    for r in fs_rows:
        college_map.setdefault((r['code'], dtext(r['direction'])), r['college'])

    problems = []
    not_own_lq = [r for r in lq_rows if not r['cand'].startswith(CODE)]
    if not_own_lq:
        problems.append(f'一志愿拟录取含外校编号{len(not_own_lq)}人,按调剂剔除')

    agg = {}

    def key_of(college, code, major, direction):
        return (college, code, major, direction)

    def add(kind, college, code, major, direction, cand):
        k = key_of(college, code, major, direction)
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
        add('fushi', r['college'], r['code'], r['major'], dtext(r['direction']), r['cand'])
    for r in lq_rows:
        dt = dtext(r['direction'])
        college = college_map.get((r['code'], dt), '')
        add('luqu', college, r['code'], r['major'], dt, r['cand'])
    tj_own = tj_out = 0
    for r in tj_rows:
        dt = dtext(r['direction'])
        college = college_map.get((r['code'], dt), '')
        add('luqu', college, r['code'], r['major'], dt, r['cand'])
        if r['cand'].startswith(CODE):
            tj_own += 1
        else:
            tj_out += 1
    print(f'调剂拟录取: 本校编号{tj_own}(计入统考) 外校{tj_out}(剔除)')

    # 质量红线: ratio>=1.0 过滤
    bad = []
    for k, a in agg.items():
        tk = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tk > a['fushi']:
            bad.append((k, a['fushi'], tk))
    for k, tf, tk in bad:
        problems.append(f'组级录取>复试,剔除: {k} 复试{tf}/统考录取{tk}')
        del agg[k]
    zero_fushi = [k for k, a in agg.items() if a['fushi'] == 0]
    for k in zero_fushi:
        problems.append(f'仅有录取无复试端(调剂新增专业?),剔除: {k}')
        del agg[k]

    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    ttj = sum(a['luqu_tiaoji'] for a in agg.values())
    print(f'组数={len(agg)} 复试合计={tf} 拟录取合计={tl}(含调剂{ttj}) 统考录取={tl-ttj} 全校比={tf/(tl-ttj):.2f}')

    scope = ('一志愿复试名单PDF(33页,含报考院系/专业/研究方向)+一志愿拟录取PDF(38页)配对,'
             f'聚合键(院系,专业代码,研究方向);拟录取侧无院系列,按(专业代码,研究方向)回查复试侧院系;'
             f'调剂拟录取两批共{len(tj_rows)}人:本校编号{tj_own}人计入统考录取,外校编号{tj_out}人按前5位≠10132剔除;'
             '跨页续页无表头按固定列位解析,与全文编号计数交叉校验一致;'
             '编号第6位年份码全为6确认2026届;推免名单(2025-09公示)不在统考名单内')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '内蒙古医科大学研究生院',
        'label': '内蒙古医科大学2026年硕士研究生一志愿复试名单+一志愿/调剂拟录取名单',
        'article_url': 'https://yjsy.immu.edu.cn/info/1051/6345.htm',
        'title': '内蒙古医科大学2026年硕士研究生招生考试一志愿进入复试考生名单/一志愿及调剂拟录取名单',
        'file': '复录比管线/原始件/内蒙古医科大学/',
    }, 302, scope_extra=scope + '；(修正迁移:0301因调剂拟录取PDF列布局误解析作废,以本号为准)')
    out_json(SCHOOL, {'stats': {'fushi': tf, 'luqu': tl, 'tiaoji': ttj,
                                'tongkao': tl - ttj, 'groups': len(agg),
                                'ratio': round(tf / max(1, tl - ttj), 2)},
                      'problems': problems, 'rows': n})
    log_source(SCHOOL, [
        'https://yjsy.immu.edu.cn/info/1051/6345.htm | 一志愿进入复试名单 | PDF33页,含院系/专业/研究方向',
        'https://yjsy.immu.edu.cn/info/1051/6425.htm | 一志愿拟录取名单 | PDF38页',
        'https://yjsy.immu.edu.cn/info/1051/6575.htm | 第一次调剂拟录取 | PDF',
        'https://yjsy.immu.edu.cn/info/1051/6675.htm | 第二次调剂拟录取 | PDF',
        'https://yjsy.immu.edu.cn/info/1051/6775.htm | 总拟录取公示(05-06) | 未单独使用(为前几批汇总)'])
    print('PROBLEMS:', problems)
    print('migration:', path, 'rows:', n)


if __name__ == '__main__':
    main()
