# -*- coding: utf-8 -*-
"""天津师范大学 2026 复录比推算（定制适配器）
路线 c：各学院「复试名单公示」与「拟录取名单公示」双端配对。
口径: 一志愿两端一致——两端均仅取考生编号前5位=10065的行(调剂生考号为外校前缀,自动对称剔除);
      推免已由各学院公示说明剔除(公示均注明"不含推荐免试研究生");
      复试剔除 缺考/弃考/未参加/放弃 行; direction=学习方式(全日制/非全日制)。
来源: 7 个学院硬编码双端(地理/心理/法学/政治与行政/经济/历史文化/教育学部);
      化学/数学/生科/文/学科交叉中心按 VSB 文章 ID 顺序探针补爬;
      外国语/马克思主义学院首页爬取补链。探针/爬取到的调剂批次文章因前缀过滤自然贡献 0 行。
"""
import sys, os, re, time
from urllib.parse import urljoin
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables,
                      html_tables, aggregate, verify, emit_migration, out_json)

SCHOOL = '天津师范大学'
CODE = '10065'
MIG_NO = 100
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

CAND_RE = re.compile(r'\b(10065\d{7,10})\b')  # 天师大考生编号为12位(10065+7位)
SKIP_NOTE = ('缺考', '弃考', '未参加', '放弃')
TITLE_NO = ('博士', '推免', '调剂', '工作办法', '实施方案', '细则', '分数线',
            '资格审查', '体检', '申诉', '安排', '查询', '少干', '少数民族骨干人才计划硕士')

# 硬编码双端 (fushi=复试名单, luqu=拟录取名单)
PAIRS = {
    '地理学部': {
        'fushi': ['https://csyhj.tjnu.edu.cn/info/1133/5992.htm'],
        'luqu': ['https://csyhj.tjnu.edu.cn/info/1133/6000.htm'],
    },
    '心理学部': {
        'fushi': ['https://psych.tjnu.edu.cn/info/1044/3676.htm'],
        'luqu': ['https://psych.tjnu.edu.cn/info/1044/3699.htm'],
    },
    '法学院': {
        # 复试名单附件为扫描件无文本层, 无法解析(记 problem)
        'fushi': ['https://fxy.tjnu.edu.cn/system/_content/download.jsp?urltype=news.DownloadAttachUrl&owner=1755920077&wbfileid=4165633'],
        'luqu': ['https://fxy.tjnu.edu.cn/info/1134/4590.htm'],
    },
    '政治与行政学院': {
        'fushi': ['https://zzyxz.tjnu.edu.cn/__local/A/75/9C/5CFBDAEA2C94525DF8547659398_32755814_95772.pdf'],
        'luqu': ['https://zzyxz.tjnu.edu.cn/__local/9/18/40/294087C1EED2A644EA7EFE4C5C5_0B1BE49B_4F907.pdf'],
    },
    '经济学院': {
        'fushi': ['https://jjxy.tjnu.edu.cn/__local/5/9E/D3/203CD058939EF11AC1FC466808D_17A417E5_1F327.pdf'],
        'luqu': ['https://jjxy.tjnu.edu.cn/__local/F/5C/E2/57F5505001C10F85A0FF4897DEC_11A0D6E7_15DE1.pdf'],
    },
    '历史文化学院': {
        'fushi': ['https://lswh.tjnu.edu.cn/__local/1/EC/3E/471657C7AA3BA1CC21C4E4B4CD1_A53C8C09_2349E.pdf'],
        # 既有拟录取 PDF 全为调剂批次; 一志愿拟录取公示未找到
        'luqu': [],
    },
    '教育学部': {
        'fushi': ['https://jyxb.tjnu.edu.cn/__local/F/53/C4/815C5F4651053BABA81200E1BB1_BB477AFC_12E0C8.pdf'],
        # 拟录取公示(一)(二)PDF 均为扫描件无文本层, 无法解析(记 problem)
        'luqu': [],
    },
    '化学学院': {
        'fushi': [],  # 一志愿复试名单未找到
        'luqu': ['https://hxxy.tjnu.edu.cn/info/1137/5390.htm'],
    },
    '学科交叉中心': {
        'fushi': ['https://yjsy.tjnu.edu.cn/info/1265/3954.htm'],
        'luqu': ['https://yjsy.tjnu.edu.cn/info/1265/3955.htm'],
    },
    '生命科学学院': {
        'fushi': [],  # 5591 为调剂复试名单(外校前缀), 一志愿复试名单未找到
        'luqu': ['https://smkx.tjnu.edu.cn/info/1126/5579.htm'],
    },
    '文学院': {
        'fushi': ['https://wxy.tjnu.edu.cn/system/_content/download.jsp?urltype=news.DownloadAttachUrl&owner=1758735428&wbfileid=4165730'],
        'luqu': [],  # 拟录取名单未找到
    },
    '数学科学学院': {
        'fushi': [],  # 一志愿复试名单未找到
        'luqu': ['https://sxkx.tjnu.edu.cn/system/_content/download.jsp?urltype=news.DownloadAttachUrl&owner=1759803358&wbfileid=4177790'],
    },
}

# VSB 顺序 ID 探针: (学院, url模板, id范围)
PROBES = [
    ('化学学院', 'https://hxxy.tjnu.edu.cn/info/1137/{}.htm', range(5378, 5396)),
    ('生命科学学院', 'https://smkx.tjnu.edu.cn/info/1126/{}.htm', range(5555, 5592)),
    ('数学科学学院', 'https://sxkx.tjnu.edu.cn/info/1094/{}.htm', range(4670, 4696)),
    ('数学科学学院', 'https://sxkx.tjnu.edu.cn/info/1238/{}.htm', range(4855, 4870)),
    ('数学科学学院', 'https://sxkx.tjnu.edu.cn/info/1257/{}.htm', range(4830, 4845)),
    ('文学院', 'https://wxy.tjnu.edu.cn/info/1114/{}.htm', range(4460, 4496)),
    ('学科交叉中心', 'https://yjsy.tjnu.edu.cn/info/1265/{}.htm', range(3948, 3962)),
]

# 首页爬取补链 (学院, 入口URL)
HOMES = [
    ('外国语学院', 'https://wgyxy.tjnu.edu.cn/'),
    ('马克思主义学院', 'https://mkszy.tjnu.edu.cn/'),
]

problems = []
source_lines = []


def cache_path(url, ext='.html'):
    fn = re.sub(r'[^\w]+', '_', url)[-110:] + ext
    return os.path.join(RAW, fn)


def get(url, binary=False, tries=2):
    ext = '.pdf' if '.pdf' in url.lower() or '__local' in url else '.html'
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
            time.sleep(0.4)
            return data
        except Exception as e:
            last = e
            time.sleep(1)
    problems.append(f'FETCH_FAIL {url} {last}')
    return None


ATT_RE = re.compile(r'(?:href|src)="([^"]*__local/[^"]+)"')
TITLE_RE = re.compile(r'<title>(.*?)</title>', re.S)


def parse_resource(url, college, kind, rows):
    """抓取一个 URL（文章页或 PDF），解析出名单行。"""
    data = get(url)
    if not data:
        return
    if data[:4] == b'%PDF':
        p = cache_path(url, '.pdf')
        if not os.path.exists(p):
            with open(p, 'wb') as f:
                f.write(data)
        tables = [t for _, t in parse_pdf_tables(p)]
    else:
        try:
            html = data.decode('utf-8', 'ignore')
        except Exception:
            return
        tables = html_tables(html)
        # 文章页中的 __local PDF 附件
        for m in ATT_RE.finditer(html):
            att = urljoin(url, m.group(1).replace('&amp;', '&'))
            d2 = get(att)
            if d2 and d2[:4] == b'%PDF':
                p2 = cache_path(att, '.pdf')
                if not os.path.exists(p2):
                    with open(p2, 'wb') as f:
                        f.write(d2)
                tables.extend(t for _, t in parse_pdf_tables(p2))
    n0 = len(rows)
    rows.extend(rows_from_tables(tables, college, kind))
    if len(rows) > n0:
        source_lines.append(f'{college} {kind} {url} -> {len(rows)-n0}行')


def norm_major(s):
    return re.sub(r'\s+', '', s or '')


def rows_from_tables(tables, college, kind):
    """稳健表解析：表头行前 12 行内找「考生编号」；每行剥离前导空单元格后按表头对齐；
    考生编号按单元格独立匹配(12~15位,10065前缀)。跨页表无表头时沿用上一表头。"""
    out = []
    last_hdr = None
    for t in tables:
        hdr = None
        start = 0
        for i, r in enumerate(t[:12]):
            cells = [str(c or '').replace('\n', '').strip() for c in r]
            if any('考生编号' in c for c in cells):
                # 剥离前导空列
                while cells and not cells[0]:
                    cells = cells[1:]
                hdr = cells
                start = i
                break
        if hdr is None:
            hdr = last_hdr
            start = 0
        else:
            last_hdr = hdr
        if hdr is None:
            continue
        n_hdr = len(hdr)

        def col(*keys):
            # 名称类字段跳过含「代码」的表头, 防止「报考专业代码」抢配「报考专业」
            for k in keys:
                for i, h in enumerate(hdr):
                    if k in h and not ('代码' in h and '代码' not in k):
                        return i
            return -1

        ci_cand = col('考生编号')
        ci_code = col('专业代码', '报考专业代码')
        ci_major = col('专业名称', '报考专业')
        ci_name = col('姓名', '考生姓名')
        ci_mode = col('学习方式')
        ci_note = col('备注', '其他备注说明')
        for r in t[start + 1:]:
            cells = [str(c or '').replace('\n', '').strip() for c in r]
            while cells and not cells[0] and len(cells) > n_hdr - 1:
                cells = cells[1:]
            if len(cells) < 4:
                continue
            cand = ''
            ci_off = 0
            for ci, c in enumerate(cells):
                m = CAND_RE.search(c)
                if m:
                    cand = m.group(1)
                    # 若考号列位置与表头错位, 按考号位置推算列偏移
                    if 0 <= ci_cand < n_hdr:
                        ci_off = ci - ci_cand
                    break
            if not cand:
                continue  # 调剂生(外校前缀)对称剔除
            def cell(idx):
                j = idx + ci_off
                return cells[j] if 0 <= j < len(cells) else ''
            note = cell(ci_note) if ci_note >= 0 else ''
            if kind == '复试' and any(k in note for k in SKIP_NOTE):
                continue
            if kind == '拟录取' and ('不录取' in note or '不予' in note):
                continue
            code = cell(ci_code) if ci_code >= 0 else ''
            code = code if re.match(r'^\d{4,6}[A-Z]?$', code) else ''
            major = norm_major(cell(ci_major) if ci_major >= 0 else '')
            if not code and major:
                m2 = re.match(r'^(\d{4,6}[A-Z]?)[|\s]?(.*)$', major)
                if m2 and re.match(r'^\d{4,6}[A-Z]?$', m2.group(1)):
                    code, major = m2.group(1), m2.group(2)
            name = cell(ci_name) if ci_name >= 0 else ''
            mode = cell(ci_mode) if ci_mode >= 0 else ''
            direction = '非全日制' if '非全' in mode else ('全日制' if '全' in mode else '')
            out.append({'college': college, 'code': code, 'major': major,
                        'direction': direction, 'cand': cand, 'name': name,
                        'kind': kind, 'note': note})
    return out


def probe():
    """按 VSB 顺序 ID 探测复试/拟录取文章，标题过滤后解析。"""
    for college, tpl, ids in PROBES:
        hits = 0
        for i in ids:
            url = tpl.format(i)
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
                    continue
            try:
                html = data.decode('utf-8', 'ignore')
            except Exception:
                continue
            mt = TITLE_RE.search(html)
            title = mt.group(1).strip() if mt else ''
            if '2026' not in title or '硕士' not in title:
                continue
            if any(k in title for k in TITLE_NO):
                continue
            if '拟录取' in title and '名单' in title:
                kind = '拟录取'
            elif '复试' in title and '名单' in title:
                kind = '复试'
            else:
                continue
            before = len(ROWS_ALL)
            parse_resource(url, college, kind, ROWS_ALL)
            if len(ROWS_ALL) > before:
                hits += 1
        if hits == 0:
            problems.append(f'PROBE_MISS {college} 未探到有效名单文章')


def crawl_home():
    art_re = re.compile(r'href="([^"]*info/\d+/\d+\.htm)"[^>]*(?:title="([^"]*)")?[^>]*>([\s\S]{0,100}?)</a>')
    for college, home in HOMES:
        data = get(home)
        if not data:
            continue
        html = data.decode('utf-8', 'ignore')
        seen = set()
        for m in art_re.finditer(html):
            url = urljoin(home, m.group(1))
            title = (m.group(2) or re.sub(r'<[^>]+>|\s+', '', m.group(3) or '')).strip()
            if url in seen or '2026' not in title or '硕士' not in title:
                continue
            if any(k in title for k in TITLE_NO):
                continue
            if '拟录取' in title and '名单' in title:
                kind = '拟录取'
            elif '复试' in title and '名单' in title:
                kind = '复试'
            else:
                continue
            seen.add(url)
            parse_resource(url, college, kind, ROWS_ALL)
        if not seen:
            problems.append(f'HOME_MISS {college} 首页未见名单链接')


ROWS_ALL = []

for college, pair in PAIRS.items():
    for u in pair['fushi']:
        parse_resource(u, college, '复试', ROWS_ALL)
    for u in pair['luqu']:
        parse_resource(u, college, '拟录取', ROWS_ALL)

probe()
crawl_home()

agg = aggregate(ROWS_ALL, CODE)

# 剔除 录取>复试 的异常组（计入 problems）
clean = {}
for k, a in agg.items():
    tk = a['luqu'] - a['luqu_tiaoji']
    if a['luqu'] > a['fushi']:
        problems.append(f"录取>复试 {k} {{'fushi': {a['fushi']}, 'luqu': {a['luqu']}}}")
        continue
    clean[k] = a

prob, report = verify(clean, SCHOOL)
problems.extend(prob)

ncols = len({k[0] for k in clean})
meta = {
    'site': 'tjnu.edu.cn',
    'label': '天津师范大学各学院2026年硕士复试名单/拟录取名单公示(双端配对)',
    'article_url': 'https://yjsy.tjnu.edu.cn/zsxx.htm',
    'title': '天津师范大学2026年硕士研究生复试名单公示/拟录取名单公示(分学院)',
    'file': '复录比管线/原始件/天津师范大学/',
}
scope = (f'一志愿两端一致口径: 两端均仅取考生编号前5位=10065者(调剂自动对称剔除); '
         f'各学院公示均注明不含推免; 按(学院,专业,学习方式)配对; 剔除录取>复试组。'
         f'覆盖学院数={ncols}; 全校合计复试{sum(a["fushi"] for a in clean.values())}'
         f'/统考录取{sum(a["luqu"]-a["luqu_tiaoji"] for a in clean.values())}。')

path, n = emit_migration(SCHOOL, CODE, clean, meta, MIG_NO, scope)
log_source(SCHOOL, source_lines)
out_json(SCHOOL, {
    'stats': {str(k): {kk: (len(vv) if isinstance(vv, set) else vv)
                       for kk, vv in a.items() if kk != 'names'}
              for k, a in clean.items()},
    'problems': problems,
    'totals': {'fushi': sum(a['fushi'] for a in clean.values()),
               'admit': sum(a['luqu'] - a['luqu_tiaoji'] for a in clean.values())},
    'mig': MIG_NO, 'rows': n,
})
print(f'[{SCHOOL}] groups={len(clean)} colleges={ncols} mig_rows={n} path={path}')
print(f'  复试合计={sum(a["fushi"] for a in clean.values())} '
      f'录取合计={sum(a["luqu"] - a["luqu_tiaoji"] for a in clean.values())}')
for p in problems:
    print('PROBLEM:', p)
