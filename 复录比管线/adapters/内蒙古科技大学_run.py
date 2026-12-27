#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内蒙古科技大学(10127) 2026 复录比推算 → migration 0204。
复试端: 2026一志愿复试名单.pdf（学校公示，含院系/专业/编号/学习形式）
录取端: 2026录取通知书邮寄单号.pdf（正式录取名单，编号+姓名）
配对: 编号 ∩ 复试名单 → 统考一志愿录取；邮寄名单中 编号前5位≠10127 → 调剂(剔除)；
      10127 但不在复试名单 → 推免/其他(剔除并计数)。
文字流解析（编号锚点），天然免疫跨页无表头问题。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, out_json, log_source

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG_DIR = os.path.normpath(os.path.join(BASE, '..', 'migrations'))
RAW = os.path.join(BASE, '原始件', '内蒙古科技大学')
SCHOOL, CODE = '内蒙古科技大学', '10127'
CAND = re.compile(r'^(1\d{14})$')
NUM = re.compile(r'^\d+(\.\d+)?$')

# ---- 1) 复试名单：行 = 姓名/编号/院系/专业代码/专业名称/研究方向/学习形式/4科/总分/备注? ----
lines = [ln for _, ln in pdf_text_lines(os.path.join(RAW, '2026一志愿复试名单.pdf'))]
fushi = {}   # cand -> (college, code, major, mode)
i = 0
n_skip = 0
while i < len(lines):
    ln = lines[i]
    if CAND.match(ln) and i + 5 < len(lines):
        cand = ln
        college, code, major = lines[i + 1], lines[i + 2], lines[i + 3]
        j = i + 4
        direction = lines[j]  # 研究方向
        mode = lines[j + 1]   # 学习形式
        if mode not in ('全日制', '非全日制'):
            n_skip += 1
            i += 1
            continue
        fushi[cand] = (college, code, major, mode)
        i += 2
    else:
        i += 1
print('复试名单:', len(fushi), 'skip:', n_skip)

# ---- 2) 邮寄单号名单：编号/姓名 交替 ----
lines2 = [ln for _, ln in pdf_text_lines(os.path.join(RAW, '2026录取通知书邮寄单号.pdf'))]
admit_cands = [ln for ln in lines2 if CAND.match(ln)]
admit_cands = sorted(set(admit_cands))
print('邮寄名单(正式录取):', len(admit_cands))

# ---- 3) 配对聚合 ----
from collections import defaultdict
agg = defaultdict(lambda: {'fushi': 0, 'tongkao': 0})
for c, (college, code, major, mode) in fushi.items():
    agg[(college, code, major, mode)]['fushi'] += 1
n_tiaoji = n_tuimian_unknown = 0
for c in admit_cands:
    if c[:5] != CODE:
        n_tiaoji += 1
        continue
    if c in fushi:
        college, code, major, mode = fushi[c]
        agg[(college, code, major, mode)]['tongkao'] += 1
    else:
        n_tuimian_unknown += 1
print('调剂(编号前5位非本校):', n_tiaoji, '| 10127但不在复试名单(推免/其他):', n_tuimian_unknown)

rows, problems = [], []
for (college, code, major, mode), a in sorted(agg.items()):
    if a['tongkao'] <= 0:
        problems.append(f'{college}/{major}: 复试{a["fushi"]}但正式录取配对0人')
        continue
    if a['tongkao'] > a['fushi']:
        problems.append(f'{college}/{major}: 录取{a["tongkao"]}>复试{a["fushi"]}（异常，已跳过）')
        continue
    ratio = f"{a['fushi']/a['tongkao']:.2f}"
    scope = (f'复录比=一志愿复试人数÷统考一志愿录取；'
             f'录取端=录取通知书邮寄单号名单(正式录取)与一志愿复试名单按考生编号配对；'
             f'邮寄名单中调剂生(编号前5位≠10127){n_tiaoji}人、10127但未进一志愿复试名单(推免等){n_tuimian_unknown}人未计入；'
             f'复试{a["fushi"]}/配对录取{a["tongkao"]}')
    rows.append((SCHOOL, 2026, college, code, major, mode,
                 str(a['fushi']), str(a['tongkao']), '', str(a['tongkao']), ratio,
                 'graduate.imust.edu.cn', '内蒙古科技大学2026年一志愿复试名单+录取通知书邮寄单号名单',
                 'https://graduate.imust.edu.cn/info/1132/5483.htm',
                 '内蒙古科技大学2026年硕士研究生一志愿复试名单/录取通知书邮寄单号',
                 '复录比管线/原始件/内蒙古科技大学/', scope, '官方名单推算',
                 time.strftime('%Y-%m-%d')))

print('产出组数:', len(rows))
for p in problems[:20]:
    print('PROBLEM:', p)

lines_sql = [repr(r) + ',' for r in rows]
body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0204：内蒙古科技大学 2026 复录比推算（官方名单推算）。
来源: 一志愿复试名单 https://graduate.imust.edu.cn/info/1132/5483.htm ；
      录取通知书邮寄单号 https://graduate.imust.edu.cn/info/1132/5534.htm
口径: 复录比=一志愿复试人数÷统考一志愿录取(邮寄单号名单∩复试名单,考生编号配对)；
      调剂(编号前5位≠10127,共{n_tiaoji}人)与推免等(10127但未进复试名单,共{n_tuimian_unknown}人)不计入。
      校级拟录取名单公示(2026-05-06,info/1132/5503.htm)公示期满已撤下,故用正式录取名单配对。
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [{chr(10).join(lines_sql)}]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='{SCHOOL}' AND ky_year=2026 AND data_kind='官方名单推算'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[{SCHOOL}]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='{SCHOOL}' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
'''
path = os.path.join(MIG_DIR, '0204_内蒙古科技大学2026复录比推算.py')
with open(path, 'w', encoding='utf-8', newline='\n') as f:
    f.write(body)
print('migration:', path, 'rows:', len(rows))
out_json(SCHOOL, {'fushi_total': len(fushi), 'admit_mail': len(admit_cands),
                  'tiaoji': n_tiaoji, 'tuimian_unknown': n_tuimian_unknown,
                  'groups': len(rows), 'problems': problems,
                  'detail': {str(k): v for k, v in agg.items()}}, name='聚合.json')
log_source(SCHOOL, ['[run] 复试名单(5483)+邮寄单号(5534) 配对 -> 0204, rows=%d, 复试=%d, 邮寄=%d, 调剂=%d, 推免等=%d'
                    % (len(rows), len(fushi), len(admit_cands), n_tiaoji, n_tuimian_unknown)])
