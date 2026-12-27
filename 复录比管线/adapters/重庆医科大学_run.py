#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重庆医科大学 0203：复录比推算主脚本。
复试端: 校级2026一志愿复试名单(info/1119/2809.htm,2124行,全为一志愿10631)
录取端: 校级2026全国硕士研究生统考拟录取名单(info/1119/2839.htm,不含推免/长学制,
        调剂=编号前5位≠10631,取10631为一志愿统考录取)
配对键: (专业代码,研究方向名称)；学院取拟录取端学院名称。
红线: 录取>复试的组不产出,记 problems。"""
import sys, os, re, json, html
from collections import Counter, defaultdict

BASE = '原始件/重庆医科大学'

def parse_table(path):
    h = open(path, encoding='utf-8').read()
    t = re.findall(r'<table[\s\S]*?</table>', h)[0]
    out = []
    for tr in re.findall(r'<tr[\s\S]*?</tr>', t):
        cells = [html.unescape(re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', c)))
                 for c in re.findall(r'<t[dh][\s\S]*?</t[dh]>', tr)]
        if cells:
            out.append(cells)
    return out

# 复试端
fs_rows = parse_table(f'{BASE}/2809_校级一志愿复试名单.html')
hdr = fs_rows[0]
print('复试表头:', hdr)
fushi = Counter()
zname_map = {}
for r in fs_rows[1:]:
    if len(r) < 6 or not re.match(r'^10631', r[0]):
        continue
    zcode, zname, fxm, fx = r[2], r[3], r[4], r[5]
    fushi[(zcode, fx)] += 1
    zname_map[(zcode, fx)] = zname
print('复试记录:', sum(fushi.values()), '组数:', len(fushi))

# 录取端
ad_rows = parse_table(f'{BASE}/2839_校级统考拟录取名单.html')
print('录取表头:', ad_rows[0])
admit = Counter()
cname_map = {}
tiaoji = 0
for r in ad_rows[1:]:
    if len(r) < 13 or not re.match(r'^\d{5}', r[1]):
        continue
    cid, zcode, zname, fxm, fx, cname = r[1], r[4], r[5], r[6], r[7], r[12]
    if not cid.startswith('10631'):
        tiaoji += 1
        continue
    admit[(zcode, fx)] += 1
    zname_map[(zcode, fx)] = zname
    cname_map[(zcode, fx)] = cname
print('一志愿录取:', sum(admit.values()), '调剂(未计):', tiaoji, '组数:', len(admit))

# 学院兜底(复试端有但录取端无的组→problems)
rows, problems = [], []
for k in sorted(set(fushi) | set(admit)):
    zcode, fx = k
    fs, ad = fushi.get(k, 0), admit.get(k, 0)
    zname = zname_map.get(k, '')
    cname = cname_map.get(k, '')
    if ad > fs:
        problems.append(f'{cname}|{zcode}|{zname}|{fx}: 录取{ad}>复试{fs},不产出')
        continue
    if ad == 0:
        problems.append(f'{cname or "?"}|{zcode}|{zname}|{fx}: 复试{fs}但录取0,不产出')
        continue
    ratio = round(fs / ad, 2)
    rows.append((cname, zcode, zname, fx, fs, ad, ratio))

print(f'产出 {len(rows)} 组; problems {len(problems)}')
for r in rows[:10]:
    print(' ', r)
json.dump({'rows': rows, 'problems': problems},
          open(f'{BASE}/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---------- 生成 migration 0203 ----------
FS_URL = 'https://yjszs.cqmu.edu.cn/info/1119/2809.htm'
AD_URL = 'https://yjszs.cqmu.edu.cn/info/1119/2839.htm'
SCOPE = ('复录比=一志愿复试人数÷统考一志愿录取；复试端=学校2026一志愿复试名单(2124人,均10631)；'
         '录取端=学校2026统考拟录取名单(不含推免/长学制)按编号前5位=10631过滤,调剂'
         + str(tiaoji) + '人未计入；按(专业代码,研究方向)配对；')

def q(s):
    return "'" + str(s).replace("'", "''") + "'"

lines_out = ['#!/usr/bin/env python3', '# -*- coding: utf-8 -*-',
'"""迁移 0203：重庆医科大学 2026 复录比推算（官方名单推算）。',
'来源: 一志愿复试名单 https://yjszs.cqmu.edu.cn/info/1119/2809.htm ；',
'      统考拟录取名单 https://yjszs.cqmu.edu.cn/info/1119/2839.htm (不含推免/长学制)。',
'口径: 复录比=一志愿复试人数÷统考一志愿录取(编号前5位=10631)；调剂(前5位≠10631)不计入；',
'      按(专业代码,研究方向)配对,学院取拟录取端。',
'幂等: 按 (school, ky_year, data_kind) 先删后插。"""',
'import sqlite3, os', '', 'DB = os.path.join("数据", "qing.sqlite")', '', 'ROWS = [']
for cname, zcode, zname, fx, fs, ad, ratio in rows:
    scope = SCOPE + f'复试{fs}/录取{ad}'
    zfull = zname if fx in ('不区分研究方向', '') else f'{zname}（{fx}）'
    row = ('重庆医科大学', 2026, cname, zcode, zname, fx if fx else '不区分研究方向',
           str(fs), str(ad), '', str(ad), f'{ratio:.2f}',
           'yjszs.cqmu.edu.cn', '重庆医科大学2026一志愿复试名单+统考拟录取名单', AD_URL,
           '重庆医科大学2026年全国硕士研究生统考拟录取名单公示/2026年攻读硕士学位研究生一志愿复试名单',
           '复录比管线/原始件/重庆医科大学/', scope, '官方名单推算', '2026-12-27')
    lines_out.append('(' + ', '.join(q(x) if not isinstance(x, int) else str(x) for x in row) + '),')
lines_out += [']', '', 'def main():', '    con = sqlite3.connect(DB)', '    cur = con.cursor()',
"    cur.execute(\"DELETE FROM baolu_ratio WHERE school='重庆医科大学' AND ky_year=2026 AND data_kind='官方名单推算'\")",
'    cur.executemany(',
'        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",',
'        ROWS)', '    con.commit()',
"    print('[重庆医科大学]', cur.execute(\"SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='重庆医科大学' GROUP BY ky_year, data_kind ORDER BY ky_year\").fetchall())",
'    con.close()', '', "if __name__ == '__main__':", '    main()', '']
out = '../migrations/0203_重庆医科大学2026复录比推算.py'
open(out, 'w', encoding='utf-8').write('\n'.join(lines_out))
import ast
ast.parse(open(out, encoding='utf-8').read())
print('migration written:', out, len(rows), 'rows, syntax OK')
print('\n=== problems ===')
for p in problems:
    print(' ', p)
