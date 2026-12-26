#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""浙江师范大学 2026 复录比推算 adapter（路线 c/B 类：学院子站 一志愿复试名单 + 拟录取名单，MIG_NO=75）。

复试端：研招网 yzw.zjnu.edu.cn 2026/0326/c4966a549846《各学院复试录取实施细则汇总》
        给出的各学院一志愿复试名单页（page.htm 内嵌表格）。
录取端：各学院子站栏目列表页自动发现「2026…拟录取」文章（排除调剂/推免），
        内嵌表格或 _upload 附件(pdf/xlsx)。
全校拟录取公示页(2026/0423/c4966a552418)内容已随公示结束清空，不可用；
学校无官方报名录取统计（route d 不适用）。
口径：一志愿名单考生编号 10345 前缀；名单含递补拟录取（属统考录取）。
"""
import os, re, sys, hashlib
from urllib.parse import urljoin

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pipeline
from pipeline import fetch, save_raw, log_source, html_tables, parse_pdf_tables, \
    parse_xlsx_rows, aggregate, verify, emit_migration, out_json

SCHOOL = '浙江师范大学'
CODE = '10345'
MIG_NO = 75

RAW = os.path.join(pipeline.RAW_DIR, SCHOOL)
os.makedirs(RAW, exist_ok=True)

# (subsite_base, 复试名单页 list) —— 来自 yzw 汇总页 549846
FUSHI = {
    '化学与材料科学学院': ('https://hcxy.zjnu.edu.cn', ['https://hcxy.zjnu.edu.cn/2026/0328/c16635a550013/page.htm']),
    '生命科学学院': ('https://smxy.zjnu.edu.cn', ['https://smxy.zjnu.edu.cn/2026/0328/c17166a550040/page.htm']),
    '非洲研究院': ('https://ias.zjnu.edu.cn', ['https://ias.zjnu.edu.cn/2026/0327/c6142a549979/page.htm']),
    '法学院': ('https://fxy.zjnu.edu.cn', ['https://fxy.zjnu.edu.cn/2026/0328/c6293a550064/page.htm']),
    '工学院': ('https://gxy.zjnu.edu.cn', ['https://gxy.zjnu.edu.cn/2026/0328/c3804a550020/page.htm']),
    '经济与管理学院': ('https://mba.zjnu.edu.cn', ['https://mba.zjnu.edu.cn/2026/0328/c5670a550025/page.htm']),
    '堪萨斯大学联合教育学院': ('https://kansas.zjnu.edu.cn', ['https://kansas.zjnu.edu.cn/2026/0328/c18263a550085/page.htm']),
    '外国语学院': ('https://flc.zjnu.edu.cn', ['https://flc.zjnu.edu.cn/2026/0328/c18547a550005/page.htm']),
    '心理学院': ('https://xlxy.zjnu.edu.cn', ['https://xlxy.zjnu.edu.cn/2026/0328/c16468a550011/page.htm']),
    'MPA教育中心': ('https://mpa.zjnu.edu.cn', ['https://mpa.zjnu.edu.cn/2026/0328/c10158a550069/page.htm']),
    '国际文化与社会发展学院': ('https://gjxy.zjnu.edu.cn', ['https://gjxy.zjnu.edu.cn/2026/0328/c4648a550022/page.htm']),
    '数学科学学院': ('https://sxxy.zjnu.edu.cn', ['https://sxxy.zjnu.edu.cn/2026/0328/c16670a550004/page.htm']),
    '物理与电子信息工程学院': ('https://wdxy.zjnu.edu.cn', ['https://wdxy.zjnu.edu.cn/2026/0328/c11647a550039/page.htm']),
    '计算机科学与技术学院': ('https://cs.zjnu.edu.cn', ['https://cs.zjnu.edu.cn/2026/0328/c16776a550075/page.htm']),
    '汉语国际教育学院': ('https://hys.zjnu.edu.cn', ['https://hys.zjnu.edu.cn/2026/0328/c6645a550050/page.htm']),
    '艺术学院': ('https://music.zjnu.edu.cn', ['https://music.zjnu.edu.cn/2026/0328/c13806a550060/page.htm']),
    '马克思主义学院': ('https://my.zjnu.edu.cn', [
        'https://my.zjnu.edu.cn/2026/0328/c3936a550030/page.htm',
        'https://my.zjnu.edu.cn/2026/0328/c3936a550029/page.htm']),
    '地理与环境科学学院': ('https://di.zjnu.edu.cn', ['https://di.zjnu.edu.cn/2026/0328/c9402a550074/page.htm']),
    '体育与健康科学学院': ('https://tyxy.zjnu.edu.cn', ['https://tyxy.zjnu.edu.cn/2026/0328/c1038a550072/page.htm']),
    '教育学院': ('https://jky.zjnu.edu.cn', ['https://jky.zjnu.edu.cn/2026/0328/c4104a550053/page.htm']),
    '设计与创意学院': ('https://dlhj.zjnu.edu.cn', ['https://dlhj.zjnu.edu.cn/2026/0328/c6922a550061/page.htm']),
    '双龙学者学院': ('https://slyx.zjnu.edu.cn', ['https://slyx.zjnu.edu.cn/2026/0328/c18361a550077/page.htm']),
    '商学院': ('https://sxy.zjnu.edu.cn', ['https://sxy.zjnu.edu.cn/2026/0328/c6067a550032/page.htm']),
    '人文学院': ('https://rw.zjnu.edu.cn', ['https://rw.zjnu.edu.cn/2026/0328/c2017a550082/page.htm']),
}

CAND = re.compile(r'^\d{14,15}$')

# 搜索引擎确认的存活一志愿拟录取页（栏目爬虫发现失败时兜底）
ADMIT_EXTRA = {
    '外国语学院': ['https://flc.zjnu.edu.cn/2026/0401/c19549a550406/page.htm'],
    '人文学院': ['https://rw.zjnu.edu.cn/2026/0402/c2017a550560/page.htm'],
    '马克思主义学院': ['https://my.zjnu.edu.cn/2026/0331/c3936a550342/page.htm'],
    '化学与材料科学学院': ['https://hcxy.zjnu.edu.cn/_upload/article/files/d9/14/2f28d03e4ae897097e2428a4e109/7054f29a-f67e-4a78-8406-03cb5729c8af.pdf'],
}


def cache_get(url, binary=False):
    fn = hashlib.md5(url.encode()).hexdigest()[:16] + ('.bin' if binary else '.html')
    p = os.path.join(RAW, fn)
    if os.path.exists(p):
        return open(p, 'rb').read()
    data = fetch(url)
    open(p, 'wb').write(data)
    return data


def norm_major(s):
    s = (s or '').replace(' ', '').replace('\u3000', '')
    s = re.sub(r'^\d{5,6}', '', s)
    s = re.sub(r'[（(][^）)]*(?:方向|全日制|专项|计划)[^）)]*[）)]', '', s)
    s = s.replace('全日制', '').replace('非全日制', '')
    s = s.replace('不区分研究方向', '')
    s = re.sub(r'(学术型|专业型|专业学位)$', '', s)
    return s.strip('（）() -—')


def norm_dir(s):
    s = s or ''
    if '非全日制' in s:
        return '非全日制'
    if '全日制' in s:
        return '全日制'
    return ''


def rows_from_tables(tables, college, kind, problems, tag):
    """通用名单表解析 → 标准行。kind='复试' 全收；'拟录取' 有录取标记列时只收拟录取行。"""
    out = []
    for tab in tables:
        hdr_i, hdr = None, None
        for i, r in enumerate(tab[:6]):
            j = ''.join(r)
            if ('准考证号' in j or '考生编号' in j) and '姓名' in j:
                hdr_i, hdr = i, [c.replace('\n', '') for c in r]
                break
        if hdr is None:
            continue
        col = {}
        for j, h in enumerate(hdr):
            if '准考证号' in h or '考生编号' in h:
                col['cand'] = j
            elif h == '姓名' or '姓名' == h.replace('考生', ''):
                col['name'] = j
            elif '专业代码' in h or h == '代码':
                col['code'] = j
            elif '专业' in h and '成绩' not in h and not re.fullmatch(r'专业\s*\d', h):
                col.setdefault('major', j)
            elif '学习方式' in h or '培养方式' in h:
                col['direction'] = j
            elif '录取' in h or '备注' in h:
                col['note'] = j
        if 'cand' not in col or 'name' not in col:
            continue
        n0 = len(out)
        for r in tab[hdr_i + 1:]:
            def cell(k):
                j = col.get(k)
                return (r[j] or '').replace('\n', '').strip() if j is not None and j < len(r) else ''
            cand = cell('cand').replace(' ', '')
            name = cell('name')
            if not CAND.match(cand) or not name or name == '姓名':
                continue
            note = cell('note')
            rowtxt = ''.join(r)
            if kind == '拟录取' and note and ('拟录取' not in note):
                continue  # 递补待定/不录取行
            if kind == '复试' and re.search(r'放弃|缺考|未参加', note):
                continue
            major_raw = cell('major')
            out.append({
                'college': college,
                'code': re.sub(r'\D', '', cell('code'))[:6],
                'major_raw': major_raw or rowtxt,
                'major': norm_major(major_raw or rowtxt),
                'direction': norm_dir(cell('direction') or major_raw or rowtxt),
                'cand': cand, 'name': name,
                'kind': kind, 'note': note,
            })
        if len(out) == n0 and len(tab) > 4:
            pass
    return out


def rows_from_page(url, college, kind, problems):
    """page.htm → 内嵌表格行；若页面主要是 _upload 附件则解析附件。"""
    try:
        raw = cache_get(url)
    except Exception as e:
        problems.append(f'页面下载失败 {college} {kind} {url}: {e}')
        return []
    if raw[:4] == b'%PDF' or raw[:2] == b'PK':  # 直链附件
        ext = '.pdf' if raw[:4] == b'%PDF' else '.xlsx'
        fn = hashlib.md5(url.encode()).hexdigest()[:16] + ext
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            open(p, 'wb').write(raw)
        if ext == '.pdf':
            rows = rows_from_tables([t for _, t in parse_pdf_tables(p)], college, kind, problems, url)
        else:
            try:
                rows = rows_from_tables([parse_xlsx_rows(p)], college, kind, problems, url)
            except Exception as e:
                problems.append(f'附件解析失败 {college} {kind} {url}: {e}')
                rows = []
        if not rows:
            problems.append(f'0行 {college} {kind} {url}')
        return rows
    html = raw.decode('utf-8', 'ignore')
    tabs = html_tables(html)
    rows = rows_from_tables(tabs, college, kind, problems, url)
    if rows:
        return rows
    # 找附件
    atts = re.findall(r'href="([^"]*?_upload/article/files/[^"]+?\.(?:pdf|xlsx|xls))"', html, re.I)
    atts += re.findall(r'href="([^"]*?/system/_content/download\.jsp\?[^"]+)"', html, re.I)
    for a in atts[:3]:
        au = urljoin(url, a.replace('&amp;', '&'))
        try:
            data = cache_get(au, binary=True)
        except Exception as e:
            problems.append(f'附件下载失败 {college} {kind} {au}: {e}')
            continue
        ext = '.pdf' if data[:4] == b'%PDF' else ('.xlsx' if data[:2] == b'PK' else '.xls')
        fn = hashlib.md5(au.encode()).hexdigest()[:16] + ext
        p = os.path.join(RAW, fn)
        if not os.path.exists(p):
            open(p, 'wb').write(data)
        if ext == '.pdf':
            rows = rows_from_tables([t for _, t in parse_pdf_tables(p)], college, kind, problems, au)
        else:
            try:
                grid = parse_xlsx_rows(p)
                rows = rows_from_tables([grid], college, kind, problems, au)
            except Exception as e:
                problems.append(f'附件解析失败 {college} {kind} {au}: {e}')
                rows = []
        if rows:
            return rows
    if not rows:
        problems.append(f'0行 {college} {kind} {url}')
    return rows


def find_admit_pages(base, college, problems):
    """学院子站栏目列表页发现 2026 一志愿拟录取文章。"""
    try:
        home = cache_get(base + '/').decode('utf-8', 'ignore')
    except Exception as e:
        problems.append(f'子站首页失败 {college} {base}: {e}')
        return []
    cols = set()
    for _full, h, t in re.findall(r'href="((?:https?://[^/"\']*)?(/[a-zA-Z0-9_]+/list\.htm))"[^>]*>(.*?)</a>', home, re.S):
        t = re.sub(r'<[^>]+>', '', t)
        if re.search(r'通知|公告|招生|研究生|新闻|动态|硕士', t):
            cols.add(h)
    cols = sorted(cols)[:8]
    found = []
    for c in cols:
        stem = c[:-len('/list.htm')]
        pages = [f'{base}{c}'] + [f'{base}{stem}/list{i}.htm' for i in range(2, 6)]
        for page in pages:
            try:
                lst = cache_get(page).decode('utf-8', 'ignore')
            except Exception:
                break
            for m in re.finditer(r'<a\s+([^>]*?href="[^"]*?/2026/\d{4}/c\d+a\d+/page\.htm"[^>]*)>(.*?)</a>', lst, re.S):
                attrs, inner = m.group(1), m.group(2)
                href = re.search(r'href="([^"]+)"', attrs).group(1)
                tm = re.search(r'title="([^"]+)"', attrs)
                title = tm.group(1) if tm else re.sub(r'<[^>]+>', '', inner).strip()
                if '拟录取' not in title or '2026' not in title:
                    continue
                if '调剂' in title or '推免' in title or '博士' in title:
                    continue
                au = urljoin(base, href)
                if au not in [u for u, _ in found]:
                    found.append((au, title))
    return found


CN_RE = re.compile(r'浙江师范大学([^<>\s，。]{2,24}?(?:学院|研究院|教育中心|中心))')


def real_college_name(guess, urls):
    """从复试页标题/正文提取规范学院名。"""
    for u in urls[:1]:
        try:
            html = cache_get(u).decode('utf-8', 'ignore')
        except Exception:
            continue
        m = CN_RE.search(re.sub(r'<[^>]+>', ' ', html))
        if m:
            return m.group(1)
    return guess


def main():
    problems, all_rows, got = [], [], []

    # 0) 规范学院名
    name_map = {}
    for guess, (base, urls) in FUSHI.items():
        name_map[guess] = real_college_name(guess, urls)
        if name_map[guess] != guess:
            print(f'[学院名] {guess} -> {name_map[guess]}')

    # 1) 复试端
    for guess, (base, urls) in FUSHI.items():
        college = name_map[guess]
        rs = []
        for u in urls:
            rs += rows_from_page(u, college, '复试', problems)
        got.append((college, '复试', len(rs)))
        print(f'[复试] {college}: {len(rs)}')
        all_rows += rs

    # 2) 录取端（自动发现）
    for guess, (base, _) in FUSHI.items():
        college = name_map[guess]
        pages = find_admit_pages(base, college, problems)
        extra = ADMIT_EXTRA.get(guess, []) + ADMIT_EXTRA.get(college, [])
        for eu in extra:
            if eu not in [p[0] for p in pages]:
                pages.append((eu, '硬编码'))
        n = 0
        for au, title in pages:
            rs = rows_from_page(au, college, '拟录取', problems)
            n += len(rs)
            all_rows += rs
        got.append((college, '拟录取', n, [p[0] for p in pages]))
        print(f'[拟录取] {college}: {n}  (发现{len(pages)}页)')

    # 3) 专业代码回填 + 方向/代码口径对齐
    # 3a) 非6位代码一律置空（部分学院复试表用4位学科码）
    for r in all_rows:
        if len(r['code']) != 6:
            r['code'] = ''
    # 3b) 方向回填: (college,major) 有方向的行 → 填到方向为空的行
    dir_map = {}
    for r in all_rows:
        if r['direction']:
            dir_map.setdefault((r['college'], r['major']), r['direction'])
    for r in all_rows:
        if not r['direction']:
            r['direction'] = dir_map.get((r['college'], r['major']), '')
    # 3c) 代码回填: (college,major[,direction]) 最完整代码
    best = {}
    for r in all_rows:
        k = (r['college'], r['major'], r['direction'])
        if len(r['code']) == 6:
            best[k] = r['code']
    for r in all_rows:
        k = (r['college'], r['major'], r['direction'])
        r['code'] = best.get(k, r['code'])
        r.pop('major_raw', None)

    agg = aggregate(all_rows, CODE)
    drop = []
    for k, a in agg.items():
        tk = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tk > a['fushi']:
            drop.append(k)
            problems.append(f'录取({tk})>复试({a["fushi"]}) 丢弃: {k}')
        elif a['fushi'] == 0 and tk > 0:
            drop.append(k)
            problems.append(f'无复试名单(emit也会跳过): {k} 录取{tk}')
    for k in drop:
        del agg[k]

    vp, rep = verify(agg, SCHOOL)
    problems.extend(vp)
    for ln in rep:
        print(ln)
    print(f'组数: {len(agg)}')
    for (college, code, major, direction), a in sorted(agg.items()):
        tk = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] and tk > 0:
            print(f'  {college:16s} {code:7s} {major:16s} {direction:4s} 复试{a["fushi"]:4d} 录{tk:4d} 比{a["fushi"]/tk:.2f}')

    source_meta = {
        'site': 'yzw.zjnu.edu.cn + 各学院子站(*.zjnu.edu.cn)',
        'label': '2026年硕士研究生各学院一志愿复试名单 + 一志愿拟录取名单（学院子站公示）',
        'article_url': 'https://yzw.zjnu.edu.cn/2026/0326/c4966a549846/page.htm',
        'title': '浙江师范大学2026年硕士研究生招生各学院复试录取实施细则汇总（含一志愿复试名单）',
        'file': f'{sum(len(v[1]) for v in FUSHI.values())}个复试名单页+学院子站拟录取页',
    }
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO,
                             scope_extra='一志愿名单口径(不含调剂)；全校拟录取公示页已清空,采用学院子站名单')
    print('migration:', path, n, '行')
    log_source(SCHOOL, [
        '汇总页: https://yzw.zjnu.edu.cn/2026/0326/c4966a549846/page.htm',
        '全校拟录取公示页(已清空): https://yzw.zjnu.edu.cn/2026/0423/c4966a552418/page.htm',
    ] + [f'{g[0]} {g[1]} {g[2]}行' for g in got])
    out_json(SCHOOL, {'problems': problems,
                      'got': [list(g) for g in got],
                      'groups': {str(k): {kk: vv for kk, vv in v.items() if kk != 'names'} for k, v in agg.items()}},
             name='聚合.json')
    print('PROBLEMS:')
    for p in problems:
        print(' -', p)


if __name__ == '__main__':
    main()
