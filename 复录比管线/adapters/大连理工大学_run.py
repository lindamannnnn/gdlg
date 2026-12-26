# -*- coding: utf-8 -*-
"""大连理工大学 2026 复录比推算（定制适配器）
路线 a: 各学院《2026年硕士研究生复试成绩及拟录取结果公示》双端表(PDF附件)。
  统一表头: 序号/院系/考生编号/考生姓名/专业代码/专业名称/研究方向/初试/复试各项/总成绩/是否拟录取/备注。
口径: 复试人数=公示表全部考生行(剔除缺考/放弃); 统考录取=是否拟录取∈{拟录取}
  且考号前5位=10141(非打码时); 打码考号(如**07839/后5位)来源为一志愿公示,直接信任;
  备注含调剂/专项(少干/士兵/单独考试)的行剔除(两端对称)。
"""
import sys, os, re, time
from urllib.parse import urljoin
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables,
                      html_tables, aggregate, verify, emit_migration, out_json)

SCHOOL = '大连理工大学'
CODE = '10141'
MIG_NO = 63
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

problems = []
source_lines = []

# (学院, 公示页URL, 备注)
PAGES = [
    ('控制科学与工程学院', 'https://scse.dlut.edu.cn/info/1471/14322.htm', ''),
    ('信息与通信工程学院', 'https://ice.dlut.edu.cn/info/1208/7007.htm', ''),
    ('化工学院', 'https://chemeng.dlut.edu.cn/info/1118/31344.htm', '7个系附件'),
    ('电气工程学院', 'https://ee.dlut.edu.cn/info/1834/22074.htm', ''),
    ('物理学院', 'https://physics.dlut.edu.cn/info/1351/8101.htm', '复试/拟录取分附件'),
    ('船舶工程学院', 'https://naoe.dlut.edu.cn/info/1711/18752.htm', ''),
    ('计算机科学与技术学院', 'https://cs.dlut.edu.cn/info/1256/6060.htm', ''),
    ('材料科学与工程学院', 'https://mse.dlut.edu.cn/info/1150/11262.htm', ''),
    ('机械工程学院', 'https://me.dlut.edu.cn/info/1064/19047.htm', '考核结果双端'),
    ('软件学院', 'https://ss.dlut.edu.cn/info/1321/31592.htm', ''),
    ('力学与航空航天学院', 'https://lihang.dlut.edu.cn/info/1050/28582.htm', ''),
    ('化学学院', 'https://chem.dlut.edu.cn/info/1080/11640.htm', ''),
    ('生物工程学院', 'https://biotech.dlut.edu.cn/info/1343/12263.htm', ''),
    ('数学科学学院', 'https://math.dlut.edu.cn/info/1026/103752.htm', '应用数学'),
    ('马克思主义学院', 'https://marx.dlut.edu.cn/info/1008/23852.htm', ''),
    ('人文学院', 'https://fhss.dlut.edu.cn/info/1491/36752.htm', '复试考核结果'),
    ('建设工程学院', 'https://sche.dlut.edu.cn/info/1225/45801.htm', ''),
    ('建筑与艺术学院', 'https://aaschool.dlut.edu.cn/info/1029/9119.htm', '公示二'),
    ('外国语学院', 'https://fld.dlut.edu.cn/info/1114/12029.htm', '复试成绩公示一'),
]
# 直链 PDF (virtual_attach_file.vsb)
DIRECT_PDF = [
    ('高等教育研究院', 'https://gdjyyjzx.dlut.edu.cn/virtual_attach_file.vsb?afc=7MNUVPL8rknzUbU2NQ2oz9iol7snmUdZUzNZoRvDLmVkLmL0gihFp2hmCIa0U1yPM1yinShVMlLYnz6RMRVfU4CYoR-PLmMkoz-DM4VVLRAFU47ZU8W7UmrFLzVRUz9Jv2nto4OeoD6NqjN0qIbtpYyPLRl4g4CYMmNJqd-nx&oid=1059021758&tid=1053&nid=6269&e=.pdf'),
]

CAND_FULL = re.compile(r'^(10141\d{10})$')          # 完整15位
CAND_MASK = re.compile(r'^(?:\*+|10141\*+|\d{0,5}\*+)?\*?\d{4,6}$')  # 打码/后5位
SPECIAL = re.compile(r'少干|少数民族骨干|士兵|退役|单独考试|立功|强军')


def cache_path(url, ext):
    fn = re.sub(r'[^\w]+', '_', url)[-100:] + ext
    return os.path.join(RAW, fn)


def get(url, ext='.html'):
    p = cache_path(url, ext)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        with open(p, 'rb') as f:
            return f.read()
    try:
        data = fetch(url)
        with open(p, 'wb') as f:
            f.write(data)
        time.sleep(0.3)
        return data
    except Exception as e:
        problems.append(f'FETCH_FAIL {url} {e}')
        return None


ATT_RE = re.compile(r'href="([^"]*(?:__local/[^"]*|/system/_content/download\.jsp[^"]*|virtual_attach_file[^"]*|[^"]+\.pdf[^"]*))"', re.I)


def parse_pdf_rows(pdf_path, college):
    """返回 rows: dict(cand, code, major, direction, admitted(True/False/None), note)"""
    rows = []
    for pno, t in parse_pdf_tables(pdf_path):
        hdr = None
        start = 0
        for i, r in enumerate(t[:8]):
            cells = [re.sub(r'\s+', '', str(c or '')) for c in r]
            j = ''.join(cells)
            if '考生编号' in j or ('是否拟录取' in j):
                hdr = cells
                start = i
                break
        if hdr is None:
            continue

        def col(*keys):
            for k in keys:
                for i, h in enumerate(hdr):
                    if k in h:
                        return i
            return -1
        ci_cand = col('考生编号', '准考证')
        ci_code = col('专业代码', '专业代')
        ci_major = col('专业名称', '报考专业', '复试专业', '专业')
        ci_mode = col('学习方式')
        ci_res = col('是否拟录取', '拟录取结果', '录取结果', '考核结果', '录取状态')
        ci_note = col('备注')
        prev = ['', '']
        for r in t[start + 1:]:
            cells = [re.sub(r'\s+', '', str(c or '')) for c in r]
            if not any(cells):
                continue
            joined = ' '.join(cells)
            if '考生编号' in joined or '合计' in joined or '小计' in joined:
                continue
            cand = cells[ci_cand] if 0 <= ci_cand < len(cells) else ''
            full = bool(CAND_FULL.match(cand))
            masked = bool(re.search(r'\d', cand)) and ('*' in cand or (cand.isdigit() and len(cand) <= 6))
            if not full and not masked:
                continue
            code = cells[ci_code] if 0 <= ci_code < len(cells) else ''
            if not re.match(r'^\d{4,6}[A-Z]?\d?$', code):
                code = ''
            major = cells[ci_major] if 0 <= ci_major < len(cells) else ''
            if not code and not major:
                code, major = prev
            else:
                prev = [code or prev[0], major or prev[1]]
            if not major and not code:
                continue
            mode = cells[ci_mode] if 0 <= ci_mode < len(cells) else ''
            direction = '非全日制' if '非全' in mode else ('全日制' if '全' in mode else '')
            res = cells[ci_res] if 0 <= ci_res < len(cells) else ''
            note = cells[ci_note] if 0 <= ci_note < len(cells) else ''
            allnote = note + res
            if SPECIAL.search(allnote):
                continue
            if re.search(r'缺考|弃考|未参加|放弃', allnote):
                continue
            if '调剂' in allnote:
                continue
            if full and not cand.startswith(CODE):
                continue  # 外校考号=调剂
            admitted = None
            if res:
                if re.search(r'拟录取|^是$|录取', res) and not re.search(r'不拟录取|不予|未录取|不录取|递补', res):
                    admitted = True
                elif re.search(r'不拟录取|不予|未录取|不录取|淘汰|否', res):
                    admitted = False
            rows.append({'cand': cand, 'code': code, 'major': major,
                         'direction': direction, 'admitted': admitted,
                         'college': college})
    return rows


ROWS_ALL = []


def rows_to_pipeline(rows, college):
    n = 0
    for r in rows:
        # 完整 10141 考号直接用；任何打码形态(前补*或仅后5位)来源均为一志愿公示，补前缀视为非调剂
        uniq = r['cand'] if CAND_FULL.match(r['cand']) else (CODE + (r['cand'][-5:] if r['cand'] else '?') + '|' + r['major'] + '|' + r['direction'])
        row = {'college': r['college'] or college, 'code': r['code'], 'major': r['major'],
               'direction': r['direction'], 'cand': uniq, 'name': '', 'kind': '复试', 'note': ''}
        ROWS_ALL.append(row)
        n += 1
        if r['admitted']:
            r2 = dict(row)
            r2['kind'] = '拟录取'
            ROWS_ALL.append(r2)
    return n


def handle_pdf(url, data, college):
    p = cache_path(url, '.pdf')
    if not os.path.exists(p):
        with open(p, 'wb') as f:
            f.write(data)
    if data[:4] != b'%PDF':
        problems.append(f'NOT_PDF {url} {len(data)}B')
        return 0
    rows = parse_pdf_rows(p, college)
    return rows_to_pipeline(rows, college)


# 1) 学院公示页
for college, url, note in PAGES:
    data = get(url)
    if not data:
        continue
    html = data.decode('utf-8', 'ignore')
    n_total = 0
    atts = []
    for m in ATT_RE.finditer(html):
        att = urljoin(url, m.group(1).replace('&amp;', '&'))
        if att not in atts:
            atts.append(att)
    if not atts:
        # 页面内嵌表格
        tabs = html_tables(html)
        problems.append(f'NO_ATT {college} {url} tables={len(tabs)}')
        continue
    for att in atts:
        d2 = get(att, '.pdf')
        if not d2:
            continue
        # 跳过非名单附件(承诺书/监督组/办法)
        base = att.lower()
        n = handle_pdf(att, d2, college)
        if n:
            n_total += n
            source_lines.append(f'{college} 附件 {att[-60:]} -> {n}行')
    if n_total == 0:
        problems.append(f'PARSE0 {college} {url} atts={len(atts)}')
    else:
        print(f'{college}: {n_total}行')

# 2) 直链 PDF
for college, url in DIRECT_PDF:
    data = get(url, '.pdf')
    if not data:
        continue
    n = handle_pdf(url, data, college)
    print(f'{college}: {n}行')
    if n:
        source_lines.append(f'{college} 直链 -> {n}行')

agg = aggregate(ROWS_ALL, CODE)

clean = {}
for k, a in agg.items():
    if a['luqu'] > a['fushi']:
        problems.append(f"录取>复试 {k} fushi={a['fushi']} luqu={a['luqu']}")
        continue
    if a['luqu'] == 0:
        problems.append(f'仅复试端(无拟录取标记) {k} fushi={a["fushi"]}')
        continue
    clean[k] = a

prob, report = verify(clean, SCHOOL)
problems.extend(prob)

tf = sum(a['fushi'] for a in clean.values())
tl = sum(a['luqu'] for a in clean.values())
ncols = len({k[0] for k in clean})
meta = {
    'site': 'dlut.edu.cn',
    'label': '大连理工大学各学院2026年硕士研究生复试成绩及拟录取结果公示(双端)',
    'article_url': 'https://gs.dlut.edu.cn/info/1173/50552.htm',
    'title': '大连理工大学2026年各学院硕士研究生复试成绩及拟录取结果公示',
    'file': '复录比管线/原始件/大连理工大学/',
}
scope = (f'各学院复试成绩及拟录取结果公示双端表; 复试人数=公示考生行(剔缺考/放弃); '
         f'统考录取=是否拟录取=拟录取且考号前5位=10141(打码考号来源为一志愿公示直接信任); '
         f'备注含调剂/少干/士兵/单独考试剔除(两端对称)。覆盖学院数={ncols}; 复试{tf}/统考录取{tl}。')
path, n = emit_migration(SCHOOL, CODE, clean, meta, MIG_NO, scope)
log_source(SCHOOL, source_lines)
out_json(SCHOOL, {'stats': {str(k): {kk: vv for kk, vv in a.items() if kk != 'names'}
                            for k, a in clean.items()},
                  'problems': problems,
                  'totals': {'fushi': tf, 'admit': tl}, 'mig': MIG_NO, 'rows': n})
print(f'[{SCHOOL}] groups={len(clean)} colleges={ncols} mig_rows={n} path={path}')
print(f'  复试合计={tf} 录取合计={tl}')
for p in problems[:60]:
    print('PROBLEM:', p)
