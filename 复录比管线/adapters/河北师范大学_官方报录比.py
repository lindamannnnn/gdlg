#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""河北师范大学 2026 官方报名录取情况查询(yjss.hebtu.edu.cn/Reporting) → migration 0194。
data_kind='官方'。apply_cnt=一志愿报名(+士兵计划报名), admit_total=录取总数,
admit_tuimian=推免录取, admit_tongkao=录取总数-推免录取(含一志愿+调剂+士兵)。
"""
import sys, os, re, json, time, ssl, urllib.request, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import save_raw, log_source, out_json

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MIG_DIR = os.path.normpath(os.path.join(BASE, '..', 'migrations'))
SCHOOL, CODE = '河北师范大学', '10094'
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
HDR = {'User-Agent': 'Mozilla/5.0', 'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8',
       'X-Requested-With': 'XMLHttpRequest', 'Referer': 'https://yjss.hebtu.edu.cn/reporting/Rates/2026'}

def post(path, data):
    body = urllib.parse.urlencode(data).encode()
    req = urllib.request.Request('https://yjss.hebtu.edu.cn' + path, data=body, headers=HDR)
    with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
        return json.loads(r.read().decode('utf-8', 'ignore'))

# 学院代码表（来自查询页 option）
page = open(os.path.join(BASE, '原始件', SCHOOL, '报名录取情况_Rates2026.html'), encoding='utf-8').read()
YXS = re.findall(r'<option value="(\d{3})">([^<]+)</option>', page)
YXS = [(c, n.encode().decode('unicode_escape') if '&#x' in n else n) for c, n in YXS]
# html entity hex 解码
import html as _html
YXS = [(c, _html.unescape(n)) for c, n in re.findall(r'<option value="(\d{3})">(.*?)</option>', page)]
print('学院数:', len(YXS))

rows = []
raw_all = []
for ydm, ymc in YXS:
    try:
        zys = post('/Reporting/JsonYxsSelect', {'Year': '2026', 'yxsdm': ydm})
    except Exception as e:
        print('ZySelect ERR', ydm, e); continue
    for z in zys or []:
        try:
            r = post('/Reporting/JsonZySelect', {'pageSize': 100, 'pageNumber': 1, 'sortName': 'Id',
                                                 'sortOrder': 'asc', 'Yxsdm': ydm, 'Zydm': z['zydm'],
                                                 'Year': '2026', 'searchText': ''})
        except Exception as e:
            print('JsonZy ERR', ydm, z['zydm'], e); continue
        for it in r.get('rows', []):
            raw_all.append(it)
        time.sleep(0.1)
    print(ydm, ymc, 'majors:', len(zys or []), 'rows so far:', len(raw_all))
    time.sleep(0.1)

save_raw(SCHOOL, '报录比_API全量.json', json.dumps(raw_all, ensure_ascii=False, indent=1))
out_json(SCHOOL, {'api_rows': len(raw_all)}, name='报录比抓取统计.json')

def num(v):
    try:
        return int(str(v).strip())
    except Exception:
        return 0

mig_rows = []
for it in raw_all:
    yzy = num(it.get('yzybk')); sb = num(it.get('sbjhbm'))
    apply = yzy + sb
    lq = num(it.get('lqgm')); tm = num(it.get('tmlq'))
    tk = lq - tm
    xxfs = (it.get('xxfs') or '').strip()
    ratio = f'{apply/tk:.2f}' if tk > 0 else ''
    scope = ('报录比=统考报名÷统考录取；官方报名录取情况查询系统(yjss.hebtu.edu.cn/Reporting/Rates/2026)，'
             'apply_cnt=一志愿报名+士兵计划报名，admit_total=录取总数，admit_tuimian=推免录取，'
             f'admit_tongkao=录取总数-推免录取(一志愿录取{it.get("yzylq")}+调剂录取{it.get("tjlq") or 0}'
             f'{("+士兵录取"+str(it.get("sbjhlq"))) if it.get("sbjhlq") else ""})')
    mig_rows.append((SCHOOL, 2026, it.get('yxsmc', ''), it.get('zydm', ''), it.get('zymc', ''), xxfs,
                     str(apply), str(lq), str(tm), str(tk), ratio,
                     'yjss.hebtu.edu.cn', '河北师范大学2026年硕士研究生报名录取情况查询',
                     'https://yjss.hebtu.edu.cn/reporting/Rates/2026',
                     '河北师范大学2026年硕士研究生报名录取情况查询',
                     '复录比管线/原始件/河北师范大学/报录比_API全量.json', scope, '官方',
                     time.strftime('%Y-%m-%d')))

lines = [repr(r) + ',' for r in mig_rows]
body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0194：河北师范大学 2026 官方报名录取情况查询入库。
来源: 河北师范大学2026年硕士研究生报名录取情况查询 — https://yjss.hebtu.edu.cn/reporting/Rates/2026
口径: 报录比=统考报名(一志愿报名+士兵计划报名)÷统考录取(录取总数-推免录取)；
      apply_cnt=统考报名, admit_total=录取总数, admit_tuimian=推免录取, admit_tongkao=统考录取。
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [{chr(10).join(lines)}]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='{SCHOOL}' AND ky_year=2026 AND data_kind='官方'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[{SCHOOL}]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='{SCHOOL}' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
'''
path = os.path.join(MIG_DIR, '0194_河北师范大学2026官方报录比.py')
with open(path, 'w', encoding='utf-8', newline='\n') as f:
    f.write(body)
print('migration:', path, 'rows:', len(mig_rows))
log_source(SCHOOL, ['[官方报录比] https://yjss.hebtu.edu.cn/reporting/Rates/2026 -> 0194, rows=%d' % len(mig_rows)])
