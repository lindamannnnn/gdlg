# -*- coding: utf-8 -*-
"""北京林业大学 2026 复录比推算（定制适配器 v2）
背景: 校级拟录取名单(2026年5-6月公示)已在公示期后撤下, 第三方镜像仅剩学院索引;
      各学院成绩公示/名单附件部分因"公示期已过"被撤(如信息学院)。
      拟录取端仅个别学院表格含"是否拟录取"列可双端; 其余为复试端补充。
口径: 两端仅取一志愿/本校考生(考号前缀10022; 打码形态 10022**xxxx 或 1002*xxxxxx
      时按来源为一志愿名单直接信任); 调剂批次(外校前缀或备注=调剂)剔除;
      士兵/少干等专项计划剔除; 推免不在统考复试名单内。
"""
import sys, os, re, time
from urllib.parse import urljoin
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables, parse_xlsx_rows,
                      html_tables, aggregate, verify, emit_migration, out_json)

SCHOOL = '北京林业大学'
CODE = '10022'
MIG_NO = 102
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

problems = []
source_lines = []

# 校级复试名单(研究生院公示, 少干+士兵专项) — 专项不计入普通口径, 仅存档
FUSHI_SCHOOLWIDE = []
# 直链资源: (学院, url, kind, trust)  trust=一志愿来源不校验前缀
DIRECT = [
    # 工学院一志愿复试成绩公示(双端无标记→复试端)
    ('工学院', 'https://gxy.bjfu.edu.cn/docs//2026-04/aa44d4c1726144ffa0e7537f9e883832.pdf', '复试', False),
    # 人文学院应用心理复试成绩(一志愿, 全+非全)
    ('人文社会科学学院', 'https://renwen.bjfu.edu.cn/docs//2026-04/78b5e1df57cc492fbd3557aff995664c.pdf', '复试', False),
    # 人文学院复试名单(法学/心理学/应用心理, 考号打码1002*xxx)
    ('人文社会科学学院', 'https://renwen.bjfu.edu.cn/docs/2026-03/332aa61c5400401596447dc794741e11.pdf', '复试', True),
]
# 文章页(内联表格或附件): (学院, url, kind, trust)
ARTICLES = [
    ('马克思主义学院', 'https://marxism.bjfu.edu.cn/tzgg/c1e95ca9c58d4de1bc1c855e7b1d8f5b.html', '复试', False),  # 哲学
    ('环境科学与工程学院', 'https://hjxy.bjfu.edu.cn/tzgg2/d4609df8a8f543128d24d12c6b3f7baf.htm', '复试', False),  # 附件1/2复试名单
    ('理学院', 'https://cos.bjfu.edu.cn/tzgg/d72c6c3215af459592e1761680d669a8.html', '复试', False),  # 附件成绩公示
    ('外语学院', 'https://waiyu.bjfu.edu.cn/xygg/1b98b8c2018a4237b4d336a88ecbdec8.html', '复试', False),  # 内联成绩
    ('生态与自然保护学院', 'https://styzrbh.bjfu.edu.cn/rcpy/f8d4055820ad42c8a732f0db51cd48c9.htm', '双端', False),  # 总成绩公示链接
]
# 学院通知栏目(修复后宽窗口爬取)
COLS = {
    '林学院': 'https://lxy.bjfu.edu.cn/zsjy/yjszs1/index.htm',
    '园林学院': 'https://sola.bjfu.edu.cn/cn/information/notice/',
    '水土保持学院': 'https://shuibao.bjfu.edu.cn/zsjy/zsxx/index.htm',
    '生物科学与技术学院': 'https://biology.bjfu.edu.cn/tzgg/index.htm',
    '材料科学与技术学院': 'https://clxy.bjfu.edu.cn/rcpy/yjsjy/index.htm',
    '经济管理学院': 'https://em.bjfu.edu.cn/rcpy/yjsjy/tzggy/index.htm',
    '信息学院': 'https://it.bjfu.edu.cn/yjsgz/yjszs/zsgg/index.html',
    '艺术设计学院': 'https://ad.bjfu.edu.cn/zsgz/yjszs/index.htm',
    '马克思主义学院': 'https://marxism.bjfu.edu.cn/tzgg/index.htm',
    '草业与草原学院': 'https://cxy.bjfu.edu.cn/tzgg/index.htm',
}
GRAD_COL = 'https://graduate.bjfu.edu.cn/zsgl/sszs/index.htm'

TITLE_NO = ('博士', '推免', '调剂', '夏令营', '转专业', '遴选', '办法', '方案', '细则',
            '安排', '导师', '登记表', '承诺书', '政审', '缴费', '目录', '考核成绩')
CAND_RE = re.compile(r'\b(\d{5})[\d*]{6,10}\b')
CAND_ANY_RE = re.compile(r'\b\d{4,5}[\d*]{6,11}\b')


def cache_path(url, ext='.html'):
    fn = re.sub(r'[^\w]+', '_', url)[-110:] + ext
    return os.path.join(RAW, fn)


def get(url, tries=2):
    ext = '.pdf' if re.search(r'\.pdf($|\?)', url, re.I) else (
        '.xls' if re.search(r'\.xlsx?($|\?)', url, re.I) else '.html')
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


def tables_of(url, data):
    if data[:4] == b'%PDF':
        p = cache_path(url, '.pdf')
        if not os.path.exists(p):
            with open(p, 'wb') as f:
                f.write(data)
        return [t for _, t in parse_pdf_tables(p)]
    if data[:2] == b'PK':
        p = cache_path(url, '.xls')
        if not os.path.exists(p):
            with open(p, 'wb') as f:
                f.write(data)
        try:
            return [parse_xlsx_rows(p)]
        except Exception as e:
            problems.append(f'XLS_FAIL {url} {e}')
            return []
    try:
        html = data.decode('utf-8', 'ignore')
    except Exception:
        return []
    return html_tables(html)


ATT_RE = re.compile(
    r'href="([^"]*(?:/docs/[^"]*|__local/[^"]*|download\.jsp[^"]*|[^"]+\.(?:pdf|xls|xlsx|PDF)))"')


def rows_from_tables(tables, college, kind, rows, trust=False):
    """kind: '复试'|'拟录取'|'双端'。trust=True 时考号打码(1002*xxx)直接信任为一志愿。"""
    last_hdr = None
    n0 = len(rows)
    for t in tables:
        hdr = None
        start = 0
        for i, r in enumerate(t[:6]):
            cells = [str(c or '').replace('\n', '').strip() for c in r]
            if any(('考生编号' in c) or ('准考证' in c) or ('考试编号' in c) for c in cells):
                hdr = cells
                start = i
                break
        if hdr is None:
            hdr = last_hdr
        else:
            last_hdr = hdr
        if hdr is None:
            continue

        def col(*keys):
            for k in keys:
                for i, h in enumerate(hdr):
                    if k in h:
                        return i
            return -1

        ci_cand = col('考生编号', '准考证', '考试编号')
        ci_col = col('院系所', '学院')
        ci_code = col('专业代码', '学科代码', '复试专业代码')
        ci_major = col('专业名称', '学科名称', '复试专业名称', '报考专业', '专业')
        ci_name = col('姓名')
        ci_mode = col('学习方式')
        ci_res = col('是否拟录取', '拟录取结果', '录取意见')
        ci_note = col('备注')
        prev_code, prev_major, prev_col = '', '', ''
        for r in t[start + 1:]:
            cells = [str(c or '').replace('\n', '').strip() for c in r]
            if len(cells) < 4:
                continue
            joined = ' '.join(cells)  # 空格分隔防止数字列粘连破坏 \b 边界
            cand_ok = False
            cand = ''
            for c in cells:
                m = CAND_RE.search(c)
                if m and m.group(1) == CODE:
                    cand_ok, cand = True, m.group(0)
                    break
            if not cand_ok and trust:
                m2 = CAND_ANY_RE.search(joined)
                if m2 and (m2.group(0).startswith('1002') or '*' in m2.group(0)):
                    cand_ok, cand = True, m2.group(0)
            if not cand_ok:
                continue  # 调剂/外校前缀剔除
            if '考生编号' in joined or '合计' in joined:
                continue
            cg = cells[ci_col] if 0 <= ci_col < len(cells) else ''
            cg = re.sub(r'^\d{3}\s*', '', cg).strip()
            if cg and ('学院' in cg or '学部' in cg):
                pass
            else:
                cg = prev_col or college
            if cg:
                prev_col = cg
            code = cells[ci_code] if 0 <= ci_code < len(cells) else ''
            code = code if re.match(r'^\d{4,6}[A-Z]?\d?$', code) else ''
            major = re.sub(r'\s+', '', cells[ci_major] if 0 <= ci_major < len(cells) else '')
            if not code and major:
                m3 = re.match(r'^(\d{4,6}[A-Z]?\d?)(.+)$', major)
                if m3:
                    code, major = m3.group(1), m3.group(2)
            if not code and not major:
                code, major = prev_code, prev_major
            if not code and not major:
                continue
            prev_code, prev_major = code or prev_code, major or prev_major
            name = cells[ci_name] if 0 <= ci_name < len(cells) else ''
            mode = cells[ci_mode] if 0 <= ci_mode < len(cells) else ''
            direction = '非全日制' if '非全' in mode else ('全日制' if '全' in mode else '')
            res = cells[ci_res] if 0 <= ci_res < len(cells) else ''
            note = cells[ci_note] if 0 <= ci_note < len(cells) else ''
            allnote = note + res
            if re.search(r'士兵|少干|骨干|退役|立功', name + note):
                continue  # 专项计划剔除(两端对称)
            if '调剂' in allnote:
                continue  # 备注=调剂剔除
            if any(k in allnote for k in ('缺考', '弃考', '未参加', '放弃')):
                continue
            uniq = cand if '*' not in cand else (name + major + joined[-10:])
            row = {'college': cg or college, 'code': code, 'major': major, 'direction': direction,
                   'cand': uniq, 'name': name, 'kind': '复试', 'note': allnote}
            if kind in ('复试', '双端'):
                rows.append(row)
            if kind == '拟录取':
                r2 = dict(row)
                r2['kind'] = '拟录取'
                rows.append(r2)
            elif kind == '双端':
                admitted = ('拟录取' in res and '不予' not in res and '不拟' not in res) or res == '是'
                if admitted:
                    r2 = dict(row)
                    r2['kind'] = '拟录取'
                    rows.append(r2)
    return len(rows) - n0


def handle_resource(url, college, kind, rows, trust=False):
    data = get(url)
    if not data:
        return 0
    n = rows_from_tables(tables_of(url, data), college, kind, rows, trust)
    if n == 0 and data[:1] == b'<':
        html = data.decode('utf-8', 'ignore')
        for m in ATT_RE.finditer(html):
            att = urljoin(url, m.group(1).replace('&amp;', '&'))
            if not re.search(r'\.(pdf|xls|xlsx)($|\?)|/docs/|__local|download\.jsp', att, re.I):
                continue
            d2 = get(att)
            if d2:
                n += rows_from_tables(tables_of(att, d2), college, kind, rows, trust)
    return n


ROWS_ALL = []

# 1) 直链资源
for college, u, kind, trust in DIRECT:
    n = handle_resource(u, college, kind, ROWS_ALL, trust)
    source_lines.append(f'{college} 直链[{kind}] {u} -> {n}行')

# 2) 文章页
for college, u, kind, trust in ARTICLES:
    n = handle_resource(u, college, kind, ROWS_ALL, trust)
    source_lines.append(f'{college} 文章[{kind}] {u} -> {n}行')

# 3) 栏目爬取(宽窗口)
def crawl_col(base_url, college, want_kinds, max_pages=6):
    got = 0
    for n in range(max_pages):
        if n == 0:
            url = base_url
        else:
            stem = re.sub(r'\.html?$', '', base_url)
            ext = '.html' if base_url.endswith('.html') else '.htm'
            url = f'{stem}_{n}{ext}'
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
        # 宽窗口: gpTextArea 结构内嵌 <p>标题</p><span>日期</span>, 窗口放宽至400
        arts = re.findall(r'href="([^"]+\.(?:htm|html))"[^>]*(?:title="([^"]*)")?[^>]*>([\s\S]{0,400}?)</a>', html)
        for href, t1, t2 in arts:
            title = (t1 or re.sub(r'<[^>]+>|\s+', '', t2 or '')).strip()
            if '2026' not in title or any(k in title for k in TITLE_NO):
                continue
            kind = None
            for keys, k in want_kinds:
                if all(w in title for w in keys):
                    kind = k
                    break
            if not kind:
                continue
            au = urljoin(url, href)
            cnt = handle_resource(au, college, kind, ROWS_ALL)
            if cnt:
                got += cnt
                source_lines.append(f'{college or "研究生院"} [{kind}] {title[:40]} {au} -> {cnt}行')
    return got


WANT = [
    (('成绩公示',), '双端'),
    (('总成绩公示',), '双端'),
    (('拟录取', '名单'), '拟录取'),
    (('复试分数线及名单',), '复试'),
    (('复试名单',), '复试'),
]
n_grad = crawl_col(GRAD_COL, '', WANT, max_pages=8)
col_got = {}
for college, col_url in COLS.items():
    n = crawl_col(col_url, college, WANT, max_pages=5)
    col_got[college] = n
    if n == 0:
        problems.append(f'CRAWL_MISS {college} 栏目未抓到名单类数据(多为公示期后撤下)')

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
    'site': 'bjfu.edu.cn',
    'label': '北京林业大学2026硕士各学院复试成绩公示/复试名单(部分含是否拟录取)',
    'article_url': GRAD_COL,
    'title': '北京林业大学2026年硕士研究生复试名单/复试成绩公示(院级, 拟录取端多已撤下)',
    'file': '复录比管线/原始件/北京林业大学/',
}
scope = (f'两端仅取一志愿/本校考生(考号前缀10022; 打码10022**/1002*形态按一志愿来源信任); '
         f'调剂(外校前缀/备注=调剂)与士兵少干专项剔除; 推免不在统考复试名单; '
         f'校级拟录取名单公示期后撤下, 拟录取端仅个别学院双端表可得; 剔除录取>复试组。'
         f'覆盖学院数={ncols}; 全校合计复试{sum(a["fushi"] for a in clean.values())}'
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
print(f'  校级栏目={n_grad}行; 复试合计={sum(a["fushi"] for a in clean.values())} '
      f'录取合计={sum(a["luqu"] for a in clean.values())}')
for p in problems:
    print('PROBLEM:', p)
