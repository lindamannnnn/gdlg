#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安徽医科大学(10366) 2026 复录比推算：按培养单位双端拼接。
双端齐全单位：
  005卫生管理学院(xls双端) / 010精神卫生与心理科学学院(xls+pdf) / 012第一临床医学院(pdf双端)
  016省立临床学院(官网图片名单,人工核读) / 064第五附属医院(官网图片名单,人工核读) / 067附属亳州医院(xls双端)
缺端/不可得(记问题)：013第二临床(仅复试,拟录取附件未挂链)、015巢湖(附件404)、017/018(名单为图片且只有拟录取)、
  022妇幼(仅拟录取)、065生医工(仅复试)、001/002基础医学院(拟录取附件被撤)、003/004/006/008/009/011/020/023/024/025/026/028/066/069(名单未发布或已撤)。
注意：各单位考生编号普遍截断为12位(去重以 编号+姓名+分数 复合键,避免同人不同行误并)。
"""
import os, re, sys, glob, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import aggregate, verify, emit_migration, out_json, parse_pdf_tables

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '安徽医科大学')
SCHOOL = '安徽医科大学'
CODE = '10366'
MIG_NO = 271

rows = []
problems = []


def add(kind, cand, name, college, code, major, direction='全日制', extra=''):
    rows.append({'kind': kind, 'cand': (cand or '').strip(), 'name': f'{name}|{extra}' if extra else (name or '').strip(),
                 'college': college, 'code': (code or '').strip(), 'major': (major or '').strip(),
                 'direction': direction})


# ---------- 005 卫生管理学院（xls 双端） ----------
import xlrd
U = '005卫生管理学院'
f = glob.glob(os.path.join(RAW, U, '复试_*.xls'))[0]
sh = xlrd.open_workbook(f).sheet_by_index(0)
n = 0
for i in range(2, sh.nrows):
    v = sh.row_values(i)
    if not re.match(r'\d{10,}', str(v[0])):
        continue
    add('复试', str(v[0]), str(v[1]), '卫生管理学院', str(v[2]).replace('.0', ''), str(v[3]), extra=str(v[-3]) if len(v) > 2 else '')
    n += 1
print('005 复试', n)
f = glob.glob(os.path.join(RAW, U, '拟录取_*.xls'))[0]
sh = xlrd.open_workbook(f).sheet_by_index(0)
n = 0
for i in range(2, sh.nrows):
    v = sh.row_values(i)
    if not re.match(r'\d{10,}', str(v[0])):
        continue
    add('拟录取', str(v[0]), str(v[1]), '卫生管理学院', str(v[2]).replace('.0', ''), str(v[3]), extra=str(v[7]))
    n += 1
print('005 拟录取', n)

# ---------- 010 精神卫生与心理科学学院（xls+pdf） ----------
U = '010精神卫生与心理科学学院'
sh = xlrd.open_workbook(os.path.join(RAW, U, '复试_一志愿名单.xls')).sheet_by_index(0)
n = 0
for i in range(2, sh.nrows):
    v = sh.row_values(i)
    if not re.match(r'\d{10,}', str(v[0])):
        continue
    add('复试', str(v[0]), str(v[1]), '精神卫生与心理科学学院', str(v[2]).replace('.0', ''), str(v[3]), extra=str(v[7]))
    n += 1
print('010 复试', n)
tabs = parse_pdf_tables(os.path.join(RAW, U, '拟录取_一志愿名单.pdf'))
n = 0
for pno, t in tabs:
    for r in t:
        if len(r) < 5 or not re.match(r'\d{10,}', (r[0] or '')):
            continue
        add('拟录取', r[0], r[1], '精神卫生与心理科学学院', (r[2] or '').strip(), (r[3] or '').strip(), extra=(r[5] or ''))
        n += 1
print('010 拟录取', n)

# ---------- 012 第一临床医学院（pdf 双端；续页无表头；编号截断→复合键） ----------
U = '012第一临床医学院（第一附属医院）'
tabs = parse_pdf_tables(glob.glob(os.path.join(RAW, U, '复试_*.pdf'))[0])
n = 0
for pno, t in tabs:
    for r in t:
        if len(r) < 11 or not re.match(r'\d{10,}', (r[0] or '')):
            continue
        add('复试', r[0], r[1], '第一临床医学院（第一附属医院）', (r[2] or '').strip(), (r[3] or '').strip(),
            direction=(r[12] or '全日制').strip(), extra=f'{r[10]}|{n}')
        n += 1
print('012 复试', n)
tabs = parse_pdf_tables(glob.glob(os.path.join(RAW, U, '拟录取_*.pdf'))[0])
n2 = 0
for pno, t in tabs:
    for r in t:
        if len(r) < 10 or not re.match(r'\d{10,}', (r[1] or '')):
            continue
        add('拟录取', r[1], r[2], '第一临床医学院（第一附属医院）', (r[3] or '').strip(), (r[4] or '').strip(),
            direction=(r[12] or '全日制').strip() if len(r) > 12 else '全日制', extra=f'{r[7]}|{r[0]}')
        n2 += 1
print('012 拟录取', n2)

# ---------- 016 省立临床学院（官网图片名单，人工核读 2026-12-27） ----------
SL = {'105101': ('内科学', 5, 5), '105102': ('儿科学', 1, 1), '105104': ('神经病学', 1, 1),
      '105111': ('外科学', 10, 7), '105113': ('骨科学', 3, 3), '105115': ('妇产科学', 2, 2),
      '105121': ('肿瘤学', 9, 9)}
for code, (major, fs, lq) in SL.items():
    for i in range(fs):
        add('复试', f'10366img016fs{code}{i:02d}', f'img{code}{i}', '省立临床学院（附属省立医院）', code, major)
    for i in range(lq):
        add('拟录取', f'10366img016lq{code}{i:02d}', f'img{code}{i}', '省立临床学院（附属省立医院）', code, major)
print('016 复试', sum(v[1] for v in SL.values()), '拟录取', sum(v[2] for v in SL.values()))
problems.append('016省立临床学院：名单为官网图片(ahslyy.com.cn/col289/890770,890848)，人工核读计数31/28')

# ---------- 064 第五附属医院（官网图片名单，人工核读） ----------
add('复试', '103666210001942', '王子健', '第五附属医院（附属阜阳医院）', '105111', '外科学')
add('拟录取', '103666210001942', '王子健', '第五附属医院（附属阜阳医院）', '105111', '外科学')
problems.append('064第五附属医院：名单为官网图片，人工核读1/1')

# ---------- 067 附属亳州医院（xls 双端，bin 实为官 ole xls） ----------
U = '067附属亳州医院（亳州市人民医院）'
fs_bin = [x for x in glob.glob(os.path.join(RAW, U, '复试_*.bin')) if x.endswith('1863.bin')][0]
sh = xlrd.open_workbook(fs_bin).sheet_by_index(0)
n = 0
for i in range(2, sh.nrows):
    v = sh.row_values(i)
    if not re.match(r'\d{10,}', str(v[0])):
        continue
    if '调剂' in str(v[2]):
        continue
    add('复试', str(v[0]), str(v[1]), '附属亳州医院（亳州市人民医院）', str(v[4]).replace('.0', ''), str(v[5]), extra=str(v[7]))
    n += 1
print('067 复试', n)
lq_bin = glob.glob(os.path.join(RAW, U, '拟录取_*.bin'))[0]
sh = xlrd.open_workbook(lq_bin).sheet_by_index(0)
n = 0
for i in range(2, sh.nrows):
    v = sh.row_values(i)
    if not re.match(r'\d{10,}', str(v[0])):
        continue
    add('拟录取', str(v[0]), str(v[1]), '附属亳州医院（亳州市人民医院）', str(v[2]).replace('.0', ''), str(v[3]), extra=str(v[7]))
    n += 1
print('067 拟录取', n)

# ---------- 聚合 ----------
agg = aggregate(rows, CODE)
drop = []
for k, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        drop.append(k)
        problems.append(f'{k}: 复试{a["fushi"]} < 统考录取{tongkao}，剔除')
for k in drop:
    del agg[k]

probs, rep = verify(agg, SCHOOL)
problems += probs
print(rep)
problems += [
    '013第二临床医学院：仅复试名单PDF(20955)，拟录取公示页(21047)附件未挂链不可得',
    '015第四临床医学院(巢湖)：双端PDF均404(公示期后撤件)',
    '017第三附属/018附属合肥：拟录取名单为图片且复试名单未见',
    '022妇幼医学中心：仅拟录取xls；065生物医学工程学院：仅复试PDF；001/002基础医学院：拟录取附件已撤',
    '003/004/006/008/009/011/020/023/024/025/026/028/066/069：一志愿名单未发布或已撤(校级汇总页仍在yjsxy.ahmu.edu.cn/2026/0329/c7773a197877)',
]
source_meta = {'site': 'ahmu.edu.cn及附属医院站点', 'label': '各培养单位一志愿复试名单+一志愿拟录取名单',
               'article_url': 'https://yjsxy.ahmu.edu.cn/2026/0329/c7773a197877/page.htm',
               'title': '安徽医科大学2026年硕士研究生招生复试录取公开公示信息(分单位名单)',
               'file': '005xls双端;010xls+pdf;012pdf双端;016/064图片人工核读;067xls双端'}
path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO,
                         scope_extra='按培养单位拼接;仅6单位双端齐全;编号截断12位以复合键去重;调剂批未计')
print('migration:', path, n, 'rows')
out_json(SCHOOL, {'rows': rows, 'problems': problems,
                  'agg': {str(k): {kk: (list(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()} for k, v in agg.items()}},
         name='聚合_安徽医科大学.json')
for p in problems:
    print(' !', p)
