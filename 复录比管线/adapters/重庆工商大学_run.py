# -*- coding: utf-8 -*-
"""重庆工商大学 2026 复录比推算（定制适配器）
路线 a：各学院《2026年硕士研究生招生考试复试成绩公示(第一志愿考生)》双端单表
      （附件 PDF 含 录取意见/是否拟录取 列），复试人数=表内全部一志愿考生行，
      统考录取=录取意见为拟录取的行。一志愿公示表本身不含调剂生；推免不在统考复试名单内。
      考号多为 11799** 打码，按行内容去重，不按考号配对。
"""
import sys, os, re, time
from urllib.parse import urljoin
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables,
                      aggregate, verify, emit_migration, out_json)

SCHOOL = '重庆工商大学'
CODE = '11799'
MIG_NO = 99
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

problems = []
source_lines = []

# 已知直接文章URL
DIRECT = {
    '公共管理学院': ['https://spm.ctbu.edu.cn/info/1037/9379.htm'],
    '数学与统计学院': ['https://ms2014.ctbu.edu.cn/info/1012/10965.htm'],
    '工商管理学院(MBA/MTA)': ['https://mba.ctbu.edu.cn/info/1015/6887.htm'],
    '体育学院': ['https://ped2014.ctbu.edu.cn/info/1002/6538.htm'],
}

# 站点爬取: (学院, 站点base, 候选列表页base)
SITES = {
    '会计学院': ('https://accs2014.ctbu.edu.cn', ['/index/tzgg', '/tzgg', '/index/yjszs']),
    '人工智能学院': ('https://scsie2014.ctbu.edu.cn', ['/yjsjy', '/index/tzgg']),
    '食品科学与工程学院': ('https://spxy.ctbu.edu.cn', ['/zsjy', '/index/tzgg']),
    '法学与社会学学院': ('https://fx2014.ctbu.edu.cn', ['/zsjy', '/index/tzgg']),
    '工商管理学院': ('https://mc2014.ctbu.edu.cn', ['/index/tzgg', '/tzgg']),
    '文学与新闻学院': ('https://ljc2014.ctbu.edu.cn', ['/index/tzgg', '/tzgg', '/yjsjy']),
    '经济学院': ('https://ets2014.ctbu.edu.cn', ['/index/tzgg', '/tzgg', '/yjsjy', '/index/gsl']),
    '机械工程学院': ('https://impe2014.ctbu.edu.cn', ['/zsjy/yjszs', '/index/tzgg', '/zsjy']),
    '环境与资源学院': ('https://ebes2014.ctbu.edu.cn', ['/index/tzgg', '/tzgg', '/yjsjy']),
    '外国语学院': ('https://foreign2014.ctbu.edu.cn', ['/index/tzgg', '/tzgg', '/yjsjy']),
    '艺术学院': ('https://art2014.ctbu.edu.cn', ['/index/tzgg', '/tzgg', '/yjsjy']),
    '金融学院': ('https://finance2014.ctbu.edu.cn', ['/index/tzgg', '/tzgg', '/yjsjy']),
    '管理科学与工程学院': ('https://mse.ctbu.edu.cn', ['/xwgg/tzgg/gsl', '/index/tzgg', '/xwgg/tzgg']),
}

ART_RE = re.compile(r'href="([^"]*info/\d+/\d+\.htm)"[^>]*(?:title="([^"]*)")?[^>]*>([\s\S]{0,120}?)</a>')
ATT_RE = re.compile(
    r'<a[^>]+href="([^"]*(?:download\.jsp[^"]*|__local/[^"]*|[^"]+\.(?:pdf|xls|xlsx|PDF)))"'
    r'[^>]*>([\s\S]{0,80}?)</a>')
TITLE_WANT = ('复试成绩公示',)
TITLE_NO = ('调剂', '推免', '博士', '递补', '退役', '立功')


def cache_path(url, ext='.html'):
    fn = re.sub(r'[^\w]+', '_', url)[-110:] + ext
    return os.path.join(RAW, fn)


def get(url, tries=2):
    ext = '.pdf' if re.search(r'\.pdf($|\?)', url, re.I) else '.html'
    p = cache_path(url, ext)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        with open(p, 'rb') as f:
            return f.read()
    last = None
    for _ in range(tries):
        try:
            data = fetch(url)
            with open(p, 'wb') as f:
                f.write(data)
            time.sleep(0.35)
            return data
        except Exception as e:
            last = e
            time.sleep(1)
    problems.append(f'FETCH_FAIL {url} {last}')
    return None


def parse_score_pdf(path, college):
    """双端成绩公示 PDF → 标准行。fushi=所有行; luqu=录取意见拟录取/是否拟录取=是。"""
    return parse_score_tables([t for _, t in parse_pdf_tables(path)], college)


def parse_score_xlsx(path, college):
    from pipeline import parse_xlsx_rows
    return parse_score_tables([parse_xlsx_rows(path)], college)


def parse_score_tables(tables_all, college):
    rows = []
    last_hdr = None
    for t in tables_all:
        hdr = None
        start = 0
        for i, r in enumerate(t[:6]):
            cells = [str(c or '').replace('\n', '').strip() for c in r]
            if any(('考生编号' in c) or ('准考证' in c) for c in cells):
                hdr = cells
                start = i
                # 双行表头合并(如公共管理学院: 行0'拟录取情况', 行1'拟录取结果/排名')
                if i + 1 < len(t):
                    sub = [str(c or '').replace('\n', '').strip() for c in t[i + 1]]
                    joined_sub = ''.join(sub)
                    if (any(k in joined_sub for k in ('拟录取结果', '排名', '口语听力', '复试加权'))
                            and not re.search(r'\d{9}', joined_sub)):
                        sub += [''] * (len(hdr) - len(sub))
                        hdr = [(a if a else b) for a, b in zip(hdr, sub)]
                        start = i + 1
                break
        if hdr is None:
            hdr = last_hdr
        else:
            last_hdr = hdr
        if hdr is None:
            continue

        def col(*keys):
            # 按键优先级找列(先精确键后宽泛键), 避免 '拟录取情况' 抢占 '拟录取结果'
            for k in keys:
                for i, h in enumerate(hdr):
                    if k in h:
                        return i
            return -1

        ci_col = col('学院')
        ci_code = col('专业代码', '学科代码')
        ci_major = col('专业名称', '报考专业', '复试专业', '拟录取专业', '录取专业', '专业')
        ci_name = col('姓名')
        ci_mode = col('学习方式')
        ci_res = col('录取意见', '是否拟录取', '拟录取结果', '拟录取情况', '录取结果')
        ci_note = col('备注', '专项计划')
        prev_code, prev_major = '', ''
        for r in t[start + 1:]:
            cells = [str(c or '').replace('\n', '').strip() for c in r]
            if len(cells) < 5:
                continue
            joined = ''.join(cells)
            if not re.search(r'\d{3}', joined):
                continue
            if '合计' in joined or '考生编号' in joined:
                continue
            code = cells[ci_code] if 0 <= ci_code < len(cells) else ''
            major = re.sub(r'\s+', '', cells[ci_major] if 0 <= ci_major < len(cells) else '')
            # 专业列常为 '083300城乡规划学' 连写形态 → 拆出代码
            if not code:
                m2 = re.match(r'^(\d{4,6}[A-Z]?\d?)(.+)$', major)
                if m2:
                    code, major = m2.group(1), m2.group(2)
            code = code if re.match(r'^\d{4,6}[A-Z]?\d?$', code) else ''
            if not code and not major:
                code, major = prev_code, prev_major  # 合并单元格跨行携带
            if not code and not major:
                continue
            if code or major:
                prev_code, prev_major = code or prev_code, major or prev_major
            name = cells[ci_name] if 0 <= ci_name < len(cells) else ''
            cg = cells[ci_col] if 0 <= ci_col < len(cells) else ''
            cg = re.sub(r'^\d{3}', '', cg).strip() or college
            mode = cells[ci_mode] if 0 <= ci_mode < len(cells) else ''
            direction = '非全日制' if '非全' in mode else ('全日制' if '全' in mode else '')
            res = cells[ci_res] if 0 <= ci_res < len(cells) else ''
            note = cells[ci_note] if 0 <= ci_note < len(cells) else ''
            if any(k in joined for k in ('缺考', '弃考', '未参加', '放弃复试')):
                continue  # 未参加复试不计入复试端
            if re.search(r'士兵|少干|骨干|退役|立功', note):
                continue  # 专项计划单列, 不计入普通统考口径(两端对称)
            cand = ''
            m = re.search(r'\b(\d{15})\b', joined)
            if m:
                cand = m.group(1)
            row = {'college': cg, 'code': code, 'major': major, 'direction': direction,
                   'cand': cand, 'name': name + joined[-12:], 'kind': '复试', 'note': note}
            rows.append(row)
            admitted = ('拟录取' in res and '不予' not in res and '不拟' not in res) or res == '是'
            if admitted:
                r2 = dict(row)
                r2['kind'] = '拟录取'
                rows.append(r2)
    return rows


def handle_article(url, college, rows):
    data = get(url)
    if not data:
        return 0
    if data[:4] == b'%PDF':
        p = cache_path(url, '.pdf')
        if not os.path.exists(p):
            with open(p, 'wb') as f:
                f.write(data)
        got = parse_score_pdf(p, college)
        rows.extend(got)
        return len(got)
    html = data.decode('utf-8', 'ignore')
    n0 = len(rows)
    for m in ATT_RE.finditer(html):
        att = urljoin(url, m.group(1).replace('&amp;', '&'))
        link_text = re.sub(r'<[^>]+>|\s+', '', m.group(2) or '')
        if any(k in link_text for k in ('立功', '退役', '军人', '免试')):
            continue
        d2 = get(att)
        if not d2:
            continue
        if d2[:4] == b'%PDF':
            p2 = cache_path(att, '.pdf')
            if not os.path.exists(p2):
                with open(p2, 'wb') as f:
                    f.write(d2)
            rows.extend(parse_score_pdf(p2, college))
        elif d2[:2] == b'PK':
            from pipeline import parse_xlsx_rows
            p2 = cache_path(att, '.xls')
            if not os.path.exists(p2):
                with open(p2, 'wb') as f:
                    f.write(d2)
            try:
                rows.extend(parse_score_xlsx(p2, college))
            except Exception as e:
                problems.append(f'XLS_FAIL {att} {e}')
    return len(rows) - n0


ROWS_ALL = []

# 1) 直接文章
for college, urls in DIRECT.items():
    for u in urls:
        n = handle_article(u, college, ROWS_ALL)
        source_lines.append(f'{college} {u} -> {n}行')
        if n == 0:
            problems.append(f'EMPTY {college} {u}')

# 2) 列表页爬取
for college, (base, paths) in SITES.items():
    found = 0
    for lp in paths:
        if found:
            break
        empty_streak = 0
        for n in range(0, 25):
            if found >= 1 and empty_streak >= 3:
                break
            url = f'{base}{lp}.htm' if n == 0 else f'{base}{lp}/{n}.htm'
            p = cache_path(url)
            if os.path.exists(p):
                with open(p, 'rb') as f:
                    data = f.read()
            else:
                try:
                    data = fetch(url, retries=1)
                    with open(p, 'wb') as f:
                        f.write(data)
                    time.sleep(0.3)
                except Exception:
                    break
            html = data.decode('utf-8', 'ignore')
            arts = list(ART_RE.finditer(html))
            if not arts:
                break
            page_hit = 0
            for m in arts:
                title = (m.group(2) or re.sub(r'<[^>]+>|\s+', '', m.group(3) or '')).strip()
                if '2026' not in title or not any(k in title for k in TITLE_WANT):
                    continue
                if any(k in title for k in TITLE_NO):
                    continue
                au = urljoin(url, m.group(1))
                cnt = handle_article(au, college, ROWS_ALL)
                if cnt > 0:
                    page_hit += 1
                    found += 1
                    source_lines.append(f'{college} {au} -> {cnt}行')
            empty_streak = 0 if page_hit else empty_streak + 1
    if found == 0:
        problems.append(f'CRAWL_MISS {college} 未找到一志愿复试成绩公示')

agg = aggregate(ROWS_ALL, CODE)

clean = {}
for k, a in agg.items():
    if a['luqu'] > a['fushi']:
        problems.append(f"录取>复试 {k} {{'fushi': {a['fushi']}, 'luqu': {a['luqu']}}}")
        continue
    clean[k] = a

prob, report = verify(clean, SCHOOL)
problems.extend(prob)

ncols = len({k[0] for k in clean})
meta = {
    'site': 'ctbu.edu.cn',
    'label': '重庆工商大学各学院2026年硕士复试成绩公示(第一志愿,双端)',
    'article_url': 'https://grs.ctbu.edu.cn/zsgz.htm',
    'title': '重庆工商大学2026年硕士研究生招生考试复试成绩公示(第一志愿考生,分学院)',
    'file': '复录比管线/原始件/重庆工商大学/',
}
scope = (f'双端单表口径: 复试人数=各学院一志愿复试成绩公示表全部行(剔除缺考/放弃), '
         f'统考录取=表内录取意见为拟录取的行; 一志愿公示表不含调剂生,推免不在统考复试名单; '
         f'考号11799**打码,按行去重不按考号配对; 剔除录取>复试组。覆盖学院数={ncols}; '
         f'全校合计复试{sum(a["fushi"] for a in clean.values())}'
         f'/统考录取{sum(a["luqu"] for a in clean.values())}。')

path, n = emit_migration(SCHOOL, CODE, clean, meta, MIG_NO, scope)
log_source(SCHOOL, source_lines)
out_json(SCHOOL, {
    'stats': {str(k): {kk: vv for kk, vv in a.items() if kk != 'names'}
              for k, a in clean.items()},
    'problems': problems,
    'totals': {'fushi': sum(a['fushi'] for a in clean.values()),
               'admit': sum(a['luqu'] for a in clean.values())},
    'mig': MIG_NO, 'rows': n,
})
print(f'[{SCHOOL}] groups={len(clean)} colleges={ncols} mig_rows={n} path={path}')
print(f'  复试合计={sum(a["fushi"] for a in clean.values())} '
      f'录取合计={sum(a["luqu"] for a in clean.values())}')
for p in problems:
    print('PROBLEM:', p)
