#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""川北医学院(10634) 2026 复录比推算适配器。

数据源:
  A. 复试端: 各院系《2026年硕士研究生招生第一批次(第一志愿)复试成绩公示》(2026-03-28~31),
     三种载体:
       1) 文本PDF: 临床部分学科(29166附件)/医学影像/精神卫生/护理/运康/药学院/图书情报
       2) xlsx: 社会工作(管理学院)
       3) 图片/截屏(人工读数, 见 原始件/川北医学院/_复试图片读数.json):
          临床其余学科(29176内嵌14页JPG)/眼视光/检验/公卫/公共管理/口腔(kdocs)/中西医/基础医学
     口径: 缺考/放弃不计复试; 复试不合格计入复试不录取。
  B. 录取端: 研究生工作部《2026级拟录取名单(更新版)》(910人=一志愿642+外校调剂268),
     学号/院系/学位类型/考生编号/录取专业代码/录取专业名称; 推免另榜不含。
两端院系粒度一致(录取端'中西医结合临床医学院'对应公示'中西医结合临床学院')。
调剂识别: 考生编号前5位 != 10634。名单均未区分学习方式, 按全日制处理;
  公共管理125200复试含非全日制28人(录取端无法区分, 混合计算)。
"""
import os, sys, json, re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import (parse_pdf_tables, parse_xlsx_rows, aggregate, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '川北医学院'
SCODE = '10634'
MIG_NO = 342
RAW = os.path.join(BASE, '原始件', SCHOOL)
problems = []
rows = []

DIR = '全日制'

def flag_of(r):
    txt = ''.join(str(c) for c in r)
    if '缺考' in txt or '放弃' in txt:
        return '缺考'
    return ''

def add_pdf(fname, college, code_fix=None):
    """解析文本PDF成绩表 → 复试行。返回 (列出, 缺考)。"""
    tabs = parse_pdf_tables(os.path.join(RAW, fname))
    n_listed = n_abs = 0
    for _, t in tabs:
        for r in t:
            if not r or not str(r[0]).strip().isdigit():
                continue
            cells = [str(c).replace('\n', '').strip() for c in r]
            cand, name, code, major = cells[1], cells[2], cells[3], cells[4]
            if code_fix:
                code = code_fix
            n_listed += 1
            if flag_of(cells):
                n_abs += 1
                continue
            rows.append({'college': college, 'code': code, 'major': major, 'direction': DIR,
                         'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
    return n_listed, n_abs

# ---------- A1. 文本PDF ----------
for fname, college in [
    ('临床医学院_部分学科_一志愿复试成绩.pdf', '临床医学院'),
    ('医学影像学院_一志愿复试成绩.pdf', '医学影像学院'),
    ('精神卫生学院_一志愿复试成绩.pdf', '精神卫生学院'),
    ('护理学院_一志愿复试成绩.pdf', '护理学院'),
    ('运动医学与康复学院_一志愿复试成绩.pdf', '运动医学与康复学院'),
    ('药学院_一志愿复试成绩.pdf', '药学院'),
    ('管理学院_图书情报_一志愿复试成绩.pdf', '管理学院'),
]:
    nl, na = add_pdf(fname, college)
    print(f'{college}({fname}): 列出{nl} 缺考{na} → 复试{nl-na}')

# ---------- A2. 社会工作 xlsx ----------
sw = parse_xlsx_rows(os.path.join(RAW, '管理学院_社会工作_一志愿复试成绩.xlsx'))
n_sw = 0
for r in sw:
    if not r or not str(r[0]).strip().isdigit():
        continue
    cells = [str(c).strip() for c in r]
    if flag_of(cells):
        continue
    rows.append({'college': '管理学院', 'code': cells[3], 'major': cells[4], 'direction': DIR,
                 'cand': cells[1], 'name': cells[2], 'kind': '复试', 'note': ''})
    n_sw += 1
print('管理学院(社会工作xlsx): 复试', n_sw)

# ---------- A3. 图片/截屏人工读数 ----------
img = json.load(open(os.path.join(RAW, '_复试图片读数.json'), encoding='utf-8'))
college_map = {
    '临床医学院_其余学科': '临床医学院', '眼视光医学院': '眼视光医学院',
    '检验医学院': '检验医学院', '公共卫生学院': '公共卫生学院',
    '管理学院_公共管理': '管理学院', '口腔医学院': '口腔医学院',
    '中西医结合临床医学院': '中西医结合临床医学院',
    '基础医学与法医学院': '基础医学与法医学院',
}
n_img = 0
for sec, college in college_map.items():
    for k, v in img[sec]['读数'].items():
        code, major = k.split('_', 1)
        cnt = v['列出'] - v['缺考']
        for i in range(cnt):
            rows.append({'college': college, 'code': code, 'major': major, 'direction': DIR,
                         'cand': f'IMG_{sec}_{code}_{i:03d}', 'name': '', 'kind': '复试',
                         'note': '图片公示人工计数'})
        n_img += cnt
        print(f'{college} {code} {major}: 图片读数 复试{cnt}(列出{v["列出"]}缺考{v["缺考"]})')
print('图片读数复试合计:', n_img)

# ---------- B. 录取端(更新版910人) ----------
tabs = parse_pdf_tables(os.path.join(RAW, '2026级拟录取名单更新版.pdf'))
n_lq = n_bad = 0
for _, t in tabs:
    for r in t:
        if not r or not str(r[0]).strip().isdigit() or len(str(r[0]).strip()) != 8:
            continue
        cells = [str(c).replace('\n', '').strip() for c in r]
        college, cand, name, code, major = cells[1], cells[3], cells[4], cells[5], cells[6]
        if len(cand) != 15 or not cand.isdigit():
            problems.append(f'拟录取行编号异常: {name} {college} {major} {cand}')
            n_bad += 1
            continue
        if cand[5] != '6':
            problems.append(f'年份码异常: {cand} {name}')
        rows.append({'college': college, 'code': code, 'major': major, 'direction': DIR,
                     'cand': cand, 'name': name, 'kind': '拟录取', 'note': ''})
        n_lq += 1
print('拟录取:', n_lq, '编号异常:', n_bad)

# ---------- 聚合 ----------
agg = aggregate(rows, SCODE)

# 红线: ratio < 1.0 剔除(校内调剂导致录取端>复试端)
dropped = []
for key in list(agg.keys()):
    a = agg[key]
    tk = a['luqu'] - a['luqu_tiaoji']
    if a['fushi'] > 0 and tk > 0 and a['fushi'] < tk:
        dropped.append((key, a['fushi'], a['luqu'], tk))
        del agg[key]
for key, fs_, lq_, tk in dropped:
    problems.append(f'红线剔除 {key}: 复试{fs_}<统考录取{tk}(拟录取{lq_})')

only_lq = [k for k, a in agg.items() if a['fushi'] == 0]
for k in only_lq:
    a = agg[k]
    if a['luqu'] - a['luqu_tiaoji'] > 0:
        problems.append(f'{k}: 拟录取{a["luqu"]}(含调剂{a["luqu_tiaoji"]})但一志愿复试0人, 该组不产出')

probs2, rep = verify(agg, SCHOOL)
problems.extend(probs2)
for ln in rep:
    print(ln)

source_meta = {
    'site': 'www.nsmc.edu.cn',
    'label': '川北医学院各院系2026年硕士第一批次(第一志愿)复试成绩公示+2026级拟录取名单(更新版)',
    'article_url': 'https://www.nsmc.edu.cn/dwyjsgzb/info/1322/70378.htm',
    'title': '川北医学院2026级硕士研究生拟录取名单公示(更新版)',
    'file': '原始件/川北医学院/2026级拟录取名单更新版.pdf 等',
}
path, nrows = emit_migration(SCHOOL, SCODE, agg, source_meta, MIG_NO,
    scope_extra='复试端=各院系第一批次(第一志愿)复试成绩公示(缺考不计,不合格计入;'
                '部分院系为图片公示人工计数);录取端=2026级拟录取名单更新版910人(调剂按编号前5位剔除);'
                '名单未区分学习方式按全日制计,公共管理125200复试含非全日制28人;推免另榜不含')
print('migration:', path, nrows, 'rows')

out_json(SCHOOL, {
    'groups': {f'{k[0]}|{k[1]}|{k[2]}|{k[3]}': {'fushi': v['fushi'], 'luqu': v['luqu'],
               'luqu_tiaoji': v['luqu_tiaoji']} for k, v in sorted(agg.items())},
    'fushi_total': sum(v['fushi'] for v in agg.values()),
    'luqu_total': sum(v['luqu'] for v in agg.values()),
    'problems': problems,
})
log_source(SCHOOL, [
    'https://www.nsmc.edu.cn/dwyjsgzb/info/1322/70378.htm | 2026-04 | 2026级拟录取名单(更新版)PDF 910人(一志愿642+外校调剂268)',
    'https://www.nsmc.edu.cn/lcyxy/info/1183/29166.htm | 2026-03-30 | 临床一志愿复试成绩(部分学科)附件PDF 122行',
    'https://www.nsmc.edu.cn/lcyxy/info/1183/29176.htm | 2026-03-30 | 临床一志愿复试成绩(其余学科)内嵌14页JPG 289行',
    'https://www.nsmc.edu.cn/yxyxxy/info/1672/51463.htm | 2026-03 | 医学影像一志愿复试成绩附件PDF 86行',
    'https://www.nsmc.edu.cn/jyyxy/info/1004/21602.htm | 2026-03 | 检验第一批复试成绩 页面图片37行',
    'https://www.nsmc.edu.cn/ysgyxy/info/1006/24322.htm | 2026-03 | 眼视光一志愿复试成绩 页面图片23行',
    'https://www.nsmc.edu.cn/kqyxy/info/1392/24792.htm | 2026-03-31 | 口腔一志愿复试成绩 kdocs链接截屏42行',
    'https://www.nsmc.edu.cn/jswsxy/info/1643/21483.htm | 2026-03 | 精神卫生一志愿复试成绩附件PDF 14行',
    'https://www.nsmc.edu.cn/ggwsxy/info/1382/24862.htm | 2026-03 | 公卫一志愿复试成绩 页面图片19行',
    'https://www.nsmc.edu.cn/hlxy/info/2162/45082.htm | 2026-03 | 护理一志愿复试成绩附件PDF 58行',
    'https://www.nsmc.edu.cn/tyb/info/1422/28832.htm | 2026-03 | 运康一志愿复试成绩附件PDF 7行',
    'https://www.nsmc.edu.cn/zxyjh/info/1432/35972.htm | 2026-03 | 中西医一志愿复试成绩 内嵌2页JPG 33行',
    'https://www.nsmc.edu.cn/yxy/info/1442/33012.htm | 2026-03 | 药学院一志愿复试成绩附件PDF 9行',
    '管理学院mswzx/mpa/图书情报频道 | 2026-03 | 社会工作xlsx 2行/公共管理内嵌3页JPG 45行/图书情报PDF 9行',
    '基础医学与法医学院 | 2026-03 | 图片公示人工读数 8行',
    '届次核对: 录取端考生编号第6位全为6(2026届); 复试端编号10634开头',
])
print('problems:', len(problems))
for p in problems:
    print(' -', p)
