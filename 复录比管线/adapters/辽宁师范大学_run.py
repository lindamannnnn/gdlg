#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""辽宁师范大学 2026 复录比推算 adapter（迁移号 0191）。

路线：A类双端单表——研究生院《2026年硕士研究生一志愿考生复试成绩》公告页
     (info/1009/1542.htm) 挂 20 个学院 xlsx，每表含 考生编号/专业代码/专业名称/
     学习方式/复试总成绩/录取情况(拟录取/未录取) 列。
口径：复试人数=复试总成绩为数字且>0 的一志愿考生（缺考0分行剔除）；
     统考录取=一志愿拟录取（名单全为一志愿，编号10165开头，无调剂）。
质量红线：某专业组 统考录取>复试 → 不产出、记 problems。
"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_xlsx_rows, verify, emit_migration,
                      out_json, log_source, is_tiaoji)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '辽宁师范大学')
SCHOOL, CODE, MIG = '辽宁师范大学', '10165', 191

INDEX_URL = 'https://yjszs.lnnu.edu.cn/info/1009/1542.htm'

COLLEGES = {
    'guanlixueyuan': '管理学院', 'fazhengxueyuan': '法政学院',
    'jiaoyuxuebu': '教育学部', 'wenxueyuan': '文学院',
    'lishiwenhuaxueyuan': '历史文化学院', 'meishuxueyuan': '美术学院',
    'yinlexueyuan': '音乐学院', 'waiguoyuxueyuan': '外国语学院',
    'tiyuxueyuan': '体育学院', 'shuxuexueyuan': '数学学院',
    'wuliyudianzijishuxueyuan': '物理与电子技术学院',
    'huaxuehuagongxueyuan': '化学化工学院', 'dilikexuexueyuan': '地理科学学院',
    'shengmingkexuexueyuan': '生命科学学院',
    'jisuanjiyurengongzhinengxueyuan': '计算机与人工智能学院',
    'haiyangkechixufazhanyanjiuyuan': '海洋可持续发展研究院',
    'guojijiaoyuxueyuan': '国际教育学院', 'xinlixueyuan': '心理学院',
    'xinliyunaokexueyanjiuyuan': '心理与脑科学研究院',
    'makesizhuyixueyuan': '马克思主义学院',
}

problems, notes = [], []
all_rows = []

for slug, cname in COLLEGES.items():
    fn = f'{slug}2026nianyizhiyuanfushichengji.xlsx'
    local = os.path.join(RAW, fn)
    if not os.path.exists(local):
        url = f'https://yjszs.lnnu.edu.cn/{fn}'
        try:
            data = fetch(url, referer=INDEX_URL)
            save_raw(SCHOOL, fn, data)
        except Exception as e:
            problems.append(f'{cname} xlsx 下载失败: {e}')
            continue
    rows = parse_xlsx_rows(local)
    if not rows:
        problems.append(f'{cname} xlsx 为空')
        continue
    header = [re.sub(r'\s+', '', c) for c in rows[0]]
    # 列定位
    def col(*keys):
        for j, h in enumerate(header):
            if any(k in h for k in keys):
                return j
        return None
    c_cand = col('考生编号')
    c_code = col('报考专业代码', '专业代码')
    c_major = col('报考专业名称', '专业名称')
    c_mode = col('学习方式')
    c_fs = col('复试总成绩')
    c_admit = col('录取情况')
    if None in (c_cand, c_code, c_major, c_admit) or c_fs is None:
        problems.append(f'{cname} 表头识别失败: {header}')
        continue
    n_fs = n_lq = n_abs = 0
    for r in rows[1:]:
        cand = r[c_cand].strip() if c_cand < len(r) else ''
        if not re.fullmatch(r'1\d{14}', cand):
            continue
        code = r[c_code].strip() if c_code < len(r) else ''
        major = re.sub(r'\s+', '', r[c_major]) if c_major < len(r) else ''
        mode = r[c_mode].strip() if c_mode is not None and c_mode < len(r) else ''
        direction = '非全日制' if '非全' in mode else '全日制'
        fs_v = r[c_fs].strip() if c_fs < len(r) else ''
        admit = re.sub(r'\s+', '', r[c_admit]) if c_admit < len(r) else ''
        fs_num = None
        if re.fullmatch(r'\d+(\.\d+)?', fs_v):
            fs_num = float(fs_v)
        attended = fs_num is not None and fs_num > 0
        is_yes = '拟录取' in admit and '未' not in admit and '不' not in admit
        if attended:
            all_rows.append({'college': cname, 'code': code, 'major': major,
                             'direction': direction, 'cand': cand,
                             'kind': '复试', 'note': ''})
            n_fs += 1
        elif is_yes:
            # 录取但成绩缺失的异常行也计入复试
            all_rows.append({'college': cname, 'code': code, 'major': major,
                             'direction': direction, 'cand': cand,
                             'kind': '复试', 'note': '成绩缺失按录取计入'})
            n_fs += 1
        else:
            n_abs += 1
        if is_yes:
            note = 'tiaoji' if cand[:5] != CODE else ''
            all_rows.append({'college': cname, 'code': code, 'major': major,
                             'direction': direction, 'cand': cand,
                             'kind': '拟录取', 'note': note})
            n_lq += 1
    notes.append(f'{cname}: 复试{n_fs} 拟录取{n_lq} 缺考/未参加{n_abs}')

# 聚合
from pipeline import aggregate
agg = aggregate(all_rows, CODE)

# 质量红线：统考录取>复试 → 该组不产出
drop = []
for key, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        drop.append(key)
        problems.append(f'红线 {key[0]} {key[1]}{key[2]}{key[3]}: 统考录取{tongkao}>复试{a["fushi"]}, 复试端不全, 该组不产出')
for key in drop:
    del agg[key]

probs2, report = verify(agg, SCHOOL)
problems.extend(probs2)

path, nrows = emit_migration(SCHOOL, CODE, agg, {
    'site': '辽宁师范大学研究生院',
    'label': '辽宁师范大学2026年硕士研究生一志愿考生复试成绩(学院级,含录取情况)',
    'article_url': INDEX_URL,
    'title': '辽宁师范大学2026年硕士研究生一志愿考生复试成绩公布',
    'file': '复录比管线/原始件/辽宁师范大学/',
}, MIG, scope_extra='一志愿双端单表(复试成绩+录取情况同表);复试人数剔除缺考(复试总成绩=0)行;'
                    '录取端为一志愿拟录取,不含调剂(调剂复试成绩另文公示,调剂录取不入口径分母)')

out_json(SCHOOL, {'notes': notes, 'problems': problems, 'report': report,
                  'rows': nrows, 'groups': {str(k): v for k, v in agg.items()}})
for ln in report + notes:
    print(ln)
for p in problems:
    print('PROBLEM:', p)
print('migration:', path, 'rows:', nrows)
log_source(SCHOOL, [f'[run] 0191 -> {nrows} rows', INDEX_URL])
