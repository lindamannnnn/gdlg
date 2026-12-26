# -*- coding: utf-8 -*-
"""北京邮电大学 2026 复录比推算（定制适配器）
路线 a：各学院《2026年硕士生招生复试结果(一志愿)》双端表(含是否拟录取列)。
来源汇总(中国考研网转载的校研招网汇总): 18 个学院/项目页面。
口径: 仅一志愿复试结果页; 复试剔除 备注含放弃/缺考/未参加 或 复试总成绩为0且未录取 的行;
      是否拟录取=是 → 拟录取; 考生编号15位前5位=10013(一志愿页内基本全为本校前缀,
      外校前缀按调剂剔除); 推免不在统考复试结果内。
交叉校验: 校级《2026年统考硕士研究生拟录取名单》2330人(原始件 luqu_rows.json)。
"""
import sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_any, parse_pdf_tables,
                      html_tables, emit_migration, out_json)

SCHOOL = '北京邮电大学'
CODE = '10013'
MIG_NO = 61
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

SOURCES = [
    ('信息与通信工程学院', 'https://sice.bupt.edu.cn/info/1042/2674.htm'),
    ('电子工程学院', 'https://see.bupt.edu.cn/info/1047/3305.htm'),
    ('计算机学院(国家示范性软件学院)', 'https://scs.bupt.edu.cn/info/1050/4356.htm'),
    ('网络空间安全学院', 'https://scss.bupt.edu.cn/info/1110/6226.htm'),
    ('人工智能学院', 'https://ai.bupt.edu.cn/info/1065/4449.htm'),
    ('集成电路学院', 'https://ic.bupt.edu.cn/info/1042/1671.htm'),
    ('智能工程与自动化学院', 'https://iea.bupt.edu.cn/info/1058/1656.htm'),
    ('经济管理学院', 'https://sem.bupt.edu.cn/info/1053/8901.htm'),   # 学术型
    ('经济管理学院', 'https://sem.bupt.edu.cn/info/1133/8896.htm'),   # MBA
    ('经济管理学院', 'https://sem.bupt.edu.cn/info/1256/8898.htm'),   # MEM
    ('经济管理学院', 'https://sem.bupt.edu.cn/info/1236/8899.htm'),   # MPA
    ('经济管理学院', 'https://sem.bupt.edu.cn/info/1246/8897.htm'),   # MPAcc
    ('经济管理学院', 'https://sem.bupt.edu.cn/info/1274/8891.htm'),   # MIB
    ('数学科学学院', 'https://math.bupt.edu.cn/info/1033/1572.htm'),
    ('物理科学与技术学院', 'https://spst.bupt.edu.cn/info/1055/1928.htm'),
    ('人文学院', 'https://sh.bupt.edu.cn/info/1062/4217.htm'),
    ('数字媒体与设计艺术学院', 'https://sdmda.bupt.edu.cn/info/1065/2278.htm'),
    ('马克思主义学院', 'https://mtri.bupt.edu.cn/info/1014/1420.htm'),
]

CAND_RE = re.compile(r'\b(10013\d{10})\b')
SKIP_NOTE = ('缺考', '弃考', '未参加', '放弃')
problems = []
source_lines = []


def cache_path(url, ext='.html'):
    fn = re.sub(r'[^\w]+', '_', url)[-110:] + ext
    return os.path.join(RAW, fn)


def get(url):
    ext = '.pdf' if re.search(r'\.pdf($|\?)', url, re.I) else '.html'
    p = cache_path(url, ext)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        with open(p, 'rb') as f:
            return f.read()
    try:
        data = fetch(url)
    except Exception as e:
        problems.append(f'FETCH_FAIL {url} {e}')
        return None
    with open(p, 'wb') as f:
        f.write(data)
    time.sleep(0.4)
    return data


def tables_of(url, data):
    if data[:4] == b'%PDF':
        p = cache_path(url, '.pdf')
        if not os.path.exists(p):
            with open(p, 'wb') as f:
                f.write(data)
        return [t for _, t in parse_pdf_tables(p)]
    return html_tables(data.decode('utf-8', 'ignore'))


def norm(s):
    return re.sub(r'\s+', '', s or '')


def rows_from_tables(tables, college):
    """北邮统一表: 序号/考生编号/姓名/复试专业代码及名称/复试研究方向码/
    外语听说/专业笔试/综合面试/(其他)/复试总成绩/初试成绩/入学总成绩/是否拟录取/(备注)"""
    out = []
    for t in tables:
        hdr = None
        start = 0
        for i, r in enumerate(t[:8]):
            cells = [norm(str(c or '')) for c in r]
            j = ''.join(cells)
            if '考生编号' in j and ('拟录取' in j or '复试' in j):
                hdr = cells
                start = i
                break
        if hdr is None:
            continue
        n = len(hdr)

        def col(*keys):
            for k in keys:
                for i, h in enumerate(hdr):
                    if k in h and not ('代码' in h and '代码' not in k):
                        return i
            return -1

        ci_cand = col('考生编号')
        ci_major = col('复试专业代码及名称', '复试专业', '专业')
        ci_fs = col('复试总成绩', '复试成绩')
        ci_admit = col('是否拟录取', '拟录取')
        ci_note = col('备注')
        if ci_cand < 0 or ci_admit < 0:
            continue
        for r in t[start + 1:]:
            cells = [norm(str(c or '')) for c in r]
            if len(cells) < 5:
                continue
            cand = ''
            off = 0
            for ci, c in enumerate(cells):
                m = CAND_RE.search(c)
                if m:
                    cand = m.group(1)
                    off = ci - ci_cand
                    break
            if not cand:
                continue  # 外校前缀(调剂)不出现于一志愿页; 兜底剔除

            def cell(idx):
                j = idx + off
                return cells[j] if 0 <= j < len(cells) else ''

            note = cell(ci_note) if ci_note >= 0 else ''
            admit_v = cell(ci_admit)
            fs_v = cell(ci_fs) if ci_fs >= 0 else ''
            is_yes = admit_v == '是' or ('拟录取' in admit_v and '不' not in admit_v
                                       and '否' not in admit_v)
            if any(k in note for k in SKIP_NOTE):
                continue  # 放弃/缺考不计复试
            if not is_yes and (not re.fullmatch(r'\d+(\.\d+)?', fs_v) or float(fs_v or 0) == 0):
                continue  # 未录取且复试成绩缺失/为0 → 视为未参加
            mtxt = cell(ci_major) if ci_major >= 0 else ''
            code, major = '', mtxt
            m2 = re.match(r'^(\d{4,6}[A-Z]?\d?)[|\s]?(.*)$', mtxt)
            if m2:
                code, major = m2.group(1), m2.group(2)
            row = {'college': college, 'code': code, 'major': major,
                   'direction': '', 'cand': cand, 'kind': '复试', 'note': note}
            out.append(row)
            if is_yes:
                r2 = dict(row)
                r2['kind'] = '拟录取'
                out.append(r2)
    return out


ROWS = []
stats = {}
for college, url in SOURCES:
    data = get(url)
    if not data:
        stats[college + url[-12:]] = 'FETCH_FAIL'
        continue
    tables = tables_of(url, data)
    # 附件 PDF(如数媒学院)
    if data[:1] == b'<':
        html = data.decode('utf-8', 'ignore')
        for m in re.finditer(r'href="([^"]*(?:__local/[^"]+|_upload/[^"]+\.pdf|download\.jsp[^"]*|[^"]+\.pdf))"', html, re.I):
            att = m.group(1).replace('&amp;', '&')
            if att.startswith('/'):
                att = re.match(r'(https?://[^/]+)', url).group(1) + att
            elif not att.startswith('http'):
                att = url.rsplit('/', 1)[0] + '/' + att
            d2 = get(att)
            if d2 and d2[:4] == b'%PDF':
                tables.extend(tables_of(att, d2))
    rows = rows_from_tables(tables, college)
    nf = sum(1 for r in rows if r['kind'] == '复试')
    na = sum(1 for r in rows if r['kind'] == '拟录取')
    stats[f'{college}|{url[-16:]}'] = {'fushi': nf, 'admit': na}
    if nf == 0:
        problems.append(f'PARSE_ZERO {college} {url}')
    ROWS.extend(rows)
    source_lines.append(f'{college} {url} -> 复试{nf} 拟录取{na}')
    print(f'{college}: 复试{nf} 拟录取{na}')

# 聚合(全程一志愿, cand 已限定 10013 前缀 → 无调剂)
agg = {}
seen = set()
for r in ROWS:
    key = (r['college'], r['code'], r['major'], r['direction'])
    a = agg.setdefault(key, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0})
    dk = (r['kind'], r['cand'], key)
    if dk in seen:
        continue
    seen.add(dk)
    a['fushi' if r['kind'] == '复试' else 'luqu'] += 1

clean = {}
for k, a in agg.items():
    if a['luqu'] > a['fushi']:
        problems.append(f'录取>复试 {k} {a}')
        continue
    clean[k] = a

tf = sum(a['fushi'] for a in clean.values())
tl = sum(a['luqu'] for a in clean.values())

# 与校级拟录取名单交叉校验
try:
    luqu = json.load(open(os.path.join(RAW, 'luqu_rows.json'), encoding='utf-8'))
    school_admit = len({r['id'] for r in luqu})
    source_lines.append(f'校级拟录取名单总数(含非全日制/专项)={school_admit}; 本适配器一志愿双端录取合计={tl}')
except Exception as e:
    school_admit = None

meta = {
    'site': 'bupt.edu.cn',
    'label': '北京邮电大学各学院2026年硕士生招生复试结果(一志愿,双端表)',
    'article_url': SOURCES[0][1],
    'title': '北京邮电大学2026年硕士研究生招生复试结果(一志愿)(分学院)',
    'file': '复录比管线/原始件/北京邮电大学/',
}
scope = (f'复录比=一志愿复试人数÷一志愿拟录取。来源=各学院《2026年硕士生招生复试结果(一志愿)》'
         f'双端表(是否拟录取列),考生编号15位前5位=10013; 剔除备注放弃/缺考行及复试成绩为0的未录取行;'
         f'推免不在统考复试结果内; 调剂批次(单独公示)不含。'
         f'覆盖{len({k[0] for k in clean})}个学院; 全校一志愿复试{tf}/一志愿录取{tl}'
         f'(校级统考拟录取名单{school_admit}人含递补/专项)。')
path, n = emit_migration(SCHOOL, CODE, clean, meta, MIG_NO, scope)
log_source(SCHOOL, source_lines)
out_json(SCHOOL, {'stats': stats, 'problems': problems,
                  'totals': {'fushi': tf, 'admit': tl}, 'mig': MIG_NO, 'rows': n})
print(f'TOTAL 复试{tf} 录取{tl} groups={len(clean)} migration: {path} rows={n}')
for p in problems:
    print('PROBLEM:', p)
