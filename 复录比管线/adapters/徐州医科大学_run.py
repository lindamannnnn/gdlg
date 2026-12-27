#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""徐州医科大学(10313) 2026 复录比推算。
路线C(校级双端,编号打码): 一志愿复试名单.pdf(938人) + 一志愿拟录取名单.pdf(752人)
  + 拟录取名单第二批.pdf(650人,其中10313编号68人按非外校调剂计入统考录取,582人外校调剂剔除)。
死穴: 校级名单均无学院/专业列(按姓名排序,编号中间打码),学院级公示未发现 → 全校单组,partial。
届次校验: 编号可见位第6位年份码全为'6'(2026届)。
"""
import os, re, sys
import pymupdf

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import (emit_migration, out_json, log_source)

SCHOOL, CODE = '徐州医科大学', '10313'
RAW = os.path.join(BASE, '原始件', SCHOOL)

MASK_RE = re.compile(r'(1\d{4})(\d)?\*+(\d{4,6})')


def count_pdf(fn):
    doc = pymupdf.open(os.path.join(RAW, fn))
    txt = '\n'.join(p.get_text() for p in doc)
    ids = MASK_RE.findall(txt)
    uniq = set(''.join(t) for t in ids)
    prefix = [t[0] for t in ids]
    years = [t[1] for t in ids if t[1]]
    bad_year = [y for y in years if y != '6']
    assert not bad_year, f'{fn} 含非2026届编号: {bad_year[:5]}'
    return len(ids), len(uniq), prefix


def main():
    n_fs, u_fs, _ = count_pdf('一志愿复试名单.pdf')
    n_lq1, u_lq1, p1 = count_pdf('一志愿拟录取名单.pdf')
    n_lq2, u_lq2, p2 = count_pdf('拟录取名单第二批.pdf')
    assert n_fs == u_fs and n_lq1 == u_lq1 and n_lq2 == u_lq2, '编号重复,需检查'
    own2 = sum(1 for p in p2 if p == CODE)
    tj2 = n_lq2 - own2
    not_own1 = sum(1 for p in p1 if p != CODE)
    assert not_own1 == 0, f'一志愿拟录取含外校编号{not_own1}人,需检查'
    fushi = n_fs
    tongkao = n_lq1 + own2
    luqu_total = n_lq1 + n_lq2
    print(f'复试{fushi} / 一志愿录取{n_lq1} / 第二批{own2}(本校)+{tj2}(外校调剂) '
          f'→ 统考录取{tongkao}, ratio={fushi/tongkao:.2f}')
    agg = {('全校(名单未区分学院专业)', '', '全校合计', ''): dict(
        fushi=fushi, luqu=luqu_total, luqu_tiaoji=tj2, luqu_unknown_id=0)}
    scope = ('校级名单按姓名排序、无学院/专业列且考生编号中间打码(前5位及年份位可见),'
             '无法拆分专业组,仅产出全校单组(partial);'
             '复试端=一志愿复试名单PDF938人(938个编号去重一致);'
             '录取端=一志愿拟录取名单PDF752人(全部10313编号)+第二批拟录取650人中本校编号68人'
             '(第二批582人为外校调剂,按编号前5位≠10313剔除);'
             '编号第6位年份码全为6,确认为2026届;学院级公示页检索未发现')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '徐州医科大学研究生院',
        'label': '徐州医科大学2026年硕士研究生一志愿复试名单+一志愿拟录取名单+拟录取名单(第二批)',
        'article_url': 'https://yjs.xzhmu.edu.cn/info/1247/7072.htm',
        'title': '徐州医科大学2026年硕士研究生一志愿复试名单/一志愿拟录取名单/拟录取名单(第二批)',
        'file': '复录比管线/原始件/徐州医科大学/',
    }, 300, scope_extra=scope)
    out_json(SCHOOL, {'stats': {'fushi': fushi, 'luqu_yizhi': n_lq1,
                                'luqu_dierpi_own': own2, 'luqu_dierpi_tiaoji': tj2,
                                'tongkao': tongkao, 'ratio': round(fushi / tongkao, 2)},
                      'partial': '校级名单无专业列,全校单组',
                      'rows': n})
    log_source(SCHOOL, [
        'https://yjs.xzhmu.edu.cn/info/1247/7072.htm | 一志愿复试名单 | PDF 938人(编号103136****打码,无专业列)',
        'https://yjs.xzhmu.edu.cn/info/1247/7093.htm | 一志愿拟录取名单 | PDF 752人(10313*打码)',
        'https://yjs.xzhmu.edu.cn/info/1247/7107.htm | 拟录取名单(第二批) | PDF 650人(本校编号68/外校调剂582)',
        'https://yjs.xzhmu.edu.cn/info/1247/7106.htm | 调剂复试名单 | 未用于计数(分子只取一志愿复试)',
        '备注: 校级名单无学院/专业列为死穴,仅全校单组,状态partial'])
    print('migration:', path, 'rows:', n)


if __name__ == '__main__':
    main()
