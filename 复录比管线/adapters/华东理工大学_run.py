#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""华东理工大学(10251) 2026 复录比推算 —— 双端单表路线 + MPAcc 手工组。

数据来源:
  A. 学院双端(综合成绩/拟录取含是否拟录取列):
     - 资源与环境工程学院《2026年硕士研究生统考拟录取名单公示》PDF (含研究方向分节)
       https://zhxy.ecust.edu.cn/2026/0402/c6481a189144/page.htm (+增补录取PDF 0407)
     - 数学学院《2026年硕士研究生统考拟录取名单》PDF
       https://math.ecust.edu.cn/2026/0330/c13395a188963/page.htm (+补录PDF 0407)
     - 法学院《2026年统考硕士研究生综合成绩与排名》PDF
       https://fxy.ecust.edu.cn/2026/0328/c5872a188933/page.htm
     - 物理学院《2026年统考硕士研究生综合成绩公示》HTML
       https://physics.ecust.edu.cn/2026/0327/c13357a188923/page.htm
  B. 商学院 MPAcc(125300 会计 全日制):
     - 复试端: 商学院官网《2026年会计硕士(MPAcc)全日制研究生招生考试复试名单》JPG 5页
       https://mpacc.ecust.edu.cn/cms/mpacc/zsxx/zsdt/477513841180676.html 共128人(含少干5)
     - 录取端: 校研究生院《2026年硕士研究生拟录取名单公示(不含推免)》JPG 74页
       https://gschool.ecust.edu.cn/2026/0506/c12750a190107/page.htm
       其中 125300会计全日制 103人(98非定向+5少干定向, 编号1859-1961, 全部10251前缀)

  撤页/缺源(记入 problems): 机动学院、体育学院公示内容已撤; 化工/化学分子/生工/材料/药学/
  信息/社管(学硕)/艺术/马克思/商学院(学硕/MBA/MEM/MF/图情)/卓越工程师学院 仅有无专业列的
  复试名单(死胡同), 无双端公示可考; 125300会计非全 复试端未公示。
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, parse_both_ends_table, html_tables,
                      aggregate, verify, emit_migration, out_json, log_source)

MIG_NO = 314
SCHOOL = '华东理工大学'
CODE = '10251'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', '华东理工大学')

rows = []
problems = []
stats = {}

# ---------- 1. 资环学院: 分节(研究方向)双端 PDF ----------
def parse_zhxy():
    out = []
    tables = [t for _, t in parse_pdf_tables(os.path.join(RAW, '资环_统考拟录取.pdf'))]
    cur_dir = ''
    n = 0
    SEC_RE = re.compile(r'^(\d{4}[A-Z]\d|\d{5}[0-9A-Z]\d?|\d{6})\s+(\S+?)\s*(0\d.*)?$')
    for t in tables:
        for r in t:
            r = [(c or '').strip() for c in r]
            if not any(r):
                continue
            joined = ''.join(r)
            if '编号' in joined and '是否拟录取' in joined:
                continue  # 表头
            cand_m = re.search(r'(?<!\d)(10251\d{10})(?!\d)', joined)
            if cand_m is None:
                # 分节标题行: 首格为 "代码 专业名 [方向]"
                m = SEC_RE.match(r[0])
                if m and len(r[0]) > 8:
                    d = (m.group(3) or '').strip()
                    d = re.sub(r'[（(].*$', '', d).strip()
                    cur_dir = d
                continue
            # 数据行: [编号, 学习方式, 报考专业, 准考证号, 姓名, 初试, 复试, 综合, 排名, 是否拟录取, 备注]
            if len(r) < 10:
                continue
            mode = r[1] if '全' in r[1] else ''
            mj = r[2]
            cm = re.match(r'^(\d{4}[A-Z]\d|\d{5}[0-9A-Z]\d?|\d{6})\s*(.*)$', mj)
            if not cm:
                continue
            code, major = cm.group(1), cm.group(2).strip()
            direction = '非全日制' if '非全' in mode else (cur_dir if cur_dir else '全日制')
            cand = cand_m.group(1)
            admit = r[9]
            out.append({'college': '资源与环境工程学院', 'code': code, 'major': major,
                        'direction': direction, 'cand': cand, 'kind': '复试', 'note': ''})
            n += 1
            if '拟录取' in admit:
                out.append({'college': '资源与环境工程学院', 'code': code, 'major': major,
                            'direction': direction, 'cand': cand, 'kind': '拟录取', 'note': ''})
    stats['资环复试行'] = n
    return out

rows += parse_zhxy()

# 资环增补: 安黔峰(083000-01方向) 否→拟录取
zb_cands = []
for _, t in parse_pdf_tables(os.path.join(RAW, '资环_增补.pdf')):
    for r in t:
        m = re.search(r'(?<!\d)(10251\d{10})(?!\d)', ''.join(r))
        if m:
            zb_cands.append(m.group(1))
key_of = {}
for r in rows:
    if r['kind'] == '复试':
        key_of[r['cand']] = (r['college'], r['code'], r['major'], r['direction'])
for c in zb_cands:
    if c in key_of:
        col, cd, mj, dr = key_of[c]
        rows.append({'college': col, 'code': cd, 'major': mj, 'direction': dr,
                     'cand': c, 'kind': '拟录取', 'note': '增补录取'})
    else:
        problems.append(f'资环增补考生{c}在主表无复试行,未计入')
stats['资环增补'] = len(zb_cands)

# ---------- 2. 数学学院 ----------
inh = None
n0 = len(rows)
for _, t in parse_pdf_tables(os.path.join(RAW, '数学_统考拟录取.pdf')):
    rr, st = parse_both_ends_table(t, college='数学学院', inherited_cols=inh)
    if st.get('_cols'):
        inh = st['_cols']
    rows += rr
stats['数学新增行'] = len(rows) - n0
# 数学补录: 王子正(025200) 否→拟录取
key_of = {}
for r in rows:
    if r['kind'] == '复试':
        key_of[r['cand']] = (r['college'], r['code'], r['major'], r['direction'])
for _, t in parse_pdf_tables(os.path.join(RAW, '数学_补录.pdf')):
    for r in t:
        m = re.search(r'(?<!\d)(10251\d{10})(?!\d)', ''.join(r))
        if m and m.group(1) in key_of:
            col, cd, mj, dr = key_of[m.group(1)]
            rows.append({'college': col, 'code': cd, 'major': mj, 'direction': dr,
                         'cand': m.group(1), 'kind': '拟录取', 'note': '补录'})

# ---------- 3. 法学院 ----------
inh = None
n0 = len(rows)
for _, t in parse_pdf_tables(os.path.join(RAW, '法学_统考综合成绩.pdf')):
    rr, st = parse_both_ends_table(t, college='法学院', inherited_cols=inh)
    if st.get('_cols'):
        inh = st['_cols']
    rows += rr
stats['法学新增行'] = len(rows) - n0

# ---------- 4. 物理学院 ----------
h = open(os.path.join(RAW, '双端', '物理_综合成绩.html'), encoding='utf-8').read()
inh = None
n0 = len(rows)
for t in html_tables(h):
    rr, st = parse_both_ends_table(t, college='物理学院', inherited_cols=inh)
    if st.get('_cols'):
        inh = st['_cols']
    rows += rr
stats['物理新增行'] = len(rows) - n0

# ---------- 5. 聚合 + MPAcc 手工组 ----------
agg = aggregate(rows, CODE)
# MPAcc 125300 会计 全日制: 复试128(含少干5)/拟录取103(98非定向+5少干定向,全部10251)
agg[('商学院', '125300', '会计', '全日制')] = {
    'fushi': 128, 'luqu': 103, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0, 'names': set()}

# 红线: 统考录取>复试 → 剔除
drop = []
for k, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if a['fushi'] > 0 and tongkao > a['fushi']:
        drop.append(k)
for k in drop:
    problems.append(f'剔除组{k}: 统考录取{agg[k]["luqu"]-agg[k]["luqu_tiaoji"]}>复试{agg[k]["fushi"]}')
    del agg[k]

problems += [
    '机动学院统考拟录取名单/增补名单页面内容已撤(该公示已结束),无法采集',
    '体育学院综合成绩与拟录取公示内容已撤(公示期已过),无法采集',
    '外国语学院双端页仅见第三方镜像(educity,准考证号脱敏),官方页未定位,未采用',
    '化工/化学分子/生工/材料/药学/信息/社管(学硕)/艺术/马克思/卓越工程师学院: 仅公布无专业列的复试名单(死胡同),双端综合成绩页未定位或已撤,未覆盖',
    '商学院学硕(020200/120100/120200)、125100工商管理、125601/125602、025100金融、125500图情: 复试端无专业列或未公示,未覆盖',
    '125300会计(非全日制): 校级拟录取153人(大量调剂),但非全复试名单未公示,无法定复试人数,未覆盖',
]

problems0, report = verify(agg, SCHOOL)
for ln in report:
    print(ln)
problems = problems0 + problems

path, n = emit_migration(SCHOOL, CODE, agg, {
    'site': 'gschool.ecust.edu.cn 等',
    'label': '学院双端综合成绩/拟录取公示(资环/数学/法/物理)+商学院MPAcc复试名单+校级拟录取名单',
    'article_url': 'https://gschool.ecust.edu.cn/2026/0506/c12750a190107/page.htm',
    'title': '华东理工大学2026年硕士研究生拟录取名单公示(不含推免)',
    'file': '复录比管线/原始件/华东理工大学/'}, MIG_NO,
    scope_extra='双端学院按是否拟录取列计复试/录取;MPAcc复试128人(官网复试名单JPG含少干5)、拟录取103人(校级拟录取JPG人工核读);调剂按编号前5位!=10251剔除')
print('migration:', path, n, 'rows')
out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report, 'rows': n,
                  'agg': {str(k): {kk: (list(vv) if isinstance(vv, set) else vv)
                                   for kk, vv in v.items()} for k, v in agg.items()}})
log_source(SCHOOL, [
    '[run] 资环/数学/法/物理双端 + MPAcc手工组 -> %d rows, mig %04d' % (n, MIG_NO),
    'https://zhxy.ecust.edu.cn/2026/0402/c6481a189144/page.htm',
    'https://math.ecust.edu.cn/2026/0330/c13395a188963/page.htm',
    'https://fxy.ecust.edu.cn/2026/0328/c5872a188933/page.htm',
    'https://physics.ecust.edu.cn/2026/0327/c13357a188923/page.htm',
    'https://mpacc.ecust.edu.cn/cms/mpacc/zsxx/zsdt/477513841180676.html',
    'https://gschool.ecust.edu.cn/2026/0506/c12750a190107/page.htm'] + problems)
print('stats:', json.dumps(stats, ensure_ascii=False))
print('problems:', json.dumps(problems, ensure_ascii=False, indent=1))
