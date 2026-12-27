#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""锦州医科大学(10160) 2026 复录比推算。
路线C: 一志愿复试名单.pdf(18页,护理学院页附件镜像,含院系/专业/方向)
  + 一志愿拟录取.pdf(15页,yjsc官网__local直链) + 调剂1/2/3批拟录取PDF。
调剂4/5/6批官网公示页已撤(404),仅有打码镜像无法使用 → 记入problems,
其中本校编号(校内调剂/递补)漏计,复录比或小幅偏高。
聚合键: (专业代码,专业); 院系取复试侧命名(两侧院系命名不一致: 食品与健康学院/食品科学与工程学院、
健康管理学院/人文与管理学院等,方向在录取时被重分配,故院系级与方向级均不可用)。
迁移0305(修正): 替代0303。届次校验: 编号第6位='6'。
"""
import os, re, sys
import pymupdf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import (parse_pdf_tables, emit_migration, out_json, log_source)

SCHOOL, CODE = '锦州医科大学', '10160'
RAW = os.path.join(BASE, '原始件', SCHOOL)
CAND = re.compile(r'\b(1\d{14})\b')


def norm(s):
    return re.sub(r'\s+', '', (s or '').replace('\n', ''))


def year_check(path):
    """编号第6位年份码: '6'=2026届; 锦州拟录取名单编号为 10160+0+... 体系(见scope说明),
    仅遇明显旧届(第6位∈1-5)才报错。"""
    doc = pymupdf.open(path)
    txt = ''.join(p.get_text() for p in doc)
    cands = CAND.findall(txt)
    bad = [c for c in cands if c[5] in '12345']
    assert not bad, f'{os.path.basename(path)} 含旧届次编号: {bad[:5]}'
    return len(set(cands))


def parse_rows(path, layout):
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
    fs_path = os.path.join(RAW, '一志愿复试名单.pdf')
    lq_path = os.path.join(RAW, '一志愿拟录取.pdf')
    tj_paths = [os.path.join(RAW, f'调剂{i}拟录取.pdf') for i in (1, 2, 3)]

    n_fs_txt = year_check(fs_path)
    n_lq_txt = year_check(lq_path)

    fs_rows, n_fs = parse_rows(fs_path, dict(cand=0, name=1, college=3, code=4,
                                             major=5, dircode=6, direction=7, note=13))
    lq_rows, n_lq = parse_rows(lq_path, dict(cand=0, name=1, college=2, code=3,
                                             major=4, direction=5))
    tj_rows = []
    for p in tj_paths:
        rs, _ = parse_rows(p, dict(cand=0, name=1, college=2, code=3,
                                   major=4, direction=5))
        tj_rows.extend(rs)
    print(f'复试 rows={n_fs}(全文{n_fs_txt}) 一志愿拟录取 rows={n_lq}(全文{n_lq_txt}) 调剂1-3批 rows={len(tj_rows)}')
    assert n_fs == n_fs_txt, '复试名单跨页漏行'
    assert n_lq == n_lq_txt, '拟录取名单跨页漏行'

    problems = []
    agg = {}
    colmap = {}

    def add(kind, college, code, major, cand):
        k = (code, major)
        a = agg.setdefault(k, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0})
        if kind == 'fushi':
            a['fushi'] += 1
            colmap.setdefault(k, college or '不区分院系所')
        else:
            a['luqu'] += 1
            colmap.setdefault(k, college or '不区分院系所')
            if not cand.startswith(CODE):
                a['luqu_tiaoji'] += 1

    for r in fs_rows:
        if any(k in r.get('note', '') for k in ('放弃', '缺考', '未参加')):
            continue
        add('fushi', r['college'], r['code'], r['major'], r['cand'])
    not_own = [r for r in lq_rows if not r['cand'].startswith(CODE)]
    if not_own:
        problems.append(f'一志愿拟录取含外校编号{len(not_own)}人,按调剂剔除')
    for r in lq_rows:
        add('luqu', r['college'], r['code'], r['major'], r['cand'])
    tj_own = tj_out = 0
    for r in tj_rows:
        add('luqu', r['college'], r['code'], r['major'], r['cand'])
        if r['cand'].startswith(CODE):
            tj_own += 1
        else:
            tj_out += 1
    print(f'调剂1-3批: 本校编号{tj_own}(计入统考) 外校{tj_out}(剔除)')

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
    # 二级键 → emit 需要的四元组(院系取复试侧命名, 方向降级为不区分)
    agg = {(colmap.get(k, '不区分院系所'), k[0], k[1], '不区分研究方向'): a
           for k, a in agg.items()}

    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    ttj = sum(a['luqu_tiaoji'] for a in agg.values())
    print(f'组数={len(agg)} 复试合计={tf} 拟录取合计={tl}(含调剂{ttj}) 统考录取={tl-ttj} 全校比={tf/(tl-ttj):.2f}')
    problems.append('调剂第4/5/6批拟录取名单官网公示页已撤(404),仅第三方打码镜像,未计入;'
                    '其中本校编号(校内调剂/递补)漏计,个别组复录比或小幅偏高')
    scope = ('一志愿复试名单PDF(18页,编号101606***体系,第6位=6确认2026届,含院系/专业/方向;'
             '官网原页1131/5308已404,用护理学院官网附件镜像,同名官方文件)+'
             '一志愿拟录取PDF(15页,编号1016002***体系,与复试名单专业分布完全吻合且为2026-03-31公示,'
             '两编号体系无交集但均属本届;yjsc官网__local直链)+'
             f'调剂1-3批拟录取PDF(本校编号{tj_own}人计入统考,外校{tj_out}人剔除);'
             '聚合键(专业代码,专业),院系取复试侧命名(两侧院系命名不一致且方向在录取时被重分配);'
             '调剂4/5/6批已撤页未计入;迁移0303(方向级键错位)作废,以0305为准;')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '锦州医科大学研究生学院',
        'label': '锦州医科大学2026年硕士研究生一志愿复试名单+一志愿/调剂1-3批拟录取名单',
        'article_url': 'https://yjsc.jzmu.edu.cn/zs/tzssyjszs.htm',
        'title': '锦州医科大学2026年硕士研究生招生一志愿复试名单/一志愿及调剂拟录取名单',
        'file': '复录比管线/原始件/锦州医科大学/',
    }, 305, scope_extra=scope)
    out_json(SCHOOL, {'stats': {'fushi': tf, 'luqu': tl, 'tiaoji': ttj,
                                'tongkao': tl - ttj, 'groups': len(agg),
                                'ratio': round(tf / max(1, tl - ttj), 2)},
                      'problems': problems, 'rows': n})
    log_source(SCHOOL, [
        'https://hlxy.jzmu.edu.cn/info/1150/3437.htm | 护理学院页附件:全校一志愿复试名单.pdf | 18页全编号(官网原页yjsc.jzmu.edu.cn/info/1131/5308.htm已404)',
        'https://yjsc.jzmu.edu.cn/info/1097/5327.htm(已404) | 一志愿拟录取通知 | 名单PDF __local/3/B2/A0/CCC801A95ACE4D40E5D02132DD1_A1A79F92_C47E9.pdf 15页',
        '调剂1批: yjsc __local/B/30/ED/3E85985E774AB0BF6DD0C588CFB_F517E749_BF4FD.pdf 12页',
        '调剂2批: yjsc __local/2/32/4C/F34472C7F8453B18F347F81FED3_28B1DE45_18443.pdf 2页',
        '调剂3批: yjsc __local/0/89/38/5A345E9888F57A00C5B54F95A4E_F311799F_DBA6.pdf 2页',
        '调剂4/5/6批: 官网页info/1097/5361等已404,未计入'])
    print('PROBLEMS:', len(problems))
    for p in problems[:15]:
        print(' !', p)
    print('migration:', path, 'rows:', n)


if __name__ == '__main__':
    main()
