#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""陕西师范大学 emit：直接读 输出/陕西师范大学/聚合.json（已按红线剔除4组），产出迁移 0114。
不重抓数据。partial：文学院/教育学部/新闻传播/地理/食品/材料/体育/商学院专硕复试名单未获取。"""
import os, sys, json, ast
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import emit_migration, out_json

SCHOOL, CODE, MIG_NO = '陕西师范大学', '10718', 114
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

data = json.load(open(os.path.join(BASE, '输出', SCHOOL, '聚合.json'), encoding='utf-8'))
agg = {}
for k, v in data['groups'].items():
    agg[ast.literal_eval(k)] = {'fushi': v['fushi'], 'luqu': v['luqu'],
                                'luqu_tiaoji': v['luqu_tiaoji'],
                                'luqu_unknown_id': v['luqu_unknown_id'], 'names': set()}
# 二次红线检查: 统考录取>复试 或 统考录取<=0(全调剂, 无法算复录比) 的组剔除并记 problems
bad = [k for k, v in agg.items() if 0 < v['fushi'] < v['luqu'] - v['luqu_tiaoji'] or v['luqu'] - v['luqu_tiaoji'] <= 0]
problems = list(data.get('problems', []))
for k in bad:
    v = agg.pop(k)
    problems.append(f'{k}: 统考录取{v["luqu"]-v["luqu_tiaoji"]}无法产出(复试{v["fushi"]}), 该组剔除(二次检查)')
    print('二次剔除:', k)

src = {'site': '陕西师范大学研究生招生信息网',
       'label': '陕西师范大学2026年硕士研究生复试成绩拟录取名单(校级)+各学院复试名单',
       'article_url': 'https://yz.snnu.edu.cn/info/1008/7961.htm',
       'title': '陕西师范大学2026年硕士研究生招生复试录取办法(附各学院复试方案及复试名单)',
       'file': '复录比管线/原始件/陕西师范大学/'}
scope = ('学院级复试名单(一志愿为主)+校级拟录取名单(128页3452人)配对;'
         '文学院/教育学部/新闻传播/地理/食品/材料/体育/商学院专硕等学院复试名单未获取,'
         '已剔除统考录取>复试的4个专业组(复试端不全);partial')
path, n = emit_migration(SCHOOL, CODE, agg, src, MIG_NO, scope_extra=scope)
tf = sum(v['fushi'] for v in agg.values())
tl = sum(v['luqu'] for v in agg.values())
ttj = sum(v['luqu_tiaoji'] for v in agg.values())
print(f'groups={len(agg)} 复试={tf} 拟录取={tl}(调剂{ttj}) migration={path} rows={n}')
# 把 emit 结果回写聚合.json
data['problems'] = problems
data['mig'] = MIG_NO
data['rows'] = n
out_json(SCHOOL, data)
