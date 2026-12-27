#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""杭州师范大学 2026 复录比推算 adapter（迁移号 0190）— PARTIAL。

实况（2026-12-27 采集）：研究生院汇总页(3183892)链接的 26 个学院一志愿复试名单页
中 20 个已 404；存活 6 个中仅阿里巴巴商学院MBA(非全) 双端齐全
（复试名单 PDF + 拟录取名单 PDF，均含 15 位考生编号）。
马院/经亨颐/外语/物理等学院复试或拟录取附件公示期结束被撤，无法配对。
仅产出 1 个专业组，远低于正常规模，标 partial。
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (pdf_text_lines, verify, emit_migration, out_json,
                      log_source, is_tiaoji)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '杭州师范大学')
SCHOOL, CODE, MIG = '杭州师范大学', '10346', 190

problems = [
    'PARTIAL: 全校26个学院一志愿复试名单页仅6个可访问(其余公示期后404);'
    '仅阿里巴巴商学院MBA(非全)双端齐全产出1组',
    '马克思主义学院: 复试名单xlsx附件404, 拟录取xlsx在但无法配对, 不产出',
    '经亨颐教育学院: 复试xlsx在, 拟录取页已撤(educity仅脱敏转载), 不产出',
    '外国语学院: 复试xlsx在, 拟录取页已撤, 不产出',
    '物理学院: 复试页内嵌名单在, 拟录取页已撤, 不产出',
    '体育学院: 复试页在, 拟录取页已撤, 不产出',
    '经济/公管/法学/人文/数学/材化/生环/信息/工学/基医/公卫/药学/音乐/美术/文创/美育/附属医院: 复试页404, 不产出',
]

CAND = re.compile(r'(1\d{14})')

def scan(path):
    toks = []
    for _, ln in pdf_text_lines(path):
        for t in re.split(r'\s+', ln.strip()):
            if t:
                toks.append(t)
    out = []
    for i, t in enumerate(toks):
        m = CAND.fullmatch(t)
        if m:
            out.append(t)
    return out

rows = []
# 复试端
fushi = scan(os.path.join(RAW, '阿里MBA_复试名单.pdf'))
for c in fushi:
    rows.append({'college': '阿里巴巴商学院', 'code': '125100', 'major': '工商管理',
                 'direction': '非全日制', 'cand': c, 'kind': '复试', 'note': ''})
# 录取端
luqu = scan(os.path.join(RAW, '阿里MBA_拟录取名单.pdf'))
for c in luqu:
    rows.append({'college': '阿里巴巴商学院', 'code': '125100', 'major': '工商管理',
                 'direction': '非全日制', 'cand': c, 'kind': '拟录取',
                 'note': 'tiaoji' if c[:5] != CODE else ''})

from pipeline import aggregate
agg = aggregate(rows, CODE)

drop = []
for key, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        drop.append(key)
        problems.append(f'红线 {key}: 统考录取{tongkao}>复试{a["fushi"]}, 不产出')
for key in drop:
    del agg[key]

probs2, report = verify(agg, SCHOOL)
problems.extend(probs2)

path, nrows = emit_migration(SCHOOL, CODE, agg, {
    'site': '杭州师范大学阿里巴巴商学院',
    'label': '杭州师范大学阿里巴巴商学院2026年MBA招生复试名单+拟录取名单(非全日制一志愿)',
    'article_url': 'https://alimba.hznu.edu.cn/c/2026-03-29/3184183.shtml',
    'title': '杭州师范大学阿里巴巴商学院2026年MBA招生拟录取名单(非全日制一志愿)',
    'file': '复录比管线/原始件/杭州师范大学/',
}, MIG, scope_extra='PARTIAL仅阿里巴巴商学院MBA非全1组;一志愿双端(复试名单PDF+拟录取名单PDF),'
                    '全校其余学院名单公示期结束撤下无法采集')

out_json(SCHOOL, {'status': 'partial', 'problems': problems, 'report': report,
                  'rows': nrows, 'groups': {str(k): v for k, v in agg.items()}})
for ln in report:
    print(ln)
for p in problems:
    print('PROBLEM:', p)
print('migration:', path, 'rows:', nrows)
log_source(SCHOOL, [f'[run] 0190 partial -> {nrows} rows',
                    'https://alimba.hznu.edu.cn/c/2026-03-27/3183796.shtml',
                    'https://alimba.hznu.edu.cn/c/2026-03-29/3184183.shtml',
                    '研究生院一志愿复试名单汇总页 https://yjs.hznu.edu.cn/c/2026-03-30/3183892.shtml (26学院链接20个已404)'])
