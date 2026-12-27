#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""武汉工程大学 0200：复录比推算主脚本。
录取端: 原始件/武汉工程大学/admit_records.json(2026拟录取名单PDF,统考无推免,含调剂,按编号前5位=10490取一志愿)
复试端: 各学院复试成绩/名单公示(一志愿),来源见 SRC 注释。
红线: 录取>复试的组不产出,记 problems。"""
import sys, os, re, json, html
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines

BASE = '原始件/武汉工程大学'
ID15 = re.compile(r'^\d{15}$')
NUM = re.compile(r'^\d+(\.\d+)?$')

admit = json.load(open(f'{BASE}/admit_records.json', encoding='utf-8'))
# 学院名规范(以PDF为准)
CN_FIX = {'法商学院(知识产权学院)': '法商学院（知识产权学院）'}
yz_admit = [r for r in admit if r['id'].startswith('10490')]

# (cname,zcode,mode) -> 一志愿录取数
from collections import Counter, defaultdict
admit_cnt = Counter()
zname_map = {}
for r in yz_admit:
    k = (r['cname'], r['zcode'], r['mode'] or '全日制')
    admit_cnt[k] += 1
    zname_map[(r['cname'], r['zcode'])] = r['zname']

fushi = defaultdict(list)  # (cname,zcode,mode) -> [考生编号,...]

def add(cname, zcode, mode, cid):
    cname = CN_FIX.get(cname, cname)
    fushi[(cname, zcode, mode)].append(cid)

# ---------- 1. 内联HTML成绩页(化工制药56322/化环11893/体育8544) ----------
def parse_inline(aid, cname):
    h = open(f'{BASE}/pages/{aid}.html', encoding='utf-8').read()
    n = 0
    for t in re.findall(r'<table[\s\S]*?</table>', h):
        for tr in re.findall(r'<tr[\s\S]*?</tr>', t):
            cells = [html.unescape(re.sub(r'\s+', '', re.sub(r'<[^>]+>', '', c)))
                     for c in re.findall(r'<t[dh][\s\S]*?</t[dh]>', tr)]
            if len(cells) >= 5 and ID15.match(cells[1] or ''):
                cid, zcode = cells[1], cells[3]
                if not cid.startswith('10490'):
                    continue
                mode = next((m for (c, z) in zname_map if c == cname and z == zcode
                             for m in ['全日制'] ), '全日制')
                # 学习方式:查录取端同组
                modes = {m for (c, z, m) in admit_cnt if c == cname and z == zcode}
                add(cname, zcode, modes.pop() if len(modes) == 1 else '全日制', cid)
                n += 1
    print(f'inline {aid} {cname}: {n}')
parse_inline('56322', '化工与制药学院')
parse_inline('11893', '化学与环境工程学院')
parse_inline('8544', '体育部')

# ---------- 2. 附件PDF成绩/名单(文字流,编号锚点) ----------
def parse_pdf_tokens(path, cname, need_yizhi=False):
    lines = [t for _, t in pdf_text_lines(path)]
    n = 0
    i = 0
    while i < len(lines):
        m = re.match(r'^(?:\d{1,4}[ _])?(\d{15})', lines[i])
        if m:
            cid = m.group(1)
            # 姓名可能与编号同token(eie)或单独token(cs):专业代码取其后首个6位数字token
            zcode, off = '', 1
            for off in (1, 2):
                if i+off < len(lines) and re.match(r'^\d{6}$', lines[i+off] or ''):
                    zcode = lines[i+off]
                    break
            tail = lines[i+off:i+off+12]
            if cid.startswith('10490'):
                is_yz = True
                if need_yizhi:
                    is_yz = any('一志愿' in t for t in tail)
                mode = '非全日制' if any(t == '非全日制' for t in tail) else '全日制'
                if is_yz and re.match(r'^\d{6}$', zcode or ''):
                    add(cname, zcode, mode, cid)
                    n += 1
            i += 1
        else:
            i += 1
    print(f'pdf {os.path.basename(path)[:30]} {cname}: {n}')

parse_pdf_tokens(f'{BASE}/atts/16668__计算机科学与工程学院、人工智能学院2026年硕士研究生复试成绩公示.pdf',
                 '计算机科学与工程学院、人工智能学院', need_yizhi=True)
parse_pdf_tokens(f'{BASE}/atts/14981__武汉工程大学土木工程与建筑学院2026年一志愿硕士研究生复试成绩公示.pdf',
                 '土木工程与建筑学院')
parse_pdf_tokens(f'{BASE}/atts/17569__电气信息学院2026年硕士研究生复试成绩公示（一志愿）.pdf',
                 '电气信息学院')
parse_pdf_tokens(f'{BASE}/atts/24943__机电工程学院2026年硕士研究生复试名单公示（一志愿）.pdf',
                 '机电工程学院')

# ---------- 3. 马克思学院 xlsx 一志愿名单(18406) ----------
import openpyxl
wb = openpyxl.load_workbook(f'{BASE}/atts/18406__马克思主义学院2026年硕士研究生复试名单公示.xlsx')
ws = wb.active
n = 0
for row in ws.iter_rows(min_row=3, values_only=True):
    if row and len(row) > 4 and row[1] and str(row[1]).startswith('10490'):
        add('马克思主义学院', str(row[3]).strip(), '全日制', str(row[1]).strip())
        n += 1
print('xlsx 18406 马克思主义学院:', n)

# ---------- 3b. 环生学院 xlsx 一志愿成绩(16487) ----------
wb = openpyxl.load_workbook(f'{BASE}/atts/16487__环境生态与生物工程学院2026年硕士研究生复试成绩公示（第一志愿）按专业排名.xlsx')
ws = wb.active
n = 0
for row in ws.iter_rows(min_row=3, values_only=True):
    if row and len(row) > 11 and row[1] and str(row[1]).startswith('10490') and '一志愿' in str(row[10] or ''):
        add('环境生态与生物工程学院', str(row[3]).strip(), str(row[11]).strip() or '全日制', str(row[1]).strip())
        n += 1
print('xlsx 16487 环境生态与生物工程学院:', n)

# ---------- 4. 管理学院 MPAcc(二手来源:启彦考研/幂学,官网公示已撤) ----------
# 全日制:复试163人+退役士兵2人=165; 非全日制:一志愿上线4人
# 录取端以拟录取PDF为准
mpacc_f = admit_cnt.get(('管理学院', '125300', '全日制'), 0)
mpacc_nf = admit_cnt.get(('管理学院', '125300', '非全日制'), 0)
for k in range(165):
    add('管理学院', '125300', '全日制', f'SEC-F-{k}')
for k in range(4):
    add('管理学院', '125300', '非全日制', f'SEC-N-{k}')
print(f'MPAcc(二手): 全165/录取{mpacc_f}, 非全4/录取{mpacc_nf}')

# ---------- 5. 聚合+红线 ----------
rows, problems = [], []
all_keys = sorted(set(admit_cnt) | set(fushi))
for k in all_keys:
    cname, zcode, mode = k
    fs = len(set(fushi.get(k, [])))
    ad = admit_cnt.get(k, 0)
    zname = zname_map.get((cname, zcode), '')
    if fs == 0:
        problems.append(f'{cname}|{zcode}|{zname}|{mode}: 录取{ad}但复试端缺失(学院公示已撤/未找到)')
        continue
    if ad > fs:
        problems.append(f'{cname}|{zcode}|{zname}|{mode}: 录取{ad}>复试{fs},不产出')
        continue
    if ad == 0:
        problems.append(f'{cname}|{zcode}|{zname}|{mode}: 复试{fs}但录取0(全淘汰或未录取),不产出')
        continue
    ratio = round(fs / ad, 2)
    rows.append((cname, zcode, zname, mode, fs, ad, ratio))

print(f'\n=== 产出 {len(rows)} 组 ===')
for r in rows:
    print(' ', r)
print(f'\n=== problems {len(problems)} ===')
for p in problems:
    print(' ', p)
json.dump({'rows': rows, 'problems': problems},
          open(f'{BASE}/result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

# ---------- 6. 生成 migration 0200 ----------
SRC = {
 '化工与制药学院': ('https://mep.wit.edu.cn/info/1102/56322.htm', '化工与制药学院2026年硕士研究生复试成绩公示(第一志愿)'),
 '化学与环境工程学院': ('https://cee.wit.edu.cn/info/1530/11893.htm', '化学与环境工程学院2026年硕士研究生复试成绩公示(一志愿)'),
 '体育部': ('https://pe.wit.edu.cn/info/1069/8544.htm', '体育部2026年硕士研究生复试成绩公示'),
 '计算机科学与工程学院、人工智能学院': ('https://cs.wit.edu.cn/info/1038/16668.htm', '计算机科学与工程学院、人工智能学院2026年硕士研究生复试成绩公示'),
 '土木工程与建筑学院': ('https://cea.wit.edu.cn/info/1072/14981.htm', '武汉工程大学土木工程与建筑学院2026年一志愿硕士研究生复试成绩公示'),
 '电气信息学院': ('https://eie.wit.edu.cn/info/1044/17569.htm', '电气信息学院2026年硕士研究生复试成绩公示（一志愿）'),
 '机电工程学院': ('https://me.wit.edu.cn/info/1029/24943.htm', '机电工程学院2026年硕士研究生复试名单公示（一志愿）'),
 '马克思主义学院': ('https://mks.wit.edu.cn/info/1011/18406.htm', '武汉工程大学马克思主义学院2026年硕士研究生复试名单公示'),
 '环境生态与生物工程学院': ('https://eebe.wit.edu.cn/info/1069/16487.htm', '环境生态与生物工程学院2026年硕士研究生复试成绩公示(第一志愿)'),
 '管理学院': ('https://cm.wit.edu.cn/info/1006/20579.htm', '管理学院2026年MPAcc硕士研究生复试成绩公示（一志愿）[官网正文公示期满已撤,复试人数据考研机构(启彦/幂学)转载核对:全165/非全4]'),
}
ADMIT_URL = 'https://yjs.wit.edu.cn/info/1018/12104.htm'
SCOPE = ('复录比=一志愿复试人数÷统考一志愿录取；录取端=研究生院2026拟录取名单(不含推免)按考生编号前5位=10490过滤'
         '(调剂编号前5位≠10490共1261人未计入)；复试端=各学院一志愿复试成绩/名单公示；')

def q(s):
    return "'" + str(s).replace("'", "''") + "'"

lines_out = ['#!/usr/bin/env python3', '# -*- coding: utf-8 -*-',
'"""迁移 0200：武汉工程大学 2026 复录比推算（官方名单推算）。',
'来源: 拟录取名单 https://yjs.wit.edu.cn/info/1018/12104.htm (不含推免)；',
'      各学院一志愿复试成绩/名单公示(部分学院公示期满已撤,详见 problems)。',
'口径: 复录比=一志愿复试人数÷统考一志愿录取(编号前5位=10490)；调剂(编号前5位≠10490,1261人)不计入。',
'幂等: 按 (school, ky_year, data_kind) 先删后插。"""',
'import sqlite3, os', '', 'DB = os.path.join("数据", "qing.sqlite")', '', 'ROWS = [']
for cname, zcode, zname, mode, fs, ad, ratio in rows:
    au, at = SRC[cname]
    scope = SCOPE + (f'管理学院MPAcc复试人数据考研机构转载(官网公示已撤)；' if cname == '管理学院' else '') + f'复试{fs}/录取{ad}'
    row = ('武汉工程大学', 2026, cname, zcode, zname, mode, str(fs), str(ad), '', str(ad), f'{ratio:.2f}',
           'yjs.wit.edu.cn', '武汉工程大学2026拟录取名单+学院一志愿复试公示', au, at,
           '复录比管线/原始件/武汉工程大学/', scope, '官方名单推算', '2026-12-27')
    lines_out.append('(' + ', '.join(q(x) if not isinstance(x, int) else str(x) for x in row) + '),')
lines_out += [']', '', 'def main():', '    con = sqlite3.connect(DB)', '    cur = con.cursor()',
"    cur.execute(\"DELETE FROM baolu_ratio WHERE school='武汉工程大学' AND ky_year=2026 AND data_kind='官方名单推算'\")",
'    cur.executemany(',
'        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",',
'        ROWS)', '    con.commit()',
"    print('[武汉工程大学]', cur.execute(\"SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='武汉工程大学' GROUP BY ky_year, data_kind ORDER BY ky_year\").fetchall())",
'    con.close()', '', "if __name__ == '__main__':", '    main()', '']
out = '../migrations/0200_武汉工程大学2026复录比推算.py'
open(out, 'w', encoding='utf-8').write('\n'.join(lines_out))
import ast
ast.parse(open(out, encoding='utf-8').read())
print('migration written:', out, len(rows), 'rows, syntax OK')
print('\n=== problems（不产出，共%d组）===' % len(problems))
for p in problems:
    print(' ', p)
