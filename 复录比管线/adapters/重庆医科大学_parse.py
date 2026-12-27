#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CQMU 学院级公示页统一解析 → 与校级非冲突组合并 → migration 0203。
口径: 非冲突(专业,方向)组用校级双端; 冲突组用学院级"双端单表"一志愿批次自洽(fs/ad同页)。
      学院页缺失的冲突组记 problems。调整/调剂批次不计入(与校级一志愿口径一致)。"""
import sys, os, re, json, html, glob
from collections import Counter, defaultdict
PIPE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PIPE)
from pipeline import pdf_text_lines

BASE = os.path.join(PIPE, '原始件/重庆医科大学')
PAGES = f'{BASE}/pages'
ATTS = f'{BASE}/atts'

# ---------- 通用工具 ----------
def parse_tables_html(path):
    h = open(path, encoding='utf-8', errors='ignore').read()
    out = []
    for t in re.findall(r'<table[\s\S]*?</table>', h):
        rows = []
        for tr in re.findall(r'<tr[\s\S]*?</tr>', t):
            cells = [html.unescape(re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', c)))
                     for c in re.findall(r'<t[dh][\s\S]*?</t[dh]>', tr)]
            if cells:
                rows.append(cells)
        if rows:
            out.append(rows)
    title = re.search(r'<title>(.*?)</title>', h, re.S)
    return (html.unescape(title.group(1)).strip() if title else ''), out

ZCODE_RE = re.compile(r'专业代码[:：]\s*([0-9A-Z]{5,6})')
ZNAME_RE = re.compile(r'专业名称（方向）[:：]\s*([^\s复试]+)')

def split_zname(s):
    """'内科学（消化系病）' -> ('内科学','消化系病'); '内科学-肾病' -> ('内科学','肾病')"""
    s = s.strip().replace(' ', '').replace('－', '-').replace('–', '-').replace('—', '-')
    m = re.match(r'^(.*?)（(.*?)）\s*$', s)
    if m:
        return m.group(1), m.group(2)
    m = re.match(r'^(.*?)\((.*?)\)\s*$', s)
    if m:
        return m.group(1), m.group(2)
    if '-' in s:
        a, b = s.split('-', 1)
        return a, b
    return s, '不区分研究方向'

def status_of(cells):
    for c in reversed(cells):
        if c.startswith('是'):
            return '是'
        if '候补' in c:
            return '候补'
        if c in ('否', '不录取', '未录取'):
            return '否'
    return '否'

NUM_RE = re.compile(r'^10631[\d*]{4,10}$')   # 打码或全量编号

def records_from_rows(rows, cname, batch, cur=None):
    """rows: 已拍平的单元格行; 遇'专业代码'行切换当前专业; 数据行=首格10631开头。"""
    recs = []
    for r in rows:
        line = ''.join(r)
        m = ZCODE_RE.search(line)
        if m and not any(NUM_RE.match(c) for c in r):
            zname_m = ZNAME_RE.search(line)
            zn, fx = split_zname(zname_m.group(1)) if zname_m else ('', '不区分研究方向')
            cur = (m.group(1), zn, fx)
            continue
        if r and NUM_RE.match(r[0]):
            if cur is None:
                continue
            recs.append((cname, cur[0], cur[1], cur[2], batch, status_of(r)))
    return recs, cur

# ---------- 1. 校级双端(与一版相同) ----------
def parse_table_first(path):
    h = open(path, encoding='utf-8').read()
    t = re.findall(r'<table[\s\S]*?</table>', h)[0]
    out = []
    for tr in re.findall(r'<tr[\s\S]*?</tr>', t):
        cells = [html.unescape(re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', c)))
                 for c in re.findall(r'<t[dh][\s\S]*?</t[dh]>', tr)]
        if cells:
            out.append(cells)
    return out

fs_rows = parse_table_first(f'{BASE}/2809_校级一志愿复试名单.html')
fushi = Counter(); zname_map = {}
for r in fs_rows[1:]:
    if len(r) < 6 or not re.match(r'^10631', r[0]):
        continue
    zcode, zname, fx = r[2], r[3], r[5]
    fushi[(zcode, fx)] += 1
    zname_map[(zcode, fx)] = zname

ad_rows = parse_table_first(f'{BASE}/2839_校级统考拟录取名单.html')
admit = Counter(); cname_of = defaultdict(Counter); tiaoji = 0
for r in ad_rows[1:]:
    if len(r) < 13 or not re.match(r'^\d{5}', r[1]):
        continue
    cid, zcode, zname, fx, cname = r[1], r[4], r[5], r[7], r[12]
    if not cid.startswith('10631'):
        tiaoji += 1
        continue
    admit[(cname, zcode, fx)] += 1
    zname_map[(zcode, fx)] = zname
    cname_of[(zcode, fx)][cname] += 1

conflict = {k for k, v in cname_of.items() if len(v) > 1}
print(f'校级: 复试{sum(fushi.values())}/{len(fushi)}组 一志愿录取{sum(admit.values())}/{len(cname_of)}组 冲突{len(conflict)} 调剂{tiaoji}')

# ---------- 2. 学院级页解析 ----------
recs = []

def add(new):
    recs.extend(new)

# basic_*.html: 单表, 专业在标题(一志愿批次只取标题含'第一志愿复试'且不含'调整')
for p in sorted(glob.glob(f'{PAGES}/basic_*.html')):
    title, tables = parse_tables_html(p)
    batch = '调整' if '调整' in title else '一志愿'
    m = re.search(r'([0-9A-Z]{6})\s+(.+?)\s*-\s*重庆医科大学', title)
    zn, fx = split_zname(m.group(2)) if m else ('', '不区分研究方向')
    zcode = m.group(1) if m else ''
    if tables:
        cur = (zcode, zn, fx)
        rs, _ = records_from_rows([r for t in tables for r in t], '基础医学院', batch, cur)
        add(rs)
        print(f'basic {os.path.basename(p)} {batch} {zcode}({zn}/{fx}) -> {len(rs)}')

# jyx_3544: 块式表
_, tables = parse_tables_html(f'{PAGES}/jyx_3544.html')
flat = [r for t in tables for r in t]
rs, _ = records_from_rows(flat, '检验医学院', '一志愿')
add(rs); print('jyx ->', len(rs))

# ganran_1677: 单表无专业行, 校级该实验室仅100208临床检验诊断学
_, tables = parse_tables_html(f'{PAGES}/ganran_1677.html')
rs, _ = records_from_rows([r for t in tables for r in t], '感染性疾病分子生物学教育部重点实验室', '一志愿',
                          ('100208', '临床检验诊断学', '不区分研究方向'))
add(rs); print('ganran ->', len(rs))

# sklume / rh / mi_6213 / mi_6217 / nursing: 块式
for f, cn in [('sklume_1825.html', '超声医学工程国家重点实验室'), ('rh_4403.html', '附属康复医院'),
              ('mi_6213.html', '人工智能医学学院'), ('mi_6217.html', '人工智能医学学院'),
              ('nursing_3963.html', '护理学院')]:
    _, tables = parse_tables_html(f'{PAGES}/{f}')
    rs, _ = records_from_rows([r for t in tables for r in t], cn, '一志愿')
    add(rs); print(f'{f} ->', len(rs))

# mks PDF / chcmu PDF / lc1a/lc1b/lc3 PDF: 文字流
def parse_pdf_flow(path, cname, batch='一志愿'):
    lines = [t for _, t in pdf_text_lines(path)]
    out = []
    cur = None
    i = 0
    while i < len(lines):
        s = lines[i].strip()
        m = re.match(r'^专业代码[:：]\s*([0-9A-Z]{5,6})\s*(.*)$', s)
        if m:
            rest = m.group(2)
            zn = ''
            zm = re.search(r'专业名称（方向）[:：]\s*(.+?)(?:\s*复试日期.*)?$', rest)
            if zm:
                zn = zm.group(1)
            elif re.search(r'专业名称', rest) or rest == '':
                j = i + 1
                while j < len(lines) and not re.match(r'^(考生编号|序号|1063|复试日期)', lines[j].strip()):
                    if not re.match(r'^(专业名称|（方向）)[:：]?$', lines[j].strip()):
                        zn += lines[j].strip().replace('复试日期', '')
                    j += 1
                zn = re.sub(r'复试日期.*$', '', zn).strip()
            zname2, fx2 = split_zname(zn) if zn else ('', '不区分研究方向')
            cur = (m.group(1), zname2, fx2)
            i += 1
            continue
        if re.match(r'^专业名称（方向）[:：]\s*$', s) and cur:
            zn = ''
            j = i + 1
            while j < len(lines) and not re.match(r'^(考生编号|序号|1063|复试日期)', lines[j].strip()):
                zn += lines[j].strip()
                j += 1
            zn = re.sub(r'复试日期.*$', '', zn).strip()
            zname2, fx2 = split_zname(zn)
            cur = (cur[0], zname2, fx2)
            i += 1
            continue
        if NUM_RE.match(s) and cur:
            status = '否'
            for k in range(i + 1, min(i + 8, len(lines))):
                t2 = lines[k].strip()
                if NUM_RE.match(t2) or re.match(r'^专业代码', t2):
                    break
                if t2.startswith('是'):
                    status = '是'; break
                if '候补' in t2:
                    status = '候补'; break
                if t2 in ('否', '不录取', '未录取'):
                    status = '否'; break
            out.append((cname, cur[0], cur[1], cur[2], batch, status))
        i += 1
    return out

mks_pdf = glob.glob(f'{ATTS}/mks_7249__*.pdf')[0]
rs = parse_pdf_flow(mks_pdf, '马克思主义学院'); add(rs); print('mks pdf ->', len(rs))
chcmu_pdf = glob.glob(f'{ATTS}/chcmu__*第一志愿复试成绩公示.pdf')[0]
rs = parse_pdf_flow(chcmu_pdf, '儿科学院'); add(rs); print('chcmu pdf ->', len(rs))
for f in ['lc1a_pdf.pdf', 'lc1b_pdf.pdf']:
    rs = parse_pdf_flow(f'{PAGES}/{f}', '第一临床学院'); add(rs); print(f, '->', len(rs))
rs = parse_pdf_flow(f'{PAGES}/lc3_pdf.pdf', '第三临床学院'); add(rs); print('lc3 pdf ->', len(rs))

# xls: lc2×59(一志愿) / zyy(一志愿) / uhcmu(调整,不计但打印核对)
import xlrd
def parse_xls(path, cname, batch):
    wb = xlrd.open_workbook(path)
    out = []
    for sh in wb.sheets():
        rows = []
        for i in range(sh.nrows):
            cells = [str(sh.cell_value(i, j)).strip() for j in range(sh.ncols)]
            cells = [c[:-2] if c.endswith('.0') else c for c in cells]
            if any(cells):
                rows.append(cells)
        rs, _ = records_from_rows(rows, cname, batch)
        out.extend(rs)
    return out

n_lc2 = 0
for p in sorted(glob.glob(f'{ATTS}/lc2_*.xls')):
    try:
        rs = parse_xls(p, '第二临床学院', '一志愿')
        add(rs); n_lc2 += len(rs)
    except Exception as e:
        print('lc2 xls ERR', os.path.basename(p), str(e)[:60])
print('lc2 xls total ->', n_lc2)
zyy_xls = glob.glob(f'{ATTS}/zyy_3282__*.xls')
if zyy_xls:
    rs = parse_xls(zyy_xls[0], '中医药学院', '一志愿'); add(rs); print('zyy xls ->', len(rs))
uh_xls = glob.glob(f'{ATTS}/uhcmu__*.xls')
if uh_xls:
    rs = parse_xls(uh_xls[0], '第四临床学院', '调整'); print('uhcmu 调整(不计) ->', len(rs))

# ---------- 3. 聚合学院级(一志愿批次) ----------
# 方向归一: 学院页截断缺方向的块(校级无该(专业,不区分)组),按校级唯一候选方向对齐
blk = defaultdict(lambda: [0, 0])   # (cn,zc,fx) -> [fs,ad]
for cn, zc, zn, fx, batch, st in recs:
    if batch != '一志愿':
        continue
    blk[(cn, zc, fx)][0] += 1
    if st == '是':
        blk[(cn, zc, fx)][1] += 1
remap = {}
for (cn, zc, fx), (bfs, bad) in blk.items():
    if fx != '不区分研究方向' or (zc, fx) in cname_of or (zc, fx) in fushi:
        continue
    cand = [f for (z, f), cs in cname_of.items()
            if z == zc and cn in cs and f != '不区分研究方向' and (cn, zc, f) not in blk]
    exact = [f for f in cand if admit.get((cn, zc, f), 0) == bad]
    if len(exact) == 1:
        remap[(cn, zc, fx)] = exact[0]
        print(f'方向对齐: {cn}|{zc} 不区分研究方向 -> {exact[0]} (块{bfs}/{bad}=校级{admit[(cn,zc,exact[0])]})')
if remap:
    recs = [(cn, zc, zn, remap.get((cn, zc, fx), fx), b, st) for cn, zc, zn, fx, b, st in recs]

cfs = Counter(); cad = Counter(); czname = {}
for cn, zc, zn, fx, batch, st in recs:
    if batch != '一志愿':
        continue
    cfs[(cn, zc, fx)] += 1
    if st == '是':
        cad[(cn, zc, fx)] += 1
    if zn:
        czname[(cn, zc, fx)] = zn
print('学院级一志愿: fs组', len(cfs), 'ad组', len(cad))

# ---------- 4. 合并产出: 学院页优先(自洽), 无学院页的非冲突组用校级兜底 ----------
rows, problems = [], []
FS_URL = 'https://yjszs.cqmu.edu.cn/info/1119/2809.htm'
AD_URL = 'https://yjszs.cqmu.edu.cn/info/1119/2839.htm'

all_keys = set()
for k in set(fushi) | set(cname_of):
    for c in cname_of.get(k, {}) or {'?': 0}:
        all_keys.add((c, k[0], k[1]))
for cn, zc, fx in cfs:
    all_keys.add((cn, zc, fx))

for cname, zcode, fx in sorted(all_keys):
    key = (cname, zcode, fx)
    zname = zname_map.get((zcode, fx), '') or czname.get(key, '')
    ad_sch = admit.get(key, 0)
    if key in cfs:                      # 学院级页覆盖
        fs, ad = cfs[key], cad.get(key, 0)
        if ad == 0:
            problems.append(f'{cname}|{zcode}|{zname}|{fx}: 学院页复试{fs}但拟录取0(校级{ad_sch}),不产出')
            continue
        if ad > fs:
            problems.append(f'{cname}|{zcode}|{zname}|{fx}: 学院页录取{ad}>复试{fs},不产出')
            continue
        notes = []
        tot_fs = fushi.get((zcode, fx), 0)
        if (zcode, fx) not in conflict and tot_fs and fs != tot_fs:
            notes.append(f'复试{fs}≠校级名单{tot_fs}(疑有放弃复试)')
        if ad != ad_sch:
            notes.append(f'录取{ad}≠校级{ad_sch}(含校内调整)')
        note = '(' + ','.join(notes) + ',按学院页)' if notes else ''
        rows.append((cname, zcode, zname, fx, fs, ad, round(fs / ad, 2), f'学院级{note}'))
        continue
    if (zcode, fx) in conflict:         # 冲突组且无学院页
        if ad_sch:
            problems.append(f'{cname}|{zcode}|{zname}|{fx}: 冲突组缺学院级公示页(校级录取{ad_sch}),不产出')
        continue
    # 非冲突组校级口径
    fs, ad = fushi.get((zcode, fx), 0), ad_sch
    if ad > fs:
        problems.append(f'{cname}|{zcode}|{zname}|{fx}: 校级录取{ad}>复试{fs}(含校内调整录取),不产出')
        continue
    if ad == 0:
        problems.append(f'{cname}|{zcode}|{zname}|{fx}: 复试{fs}但录取0,不产出')
        continue
    rows.append((cname, zcode, zname, fx, fs, ad, round(fs / ad, 2), '校级'))

print(f'\n产出 {len(rows)} 组 (校级{sum(1 for r in rows if r[7]=="校级")} 学院级{sum(1 for r in rows if r[7]!="校级")}); problems {len(problems)}')
json.dump({'rows': rows, 'problems': problems},
          open(f'{BASE}/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---------- 5. 生成 migration ----------
SCOPE_SCH = ('复录比=一志愿复试人数÷统考一志愿录取；复试端=学校2026一志愿复试名单(2124人,均10631)；'
             f'录取端=学校2026统考拟录取名单(不含推免/长学制)按编号前5位=10631过滤,调剂{tiaoji}人未计入；'
             '该(专业,方向)全校仅一个学院招生,校级配对可靠；')
SCOPE_COL = ('复录比=一志愿复试人数÷一志愿拟录取；该(专业,方向)跨多学院招生,校级复试名单无学院列,'
             '改用学院一志愿复试成绩公示(双端单表,考生编号/是否拟录取同页自洽,候补计复试不计录取)；'
             '录取端与学校统考拟录取名单互核；')

def q(s):
    return "'" + str(s).replace("'", "''") + "'"

lines_out = ['#!/usr/bin/env python3', '# -*- coding: utf-8 -*-',
'"""迁移 0203：重庆医科大学 2026 复录比推算（官方名单推算）。',
'来源: 校级 一志愿复试名单 https://yjszs.cqmu.edu.cn/info/1119/2809.htm +',
'      统考拟录取名单 https://yjszs.cqmu.edu.cn/info/1119/2839.htm (不含推免/长学制)；',
'      (专业,方向)跨学院组改用各学院一志愿复试成绩公示(双端单表)。',
'口径: 复录比=一志愿复试人数÷统考一志愿录取(编号前5位=10631,调剂不计)；',
'      候补计复试不计录取;调整/调剂批次不计。',
'幂等: 按 (school, ky_year, data_kind) 先删后插。"""',
'import sqlite3, os', '', 'DB = os.path.join("数据", "qing.sqlite")', '', 'ROWS = [']
for cname, zcode, zname, fx, fs, ad, ratio, src in rows:
    if src == '校级':
        scope = SCOPE_SCH + f'复试{fs}/录取{ad}'
        label, url = '重庆医科大学2026一志愿复试名单+统考拟录取名单', AD_URL
        title = '重庆医科大学2026年全国硕士研究生统考拟录取名单公示/2026年攻读硕士学位研究生一志愿复试名单'
        site = 'yjszs.cqmu.edu.cn'
    else:
        scope = SCOPE_COL + f'复试{fs}/录取{ad}' + (src.replace('学院级', '') if '(' in src else '')
        label, url = f'{cname}2026一志愿复试成绩公示', AD_URL
        title = f'{cname}2026年硕士研究生第一志愿复试成绩公示'
        site = '各学院官网(见原始件)'
    row = ('重庆医科大学', 2026, cname, zcode, zname, fx if fx else '不区分研究方向',
           str(fs), str(ad), '', str(ad), f'{ratio:.2f}', site, label, url, title,
           '复录比管线/原始件/重庆医科大学/', scope, '官方名单推算', '2026-12-27')
    lines_out.append('(' + ', '.join(q(x) if not isinstance(x, int) else str(x) for x in row) + '),')
lines_out += [']', '', 'def main():', '    con = sqlite3.connect(DB)', '    cur = con.cursor()',
"    cur.execute(\"DELETE FROM baolu_ratio WHERE school='重庆医科大学' AND ky_year=2026 AND data_kind='官方名单推算'\")",
'    cur.executemany(',
'        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",',
'        ROWS)', '    con.commit()',
"    print('[重庆医科大学]', cur.execute(\"SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='重庆医科大学' GROUP BY ky_year, data_kind ORDER BY ky_year\").fetchall())",
'    con.close()', '', "if __name__ == '__main__':", '    main()', '']
out = os.path.join(os.path.dirname(PIPE), 'migrations/0203_重庆医科大学2026复录比推算.py')
open(out, 'w', encoding='utf-8').write('\n'.join(lines_out))
import ast
ast.parse(open(out, encoding='utf-8').read())
print('migration written:', out, len(rows), 'rows, syntax OK')
print('\n=== problems ===')
for p in problems:
    print(' ', p)
