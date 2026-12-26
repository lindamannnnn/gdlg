# -*- coding: utf-8 -*-
"""江苏大学 2026 复录比推算（路线c: 中央拟录取PDF + 各学院一志愿复试资格名单 配对）
复试端: yz.ujs.edu.cn/info/1012/8277.htm 汇总页 → 37个学院一志愿具有复试资格名单页
        (附件PDF/xls或页面内嵌表,格式各异,统一按表头识别 考生编号/专业代码 列)。
录取端: yz.ujs.edu.cn/info/1012/8507.htm 附件 全校全国统考拟录取名单.pdf
        (院系所名称/考生编号/专业代码/专业名称/学习方式,143页)。
口径: 复录比=复试人数÷统考录取;调剂按考生编号前5位!=10299剔除;
      学院标签页分全日制/非全日制的按方向配对,混合页方向并空。
"""
import sys, os, re, hashlib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, parse_xlsx_rows,
                      html_tables, aggregate, verify, emit_migration,
                      out_json, log_source)

SCHOOL = '江苏大学'
CODE = '10299'
MIG_NO = 73
HUB = 'https://yz.ujs.edu.cn/info/1012/8277.htm'
ADMIT_PAGE = 'https://yz.ujs.edu.cn/info/1012/8507.htm'
CAND = re.compile(r'\b(\d{15})\b')
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)


def cache(url, ext=''):
    h = hashlib.md5(url.encode()).hexdigest()[:8]
    fn = re.sub(r'[^\w.-]', '_', url.split('/')[-1])[:30] + '_' + h + ext
    p = os.path.join(RAW, fn)
    if not os.path.exists(p):
        d = fetch(url)
        if not ext:
            if d[:4] == b'%PDF':
                p += '.pdf'
            elif d[:2] == b'PK':
                p += '.xlsx'
            elif d[:8].startswith(b'\xd0\xcf\x11\xe0'):
                p += '.xls'
            else:
                p += '.html'
        save_raw(SCHOOL, os.path.basename(p), d)
    return p


def hub_links():
    h = open(os.path.join(RAW, 'yz_8277_page.html'), encoding='utf-8',
             errors='ignore').read()
    out = []
    for m in re.finditer(r'<a[^>]+href="(https://[^"]*ujs\.edu\.cn/info/[^"]+)"[^>]*>(.*?)</a>', h, re.S):
        u = m.group(1)
        t = re.sub(r'<[^>]+>', '', m.group(2))
        t = re.sub(r'\s+', '', t)
        out.append((u, t))
    # 合并 (全日制 + /非全日制) 标签
    merged = []
    i = 0
    while i < len(out):
        u, t = out[i]
        college = re.sub(r'^\d{3}', '', t).lstrip('/')
        if '（' in college:
            college = college[:college.index('（')]
        direction = ''
        if t.startswith('/非全日制'):
            # 属于上一个学院
            if merged and merged[-1][0] != u:
                prev_u, prev_c, _ = merged[-1]
                merged[-1] = (prev_u, prev_c, '')  # 同页含两类 → 混合
                if u != prev_u:
                    merged.append((u, prev_c, '非全日制'))
            i += 1
            continue
        if '（全日制/非全日制）' in t or '（全日制/非全日制' in t:
            direction = ''
        elif '（全日制' in t:
            # 看下一个是否同URL的/非全日制
            if i + 1 < len(out) and out[i + 1][0] == u and out[i + 1][1].startswith('/非全日制'):
                direction = ''
                i += 1
            else:
                direction = '全日制'
        merged.append((u, college, direction))
        i += 1
    # 去重(同url同方向)
    seen, res = set(), []
    for u, c, d in merged:
        k = (u, d)
        if k not in seen:
            seen.add(k)
            res.append((u, c, d))
    return res


def tables_of(path):
    low = path.lower()
    if low.endswith('.pdf'):
        return [t for _, t in parse_pdf_tables(path)]
    if low.endswith(('.xlsx', '.xlsm')):
        try:
            rows = parse_xlsx_rows(path)
        except Exception as e:
            print(f'  [xlsx损坏跳过] {os.path.basename(path)}: {e}')
            return []
        return [rows] if rows else []
    if low.endswith('.xls'):
        import xlrd
        try:
            wb = xlrd.open_workbook(path)
        except Exception as e:
            print(f'  [xls损坏跳过] {os.path.basename(path)}: {e}')
            return []
        out = []
        for sn in wb.sheet_names():
            sh = wb.sheet_by_name(sn)
            rows = []
            for i in range(sh.nrows):
                rr = []
                for j in range(sh.ncols):
                    v = sh.cell_value(i, j)
                    rr.append(str(int(v)) if isinstance(v, float) and v == int(v) else str(v).strip())
                if any(rr):
                    rows.append(rr)
            if rows:
                out.append(rows)
        return out
    if low.endswith('.html'):
        return html_tables(open(path, encoding='utf-8', errors='ignore').read())
    return []


def parse_fushi_tables(tables, college, direction):
    rows = []
    last_header = None  # 跨页续页继承表头
    for t in tables:
        hi = None
        for i, r in enumerate(t[:8]):
            if any('考生编号' in (c or '') for c in r):
                hi = i
                break
        if hi is None:
            if last_header is None or not t or not CAND.search(' '.join(' '.join(x or '' for x in r) for r in t[:3])):
                continue
            header = last_header
            data_start = 0
        else:
            header = [re.sub(r'\s+', '', c or '') for c in t[hi]]
            last_header = header
            data_start = hi + 1

        def col(*kws):
            for j, hh in enumerate(header):
                if any(k in hh for k in kws):
                    return j
            return None
        c_cand = col('考生编号', '准考证')
        c_code = col('专业代码')
        c_maj = col('专业名称', '报考专业', '专业')
        c_mode = col('学习方式', '学习形式')
        c_note = col('备注')
        if c_cand is None:
            continue
        for r in t[data_start:]:
            r = list(r) + [''] * (len(header) - len(r))
            m = CAND.search(r[c_cand] or '') or CAND.search(' '.join(r))
            if not m:
                continue
            cand = m.group(1)
            code = re.sub(r'\s+', '', r[c_code] or '') if c_code is not None else ''
            if code and not re.fullmatch(r'\d{5}[0-9A-Z]\d?', code):
                code = ''
            note = re.sub(r'\s+', '', r[c_note] or '') if c_note is not None else ''
            if any(k in note for k in ('放弃', '未参加', '缺考')):
                continue
            mode = re.sub(r'\s+', '', r[c_mode] or '') if c_mode is not None else ''
            d2 = direction or ('非全日制' if '非全' in mode else ('全日制' if '全' in mode else ''))
            rows.append({'college': college, 'code': code, 'major': '',
                         'direction': d2, 'cand': cand, 'kind': '复试',
                         'note': '', 'name': ''})
    return rows


def main():
    all_rows, stats, problems = [], {}, []

    # ---- 复试端: 学院名单页 ----
    links = hub_links()
    print('hub links:', len(links))
    # URL → 规范学院名（hub 文本标签残缺时兜底）
    URL_COLLEGE = {
        'info/1054/36394': '财经学院',
        'info/1011/2782': '管理学院',
        'info/1010/6972': '管理学院',
        'info/1041/2721': '管理学院',
    }
    for u, college, direction in links:
        for frag, cn in URL_COLLEGE.items():
            if frag in u and college != cn:
                college = cn
        try:
            p = cache(u)
        except Exception as e:
            problems.append(f'复试页下载失败 {college} {u}: {e}')
            continue
        tabs = tables_of(p)
        rows = parse_fushi_tables(tabs, college, direction)
        # 附件（含 vsb_pdf 内嵌 PDF：URL 出现在 JS 变量里，不在 href/src）
        if p.endswith('.html'):
            h = open(p, encoding='utf-8', errors='ignore').read()
            host = u.split('/')[2]
            att = set()
            for m in re.finditer(r'(?:href|src)="([^"]*(?:download\.jsp[^"]*|__local/[^"]+\.(?:pdf|xlsx?|xls)))"', h, re.I):
                lk = m.group(1)
                if lk.startswith('/'):
                    lk = f'https://{host}{lk}'
                att.add(lk)
            for m in re.finditer(r'["\'](/__local/[0-9A-Za-z/._-]+?\.(?:pdf|xlsx?|xls))["\']', h, re.I):
                att.add(f'https://{host}{m.group(1)}')
            for lk in att:
                try:
                    ap = cache(lk)
                except Exception:
                    continue
                rows += parse_fushi_tables(tables_of(ap), college, direction)
        stats[f'fushi:{college}{direction}'] = len(rows)
        all_rows.extend(rows)
        print(f'  fushi {college}({direction or "混合"}): {len(rows)}')

    # ---- 搜索引擎枚举恢复的 __local 附件（原公示页已下架/软404）----
    # (url, 学院名, 方向) 学院名须与 admit_all 院系所一致；方向''时按文件内学习方式列
    EXTRA = [
        ('https://sme.ujs.edu.cn/__local/F/3B/F9/A8E1855B87C956319F84175625C_98EF6940_149EE.pdf', '机械工程学院', '非全日制'),
        ('https://sepe.ujs.edu.cn/__local/5/2C/C2/A38F2D129B420783C6579BAF1DC_91795ACC_13D07.pdf', '能源与动力工程学院', '全日制'),
        ('https://eie.ujs.edu.cn/__local/8/AB/C2/3517DC1BC3F9643517A1FBE6592_6A2326F5_611B1.pdf', '电气信息工程学院', '全日制'),
        ('https://spswxy.ujs.edu.cn/__local/8/B4/2F/48874036E884DF3C914262A9AFE_99BC765E_35819.pdf', '食品与生物工程学院', '全日制'),
        ('https://mem.ujs.edu.cn/__local/2/EA/EC/7175126C031D72744B217966E85_56EC994F_216E4.pdf', '管理学院', ''),
        ('https://mba.ujs.edu.cn/__local/8/02/03/0BE1CA7B5B180D95AE560794BF8_F9829F93_1DEA9.pdf', '管理学院', ''),
        ('https://cm.ujs.edu.cn/__local/D/47/20/49A09AFFE0D654133F63D51F468_3AC656B8_17DE6.pdf', '土木工程与力学学院', '全日制'),
    ]
    for url, college, direction in EXTRA:
        try:
            p = cache(url)
        except Exception as e:
            problems.append(f'枚举附件下载失败 {college} {url}: {e}')
            continue
        rows = parse_fushi_tables(tables_of(p), college, direction)
        # 年份校验: 同名附件可能是往年名单(102993=2023/102995=2025),>50%非102996则弃用
        ok = sum(1 for r in rows if r['cand'].startswith('102996'))
        if rows and ok * 2 < len(rows):
            problems.append(f'枚举附件疑为往年名单(102996占比{ok}/{len(rows)}),已弃用 {college} {url}')
            continue
        if not rows:
            problems.append(f'枚举附件未解析出行(可能考生编号打码) {college} {url}')
            continue
        stats[f'fushi:{college}{direction}(枚举)'] = len(rows)
        all_rows.extend(rows)
        print(f'  fushi-extra {college}({direction or "混合"}): {len(rows)}')

    # ---- 录取端: 全校拟录取 PDF ----
    ap = os.path.join(RAW, 'admit_all.pdf')
    if not os.path.exists(ap):
        h = open(os.path.join(RAW, 'yz_8507_page.html'), encoding='utf-8',
                 errors='ignore').read()
        m = re.search(r'href="(/system/_content/download\.jsp[^"]+)"', h)
        save_raw(SCHOOL, 'admit_all.pdf',
                 fetch('https://yz.ujs.edu.cn' + m.group(1)))
    n_ad = 0
    last_header = None  # 跨页续页继承表头
    for _, t in parse_pdf_tables(ap):
        hi = None
        for i, r in enumerate(t[:3]):
            if any('考生编号' in (c or '') for c in r):
                hi = i
                break
        if hi is None:
            if last_header is None or not t or not CAND.search(' '.join(' '.join(x or '' for x in r) for r in t[:3])):
                continue
            header = last_header
            data_start = 0
        else:
            header = [re.sub(r'\s+', '', c or '') for c in t[hi]]
            last_header = header
            data_start = hi + 1

        def col(*kws):
            for j, hh in enumerate(header):
                if any(k in hh for k in kws):
                    return j
            return None
        c_col, c_cand = col('院系所'), col('考生编号')
        c_code, c_maj, c_mode = col('专业代码'), col('专业名称'), col('学习方式')
        for r in t[data_start:]:
            r = list(r) + [''] * (len(header) - len(r))
            m = CAND.search(r[c_cand] or '') if c_cand is not None else None
            if not m:
                continue
            mode = re.sub(r'\s+', '', r[c_mode] or '') if c_mode is not None else ''
            all_rows.append({
                'college': re.sub(r'\s+', '', r[c_col] or ''),
                'code': re.sub(r'\s+', '', r[c_code] or '') if c_code is not None else '',
                'major': re.sub(r'\s+', '', r[c_maj] or '') if c_maj is not None else '',
                'direction': '非全日制' if '非全' in mode else '全日制',
                'cand': m.group(1), 'kind': '拟录取', 'note': '', 'name': ''})
            n_ad += 1
    stats['admit_all'] = n_ad
    print('admit rows:', n_ad)

    # ---- 学院名对齐: fushi 标签 → admit 院系所名称 ----
    ad_colleges = {r['college'] for r in all_rows if r['kind'] == '拟录取'}
    fs_colleges = {r['college'] for r in all_rows if r['kind'] == '复试'}
    unmatched_fs = sorted(c for c in fs_colleges if c not in ad_colleges)
    if unmatched_fs:
        problems.append(f'复试端学院名在拟录取名单中不存在(该学院行将被孤立): {unmatched_fs}')
    # 复试行 major 为空 → 用录取端同学院同代码的专业名回填;再聚合
    maj_map = {}
    for r in all_rows:
        if r['kind'] == '拟录取' and r['code'] and r['major']:
            maj_map.setdefault((r['college'], r['code']), r['major'])
    for r in all_rows:
        if not r['major']:
            r['major'] = maj_map.get((r['college'], r['code']), '')

    agg = aggregate(all_rows, CODE)
    # 复试端无专业代码的学院 → 学院级合并录取端
    fs_has_code = {}
    for r in all_rows:
        if r['kind'] == '复试':
            fs_has_code.setdefault(r['college'], set()).add(r['code'])
    for c, codes in fs_has_code.items():
        if codes == {''}:
            keys = [k for k in list(agg) if k[0] == c and k[1] != '']
            if not keys:
                continue
            target = agg.setdefault((c, '', '', ''), {'fushi': 0, 'luqu': 0,
                                                      'luqu_tiaoji': 0, 'luqu_unknown_id': 0,
                                                      'names': set()})
            for k in keys:
                a = agg.pop(k)
                for f in ('fushi', 'luqu', 'luqu_tiaoji', 'luqu_unknown_id'):
                    target[f] += a[f]
            problems.append(f'{c}: 复试名单无专业代码列,学院级合并')

    problems0, report = verify(agg, SCHOOL)
    problems = problems0 + problems
    bad = [k for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']]
    for k in bad:
        problems.append(f'录取>复试(复试端缺失,剔组) {k} 复试{agg[k]["fushi"]}/录取{agg[k]["luqu"]}')
        del agg[k]
    scope = ('复试端=研招网8277汇总页37个学院一志愿具有复试资格名单(附件PDF/xls或内嵌表);'
             '录取端=全校统考拟录取名单PDF(8507,院系所/专业代码/学习方式);'
             '调剂按考生编号前5位!=10299剔除;学院页分全日制/非全日制的按方向配对,混合页方向并空;'
             '农业工程学院复试页404缺失。')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yz.ujs.edu.cn',
        'label': '江苏大学2026年各学院一志愿复试资格名单+全国统考拟录取名单',
        'article_url': HUB,
        'title': '江苏大学2026年硕士研究生各学院一志愿具有复试资格名单/全国统考拟录取名单公示',
        'file': f'复录比管线/原始件/{SCHOOL}/',
    }, MIG_NO, scope_extra=scope)
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG_NO, 'rows': n})
    log_source(SCHOOL, [
        f'{HUB} | 各学院一志愿具有复试资格名单汇总页 | {len(links)}个学院页',
        f'{ADMIT_PAGE} | 全国统考拟录取名单公示 | admit_all.pdf {n_ad}行',
    ])


if __name__ == '__main__':
    main()
