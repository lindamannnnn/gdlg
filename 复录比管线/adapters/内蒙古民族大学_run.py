#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内蒙古民族大学(10136) 2026 复录比推算。
唯一可用来源：校级《2026年硕士研究生招生考试一志愿复试成绩及拟录取结果公示》附件PDF
（原公示页 yjsy.imun.edu.cn/info/1083/1494.htm 已404，附件 __local/B/6E/7A/...11903.pdf 幸存）。
该PDF仅1页21行，覆盖 管理学院/临床医学院/马克思主义学院/外国语学院 4个学院的一志愿考生，
经educity镜像(含草业/动科等更多学院,仅10行预览)交叉确认：校级完整名单远大于此，本PDF为残缺片段。
27个学院子站全量爬取(64个列表页)无一志愿名单；调剂批次公示不计入口径。
双端同表：每行既有复试成绩又有拟录取结果(21行全部"拟录取")→ 各组复试=录取, ratio=1.00。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import parse_pdf_tables, aggregate, verify, emit_migration, out_json

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '内蒙古民族大学')
SCHOOL = '内蒙古民族大学'
CODE = '10136'
MIG_NO = 273

rows = []
tabs = parse_pdf_tables(os.path.join(RAW, '一志愿复试成绩及拟录取结果.pdf'))
for pno, t in tabs:
    for r in t[1:]:
        if len(r) < 12 or not re.match(r'10136\d{8,10}', (r[3] or '').strip()):
            continue
        college, code, major = r[0].strip(), r[1].strip(), re.sub(r'\s+', '', r[2])
        cand, name, form, result = r[3].strip(), r[4].strip(), r[5].strip(), r[11].strip()
        rows.append({'kind': '复试', 'cand': cand, 'name': name,
                     'college': college, 'code': code, 'major': major, 'direction': form})
        if result == '拟录取':
            rows.append({'kind': '拟录取', 'cand': cand, 'name': name,
                         'college': college, 'code': code, 'major': major, 'direction': form})
print('rows:', len(rows))

# 届次鉴定：考生编号第6位须为'6'
bad = [r['cand'] for r in rows if len(r['cand']) >= 6 and r['cand'][5] != '6']
print('非2026届编号:', bad)

agg = aggregate(rows, CODE)
problems, rep = verify(agg, SCHOOL)
print(rep)
problems.append('校级一志愿公示页已撤(404)，附件PDF仅4学院21人，为残缺片段(educity镜像显示草业/动科等更多学院存在)')
problems.append('27个学院子站未发布一志愿名单；调剂批次未计入口径')

source_meta = {'site': 'yjsy.imun.edu.cn', 'label': '校级一志愿复试成绩及拟录取结果公示(残缺附件)',
               'article_url': 'https://yjsy.imun.edu.cn/info/1083/1494.htm (404; 附件 __local/B/6E/7A/...11903.pdf 幸存)',
               'title': '内蒙古民族大学2026年硕士研究生招生考试一志愿复试成绩及拟录取结果公示',
               'file': '一志愿复试成绩及拟录取结果.pdf'}
path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO,
                         scope_extra='原公示页404,附件仅4学院21人(残缺);21人全部拟录取,ratio=1.00;调剂批未计')
print('migration:', path, n, 'rows')
out_json(SCHOOL, {'rows': rows, 'problems': problems,
                  'agg': {str(k): {kk: (list(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()} for k, v in agg.items()}},
         name='聚合_内蒙古民族大学.json')
print('problems:', problems)
