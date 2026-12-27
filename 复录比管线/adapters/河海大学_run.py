#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""河海大学(10294) 2026 复录比推算。
路线c: 校级拟录取名单PDF(122页,含学院/专业代码/专业名称/学习方式/备注,备注标推荐免试)
  + 各单位复试资格名单(院级页,26个单位,列=考生编号/姓名/报考专业代码/报考专业名称/各科成绩/备注,无学习方式)。
配对: 按考生编号配对; 学院名以拟录取名单为准(单位名→拟录取学院名 alias 取 admitted 众数)。
direction: 组内拟录取方向唯一则取之, 混合/纯复试组置''。
剔除: 拟录取备注含'推免/直博'不入库; 复试端备注含'免试'(立功表彰退役军人免试生)不计复试。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables, parse_any,
                      html_tables, aggregate, verify, emit_migration, out_json)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '河海大学')
SCHOOL, CODE, MIG_NO = '河海大学', '10294', 312  # 0310首轮缺陷/0311修续页/0312修地理学院编号换格+log崩溃

UNITS = [
    ('水文水资源学院', 'https://shxy.hhu.edu.cn/post/4823'),
    ('水利水电学院', 'https://sdxy.hhu.edu.cn/2026/0324/c5764a323858/page.htm'),
    ('港口海岸与近海工程学院', 'https://ghxy.hhu.edu.cn/2026/0324/c5654a323886/page.htm'),
    ('水灾害防御全国重点实验室', 'https://s.yicode.org.cn/5tx11pw'),
    ('土木与交通学院', 'https://ccte.hhu.edu.cn/2026/0324/c16151a323889/page.htm'),
    ('环境学院', 'https://hjxy.hhu.edu.cn/2026/0324/c9872a323890/page.htm'),
    ('电气与动力工程学院', 'https://ceee.hhu.edu.cn/2026/0324/c12558a323867/page.htm'),
    ('计算机与软件学院', 'https://cies.hhu.edu.cn/2026/0324/c4093a323846/page.htm'),
    ('力学与工程科学学院', 'https://cmes.hhu.edu.cn/2026/0324/c5960a323845/page.htm'),
    ('地球科学与工程学院', 'https://dxy.hhu.edu.cn/2026/0324/c6380a323900/page.htm'),
    ('农业科学与工程学院', 'https://ngy.hhu.edu.cn/2026/0324/c10411a323844/page.htm'),
    ('机电工程学院', 'https://jidian.hhu.edu.cn/2026/0324/c7501a323873/page.htm'),
    ('信息科学与工程学院', 'https://ise.hhu.edu.cn/2026/0324/c1432a323851/page.htm'),
    ('人工智能与自动化学院', 'https://ai.hhu.edu.cn/2026/0324/c15659a323887/page.htm'),
    ('新能源学院', 'https://xny.hhu.edu.cn/2026/0324/c17725a323870/page.htm'),
    ('材料科学与工程学院', 'https://mse.hhu.edu.cn/2026/0324/c17856a323922/page.htm'),
    ('海洋学院', 'https://hyxy.hhu.edu.cn/2026/0324/c8662a323892/page.htm'),
    ('地理与遥感学院', 'https://dlxy.hhu.edu.cn/2026/0324/c22517a323904/page.htm'),
    ('数学学院', 'https://math.hhu.edu.cn/2026/0324/c18392a323876/page.htm'),
    ('商学院', ['https://hhbs.hhu.edu.cn/2026/0324/c23086a323888/page.htm',
                'https://hhbs.hhu.edu.cn/2026/0324/c23086a323930/page.htm',
                'https://hhbs.hhu.edu.cn/2026/0324/c23086a323932/page.htm']),
    ('经济与金融学院', 'https://jjxy.hhu.edu.cn/2026/0324/c20380a323871/page.htm'),
    ('公共管理学院', ['https://ggy.hhu.edu.cn/_upload/article/files/b2/31/c5b004364af49334eab90a6e79ea/c3986bdf-7a33-4a25-8c5a-3f9e66a9513b.pdf',
                'https://ggy.hhu.edu.cn/_upload/article/files/b4/aa/153821c9456899cfce1655768642/0daad4f8-824f-456f-9910-8c133035cad2.pdf',
                'https://ggy.hhu.edu.cn/_upload/article/files/dd/fb/9f51a52141a885d07a010899cd01/61262730-7018-4dbf-89d2-7d9f3f219a43.pdf']),
    ('法学院', 'https://law.hhu.edu.cn/2026/0324/c6355a323861/page.htm'),
    ('马克思主义学院', 'https://mky.hhu.edu.cn/2026/0324/c6551a323849/page.htm'),
    ('外国语学院', 'https://wgyxy.hhu.edu.cn/2026/0324/c6684a323869/page.htm'),
    ('体育系', 'https://tyx.hhu.edu.cn/2026/0324/c6596a323885/page.htm'),
]

CAND = re.compile(r'(10294\d{10})')
CAND_ANY = re.compile(r'(1\d{14})')

def parse_fushi_table(t, unit, inherited=None):
    """复试资格名单表 → rows。列:考生编号/姓名/报考专业代码/报考专业名称/.../备注
    单元格内可能有换行/空格(考生编号被折行); 续页无表头时继承 inherited 列映射。"""
    hi = None
    for i, row in enumerate(t[:6]):
        j = re.sub(r'\s+', '', ''.join(row))
        if '考生编号' in j and '专业' in j:
            hi = i; break
    if hi is None:
        if inherited and t and CAND_ANY.search(re.sub(r'\s+', '', ''.join(t[0]))):
            ci = inherited; data = t
        else:
            return [], None
    else:
        header = [re.sub(r'\s+', '', c or '') for c in t[hi]]
        ci = {'cand': None, 'code': None, 'major': None, 'note': None}
        for k, h in enumerate(header):
            if ci['cand'] is None and ('考生编号' in h or '准考证' in h):
                ci['cand'] = k
            elif ci['code'] is None and '专业代码' in h:
                ci['code'] = k
            elif ci['major'] is None and '专业名称' in h:
                ci['major'] = k
            elif ci['note'] is None and h in ('备注', '说明'):
                ci['note'] = k
        data = t[hi + 1:]
    rows = []
    for r in data:
        if not any(r):
            continue
        cand = None
        for j, c in enumerate(r):
            cs = re.sub(r'\s+', '', c or '')
            m = CAND_ANY.search(cs)
            if m:
                cand = m.group(1); break
            # 考生编号末位被挤进下一格(如 14位编号 + '2罗磊')
            if re.fullmatch(r'1\d{13}', cs) and j + 1 < len(r):
                nc = (r[j + 1] or '').strip()
                if nc and nc[0].isdigit():
                    cand = cs + nc[0]; break
        if not cand:
            continue
        code = re.sub(r'\s+', '', r[ci['code']] or '') if ci['code'] is not None and ci['code'] < len(r) else ''
        major = re.sub(r'\s+', '', r[ci['major']] or '') if ci['major'] is not None and ci['major'] < len(r) else ''
        note = re.sub(r'\s+', '', r[ci['note']] or '') if ci['note'] is not None and ci['note'] < len(r) else ''
        if '免试' in note:
            continue
        rows.append({'college': unit, 'code': code, 'major': major, 'direction': '',
                     'cand': cand, 'kind': '复试', 'note': note})
    return rows, ci

stats, problems = {}, []

# ---- 1. 校级拟录取名单 ----
luqu_map = {}   # cand -> (college, code, major, direction)
n_tuimian = 0
tabs = parse_pdf_tables(os.path.join(RAW, '校级拟录取名单.pdf'))
n_pg = max(p for p, _ in tabs) + 1 if tabs else 0
inherited = None
for pno, t in tabs:
    if t and '考生编号' in ''.join(t[0]):
        header = t[0]; data = t[1:]
        inherited = header
    else:
        header = inherited; data = t
    if header is None:
        continue
    for r in data:
        if len(r) < 7:
            continue
        cand = (r[0] or '').strip()
        if not CAND_ANY.fullmatch(cand):
            continue
        note = (r[7] or '').strip() if len(r) > 7 else ''
        if '推免' in note or '直博' in note:
            n_tuimian += 1
            continue
        luqu_map[cand] = ((r[2] or '').strip(), (r[3] or '').strip(),
                          re.sub(r'\s+', '', (r[4] or '')), (r[6] or '').strip())
print(f'拟录取(统考口径,剔除推免{n_tuimian}人): {len(luqu_map)} 人, 页数 {n_pg}')

# 届次鉴定
bad = [c for c in luqu_map if c[5] != '6']
if bad:
    problems.append(f'拟录取名单含非2026届编号{len(bad)}个: {bad[:5]}')
print('拟录取届次鉴定非2026:', len(bad))

# ---- 2. 各单位复试名单 ----
def norm_urls(u):
    return [u] if isinstance(u, str) else list(u)

fs_rows = []
for unit, urls in UNITS:
    got, ci = [], None
    for ui, url in enumerate(norm_urls(urls)):
        if url.lower().split('?')[0].endswith(('.pdf', '.xlsx')):
            # 直链附件
            fn = f'复试_{unit}_直链{ui}' + os.path.splitext(url.split('?')[0])[1]
            local_a = os.path.join(RAW, fn)
            try:
                if not os.path.exists(local_a):
                    save_raw(SCHOOL, fn, fetch(url))
                for t in parse_any(local_a):
                    rows, ci2 = parse_fushi_table(t, unit, inherited=ci)
                    if ci2:
                        ci = ci2
                    got.extend(rows)
            except Exception as e:
                problems.append(f'{unit} 直链附件抓取失败({url[:80]}): {e}')
            continue
        fn = f'复试_{unit}.html' if ui == 0 else f'复试_{unit}_{ui}.html'
        local = os.path.join(RAW, fn)
        try:
            if not os.path.exists(local):
                save_raw(SCHOOL, fn, fetch(url))
            html = open(local, encoding='utf-8', errors='ignore').read()
        except Exception as e:
            # 撤页(410/404) → 试 Wayback Machine
            try:
                wb = fetch(f'https://web.archive.org/web/2026id_/{url}', timeout=60)
                save_raw(SCHOOL, fn, wb)
                html = wb.decode('utf-8', 'ignore')
                problems.append(f'{unit} 原页已撤({e})，用Wayback存档: {url}')
            except Exception as e2:
                stats[f'{unit}#{ui}'] = f'fetch FAIL: {e}'
                problems.append(f'{unit} 复试名单页抓取失败({url}): {e}; Wayback也失败: {e2}')
                continue
        tables = [t for t in html_tables(html) if t]
        for t in tables:
            rows, ci2 = parse_fushi_table(t, unit, inherited=ci)
            if ci2:
                ci = ci2
            got.extend(rows)
        # 附件(pdf/xlsx 或 __local 直链)
        links = re.findall(r'(?:href|src)="([^"]+\.(?:pdf|xlsx?)(?:\?[^"]*)?)"', html, re.I)
        links += re.findall(r'(?:href|src)="([^"]*__local/[^"]*)"', html, re.I)
        from urllib.parse import urlparse
        import zlib, glob as _g
        host = urlparse(url)
        seen_lk = set()
        for lk in links:
            if lk in seen_lk:
                continue
            seen_lk.add(lk)
            if lk.startswith('/'):
                lk = f'{host.scheme}://{host.netloc}{lk}'
            elif not lk.startswith('http'):
                lk = url.rsplit('/', 1)[0] + '/' + lk
            crc = zlib.crc32(lk.encode()) & 0xffffffff
            hit = _g.glob(os.path.join(RAW, f'复试_att_{crc:08x}.*'))
            if hit:
                local_a = hit[0]
            else:
                # 兼容首轮旧命名 复试_{unit}_0.pdf
                old = os.path.join(RAW, f'复试_{unit}_0.pdf')
                if os.path.exists(old) and len(seen_lk) == 1:
                    local_a = old
                else:
                    try:
                        data = fetch(lk, referer=url)
                    except Exception as e:
                        print(f'  {unit} attach FAIL {lk[:80]}: {e}'); continue
                    ext = '.pdf' if data[:4] == b'%PDF' else ('.xlsx' if data[:2] == b'PK' else None)
                    if not ext:
                        continue
                    local_a = os.path.join(RAW, f'复试_att_{crc:08x}{ext}')
                    save_raw(SCHOOL, f'复试_att_{crc:08x}{ext}', data)
            for t in parse_any(local_a):
                rows, ci2 = parse_fushi_table(t, unit, inherited=ci)
                if ci2:
                    ci = ci2
                got.extend(rows)
    stats[unit] = len(got)
    print(f'{unit}: 复试 {len(got)}')
    fs_rows.extend(got)

bad2 = [r['cand'] for r in fs_rows if r['cand'][5] != '6']
if bad2:
    problems.append(f'复试名单含非2026届编号{len(bad2)}个: {bad2[:5]}')
print('复试届次鉴定非2026:', len(bad2), '复试总:', len(fs_rows))

# ---- 3. 学院名 alias + 配对 ----
from collections import Counter, defaultdict
unit2college = {}
by_unit = defaultdict(list)
for r in fs_rows:
    by_unit[r['college']].append(r)
for unit, rs in by_unit.items():
    cc = Counter(luqu_map[r['cand']][0] for r in rs if r['cand'] in luqu_map)
    if cc:
        unit2college[unit] = cc.most_common(1)[0][0]
print('alias:', json.dumps(unit2college, ensure_ascii=False))

rows = []
for r in fs_rows:
    if r['cand'] in luqu_map:
        col, code, major, dire = luqu_map[r['cand']]
        r2 = dict(r); r2['college'] = col
        if not r2['code']: r2['code'] = code
        if not r2['major']: r2['major'] = major
    else:
        r2 = dict(r); r2['college'] = unit2college.get(r['college'], r['college'])
    rows.append(r2)
for cand, (col, code, major, dire) in luqu_map.items():
    rows.append({'college': col, 'code': code, 'major': major, 'direction': dire,
                 'cand': cand, 'kind': '拟录取', 'note': ''})

# ---- 4. direction 回填(组内拟录取方向唯一则取) ----
gdir = defaultdict(set)
for cand, (col, code, major, dire) in luqu_map.items():
    gdir[(col, code, major)].add(dire or '全日制')
for r in rows:
    ds = gdir.get((r['college'], r['code'], r['major']))
    r['direction'] = next(iter(ds)) if ds and len(ds) == 1 else ('' if not ds else '全日制非全混合')

agg = aggregate(rows, CODE)
# 红线: 统考录取>复试 → 剔除该组
drop = []
for k, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if a['fushi'] > 0 and tongkao > a['fushi']:
        drop.append(k)
for k in drop:
    problems.append(f'剔除组{tongkao and k}: 统考录取{agg[k]["luqu"]-agg[k]["luqu_tiaoji"]}>复试{agg[k]["fushi"]}(复试端不全)')
    del agg[k]

problems0, report = verify(agg, SCHOOL)
for ln in report: print(ln)
problems = problems0 + problems

path, n = emit_migration(SCHOOL, CODE, agg, {
    'site': 'gs.hhu.edu.cn', 'label': '河海大学2026年硕士研究生拟录取名单公示+各单位复试资格名单',
    'article_url': 'https://gs.hhu.edu.cn/2026/0509/c3624a326366/page.htm',
    'title': '河海大学2026年硕士研究生拟录取名单公示',
    'file': '复录比管线/原始件/河海大学/'}, MIG_NO,
    scope_extra='校级拟录取PDF(剔除备注推免)+26个单位复试资格名单按考生编号配对;调剂按编号前5位!=10294剔除;复试端无学习方式列,方向按组内拟录取回填')
print('migration:', path, n, 'rows')
out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report, 'rows': n,
                  'agg': {str(k): {kk: (list(vv) if isinstance(vv, set) else vv) for kk, vv in v.items()} for k, v in agg.items()}})
flat_urls = [u for _, uu in UNITS for u in (uu if isinstance(uu, list) else [uu])]
log_source(SCHOOL, [f'[run] 复试单位{len(UNITS)}个 -> {n} rows, mig {MIG_NO:04d}'] + flat_urls + problems)
print('problems:', json.dumps(problems, ensure_ascii=False, indent=1))
