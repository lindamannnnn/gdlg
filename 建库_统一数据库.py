# -*- coding: utf-8 -*-
"""建库: 考研统一数据库 数据/kaoyan.db
把现有全部数据资产合入一个 sqlite 文件, 幂等可重跑(采集完后重跑即可刷新):
  来源 fenshu.sqlite → lines(校线 23.5万) / seats(2025招生计划)
  来源 qing.sqlite   → qing_schools / qing_school_detail / qing_majors / qing_plans /
                       qing_scores / qing_zihua_scores / qing_baolu_ratio / moe_schools
  来源 yzw.sqlite    → yzw_majors / yzw_yjxk / yzw_ml / yzw_plans / yzw_schools
  来源 国家线.json   → national_lines (year, xs_zs, category, ab, total, sub100, sub150)
排除: d_*_作废 三张(张冠李戴废数据) / national(4行退化表) / progress(采集断点)
"""
import json, os, sqlite3, sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, '数据')
OUT = os.path.join(DATA, 'kaoyan.db')

# (目标表, 来源db, 来源表)
COPIES = [
    ('lines',             'fenshu', 'lines'),
    ('seats',             'fenshu', 'seats'),
    ('qing_schools',      'qing',   'schools'),
    ('qing_school_detail','qing',   'school_detail'),
    ('school_info',       'qing',   'school_info'),
    ('qing_majors',       'qing',   'majors'),
    ('qing_plans',        'qing',   'plans'),
    ('qing_scores',       'qing',   'scores'),
    ('qing_zihua_scores', 'qing',   'zihua_scores'),
    ('qing_baolu_ratio',  'qing',   'baolu_ratio'),
    ('moe_schools',       'qing',   'moe_schools'),
    ('yzw_majors',        'yzw',    'majors'),
    ('yzw_yjxk',          'yzw',    'yjxk'),
    ('yzw_ml',            'yzw',    'ml'),
    ('yzw_plans',         'yzw',    'plans'),
    ('yzw_schools',       'yzw',    'schools'),
    ('school_fees',       'yzw',    'school_fees'),
    ('ky_scores_2026',    'ky2026', 'ky_scores_2026'),
    ('ky_plans',          'ky2026', 'ky_plans'),
    ('ky_plan_detail',    'ky2026', 'ky_plan_detail'),
    ('school_eval',       'qing',   'school_eval'),
    ('line_fix',          'linefix', 'line_fix'),
    ('plans_history',     'localxlsx', 'plans_history'),
    ('school_logos',      'logo',   'school_logos'),
]

if os.path.exists(OUT):
    os.remove(OUT)
con = sqlite3.connect(OUT)
con.execute('PRAGMA journal_mode=WAL')

for alias, fn in (('fenshu', 'fenshu.sqlite'), ('qing', 'qing.sqlite'), ('yzw', 'yzw.sqlite'), ('ky2026', 'ky2026.sqlite'), ('localxlsx', '本地xlsx.sqlite'), ('logo', 'logo.sqlite'), ('linefix', 'linefix.sqlite')):
    con.execute(f"ATTACH DATABASE '{os.path.join(DATA, fn)}' AS {alias}")

for tgt, src, stbl in COPIES:
    con.execute(f'CREATE TABLE {tgt} AS SELECT * FROM {src}.{stbl}')
    n = con.execute(f'SELECT COUNT(*) FROM {tgt}').fetchone()[0]
    print(f'  {tgt:22s} ← {src}.{stbl:15s} {n} 行')

# 国家线.json → national_lines
j = json.load(open(os.path.join(DATA, '国家线.json'), encoding='utf-8'))
con.execute('''CREATE TABLE national_lines(
    year INT, xs_zs TEXT, category TEXT, ab TEXT,
    total INT, sub100 INT, sub150 INT,
    PRIMARY KEY(year, xs_zs, category, ab))''')
batch = []
for xs_zs, tab in (('学硕', j['xs']), ('专硕', j['zs'])):
    for cat, years in tab.items():
        for y, v in years.items():
            batch.append((int(y), xs_zs, cat, 'A区', v[0], v[1], v[2]))
            batch.append((int(y), xs_zs, cat, 'B区', v[3], v[4], v[5]))
con.executemany('INSERT INTO national_lines VALUES(?,?,?,?,?,?,?)', batch)
print(f'  national_lines        ← 国家线.json     {len(batch)} 行 (2021-2026)')

# 常用索引
for sql in (
    'CREATE INDEX idx_lines_school ON lines(school, year)',
    'CREATE INDEX idx_lines_code ON lines(code)',
    'CREATE INDEX idx_lines_major ON lines(major)',
    'CREATE INDEX idx_qp_school ON qing_plans(school_name)',
    'CREATE INDEX idx_qp_code ON qing_plans(major_code)',
    'CREATE INDEX idx_qs_school ON qing_scores(school_name)',
    'CREATE INDEX idx_nat_cat ON national_lines(category, year)',
    'CREATE INDEX idx_kys_sid ON ky_scores_2026(school_id)',
    'CREATE INDEX idx_kys_code ON ky_scores_2026(code)',
    'CREATE INDEX idx_eval_sid ON school_eval(school_id, code)',
    'CREATE INDEX idx_lf_school ON line_fix(school, year)',
):
    con.execute(sql)
con.commit()

print()
print('== kaoyan.db 建库完成 ==')
for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name"):
    n = con.execute(f'SELECT COUNT(*) FROM "{r[0]}"').fetchone()[0]
    print(f'  {r[0]:22s} {n:>8} 行')
con.close()
sz = os.path.getsize(OUT) / 1024 / 1024
print(f'文件: {OUT} ({sz:.1f} MB)')
