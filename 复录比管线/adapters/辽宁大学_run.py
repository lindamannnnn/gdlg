# -*- coding: utf-8 -*-
"""辽宁大学 2026 复录比推算（定制适配器）
录取端：grs.lnu.edu.cn 全校拟录取名单 PDF（一志愿 2026ssyzymd.pdf，调剂 2026tjnlqmd.pdf 不纳入统考录取）。
复试端：各学院「2026年硕士研究生复试成绩」页（html 内嵌表 / xlsx / pdf 附件），
        统一表头：序号|专业名称|研究方向名称|考生编号|姓名|初试总分|复试成绩|总成绩|备注。
口径：复试人数=一志愿复试成绩表中考生编号前5位=10140 且非缺考/弃考/未参加者；
     统考录取=一志愿拟录取名单人数（全部 10140 开头）；调剂批次页面/行一律剔除。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, html_tables, parse_xlsx_rows,
                      parse_pdf_tables, pdf_text_lines, emit_migration, out_json)


def parse_xlsx_all(path):
    """所有 sheet 的表。"""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = []
    for ws in wb.worksheets:
        rows = []
        for r in ws.iter_rows(values_only=True):
            cells = [('' if v is None else str(v).strip()) for v in r]
            if any(cells):
                rows.append(cells)
        if rows:
            out.append(rows)
    return out

SCHOOL = '辽宁大学'
CODE = '10140'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

ADMIT_URL = 'https://grs.lnu.edu.cn/2026ssyzymd.pdf'
TIAOJI_URL = 'https://grs.lnu.edu.cn/2026tjnlqmd.pdf'

# (college, url, kind)  kind: html_inline | attach_page | file
SOURCES = [
    ('经济学院', 'https://econ.lnu.edu.cn/info/1040/3180.htm', 'html_inline'),
    ('经济学院', 'https://econ.lnu.edu.cn/info/1040/3186.htm', 'html_inline'),
    ('经济学院', 'https://econ.lnu.edu.cn/info/1040/3189.htm', 'html_inline'),
    ('金融与贸易学院', 'https://jmxy.lnu.edu.cn/__local/E/4F/7A/890CAC7D043D5A79B72F7592F52_4F50EC36_4B60.xlsx', 'file'),
    ('艺术学院', 'https://ysxy.lnu.edu.cn/__local/0/B3/E5/5FE33D8B3AF49C9970D643FAE14_AD9F9D23_28C0.xlsx', 'file'),
    ('广播电视学院', 'https://gd.lnu.edu.cn/__local/7/DA/32/DEA76A5A5253FD8A8DD68A79190_A51B6257_8C22.pdf', 'file'),
    ('历史学部', 'https://lsxb.lnu.edu.cn/__local/9/F0/DD/28E2FA1BD935B0CC840639F141D_D56ED2AF_17049.pdf', 'file'),
    ('哲学院', 'https://phil.lnu.edu.cn/__local/7/65/D8/FB9326DBDA1C2DD985C9C40E771_8B42453C_BD80.pdf', 'file'),
    ('纪检监察学院', 'https://jjjcxy.lnu.edu.cn/__local/6/C8/F9/F3C3DC21A2E801FF263D5FF4A0F_23420068_EB9F.pdf', 'file'),
    ('纪检监察学院', 'https://jjjcxy.lnu.edu.cn/__local/4/BB/C8/A387301B51FCF20B0756F726723_1A930D1D_126D6.pdf', 'file'),
    ('商学院', 'https://coba.lnu.edu.cn/info/1173/4811.htm', 'attach_page'),
    ('商学院', 'https://coba.lnu.edu.cn/info/1199/4810.htm', 'attach_page'),
    ('化学院', 'https://chem.lnu.edu.cn/info/13616/66539.htm', 'attach_page'),
    ('化学院', 'https://chem.lnu.edu.cn/info/13616/66550.htm', 'attach_page'),
    ('化学院', 'https://chem.lnu.edu.cn/info/13616/66554.htm', 'attach_page'),
    ('化学院', 'https://chem.lnu.edu.cn/info/13616/66557.htm', 'attach_page'),
    ('药学院', 'https://yxy.lnu.edu.cn/info/10694/77135.htm', 'attach_page'),
    ('哲学院', 'https://phil.lnu.edu.cn/info/11833/64109.htm', 'attach_page'),
    ('公共管理学院', 'https://pm.lnu.edu.cn/info/14259/70154.htm', 'attach_page'),
    ('法学院', 'https://law.lnu.edu.cn/info/1093/2693.htm', 'attach_page'),
    ('法学院', 'https://law.lnu.edu.cn/info/1093/2701.htm', 'attach_page'),
    ('法学院', 'https://law.lnu.edu.cn/__local/4/91/7E/9162EE43EDE9A4F14F4EA62D156_FC3B19EA_44A6.xlsx', 'file'),
    ('数学与统计学院', 'https://ms.lnu.edu.cn/info/1034/1696.htm', 'attach_page'),
    ('药学院', 'https://yxy.lnu.edu.cn/info/10694/77150.htm', 'attach_page'),
    ('生命科学院', 'https://lifesci.lnu.edu.cn/info/9743/65476.htm', 'attach_page'),
    ('信息学部', 'https://sist.lnu.edu.cn/info/12675/2151.htm', 'attach_page'),
    ('文学院', 'https://chinese.lnu.edu.cn/info/10251/71717.htm', 'attach_page'),
    ('马克思主义学院', 'https://marx.lnu.edu.cn/info/1008/2643.htm', 'attach_page'),
    ('环境学院', 'https://envi.lnu.edu.cn/info/10594/64455.htm', 'attach_page'),
    ('物理学院', 'https://phys.lnu.edu.cn/info/10301/67853.htm', 'attach_page'),
    ('新闻与传播学院', 'https://xwycb.lnu.edu.cn/info/14083/64701.htm', 'attach_page'),
    ('国际教育学院', 'https://ie.lnu.edu.cn/info/10594/2256.htm', 'attach_page'),
    ('国际经济政治学院', 'https://gjgx.lnu.edu.cn/info/12685/71771.htm', 'attach_page'),
]

# 学院别名（复试端页面名 → 拟录取名单院系所名）
COLLEGE_ALIAS = {'广播电视学院': '广播影视学院'}

CAND_RE = re.compile(r'\b(\d{15})\b')
SKIP_NOTE = ('缺考', '弃考', '未参加', '放弃')


def cache_name(url, ext=''):
    import hashlib
    h = hashlib.md5(url.encode()).hexdigest()[:8]
    base = url.rstrip('/').split('/')[-1].split('?')[0] or 'index'
    return re.sub(r'[^\w\-.]', '_', base)[:60] + '_' + h + ext


def sniff_ext(content):
    if content[:4] == b'%PDF':
        return '.pdf'
    if content[:2] == b'PK':
        return '.xlsx'
    if content[:8] == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1':
        return '.xls'
    return '.html'


def load(url, ext=''):
    """下载并按内容魔数定扩展名缓存。返回 (content, path)"""
    import glob as _g
    stem = os.path.join(RAW, cache_name(url))
    hits = _g.glob(stem + '.*') + ([stem] if os.path.exists(stem) else [])
    if hits:
        with open(hits[0], 'rb') as f:
            return f.read(), hits[0]
    last = None
    for i in range(3):
        try:
            c = fetch(url)
            e = ext or sniff_ext(c)
            p = save_raw(SCHOOL, cache_name(url, e), c)
            return c, p
        except Exception as e2:
            last = e2
            time.sleep(2)
    raise last


def parse_admit_pdf(path):
    """文本流解析全校拟录取 PDF → {(college, code, major, direction): count}"""
    toks = [ln for _, ln in pdf_text_lines(path)]
    groups = {}
    i, n = 0, len(toks)
    n_rows = 0
    while i < n:
        m = CAND_RE.fullmatch(toks[i])
        if not m:
            i += 1
            continue
        cand = toks[i]
        # 找类别/学习方式锚点
        j = i + 1
        anchor = None
        while j < min(i + 20, n):
            if toks[j] in ('定向', '非定向') and j + 1 < n and toks[j + 1] in ('全日制', '非全日制'):
                anchor = j
                break
            j += 1
        if anchor is None:
            i += 1
            continue
        seg = toks[i + 1:anchor]  # name 院系码 院系名 专业码 专业名 方向码 方向名 初试 复试 总分
        direction = toks[anchor + 1]
        if len(seg) >= 8:
            college = seg[2]
            code = seg[3]
            major = seg[4]
            key = (college, code, major, direction)
            groups[key] = groups.get(key, 0) + 1
            n_rows += 1
        i = anchor + 2
    print(f'  admit pdf rows={n_rows} groups={len(groups)}')
    return groups


def rows_from_table(tbl):
    """统一复试成绩表 → [(cand, major, skip)]"""
    out = []
    hi = None
    for r_i, row in enumerate(tbl[:6]):
        joined = ''.join(row)
        if '考生编号' in joined and '复试' in joined:
            hi = r_i
            break
    if hi is None:
        return out
    hdr = [re.sub(r'\s+', '', c) for c in tbl[hi]]
    def col(*kws):
        for j, h in enumerate(hdr):
            if any(k in h for k in kws):
                return j
        return None
    ci_major = col('专业名称', '复试专业', '报考专业')
    ci_fs = col('复试成绩', '复试考核成绩', '复试总分')
    ci_note = col('备注', '说明')
    for row in tbl[hi + 1:]:
        joined = ' '.join(row)
        m = CAND_RE.search(joined)
        if not m:
            continue
        fs_v = re.sub(r'\s+', '', row[ci_fs]) if ci_fs is not None and ci_fs < len(row) else ''
        note = re.sub(r'\s+', '', row[ci_note]) if ci_note is not None and ci_note < len(row) else ''
        major = re.sub(r'\s+', '', row[ci_major]) if ci_major is not None and ci_major < len(row) else ''
        skip = any(k in fs_v + note for k in SKIP_NOTE) or '不合格' in note and '加试' not in note
        if fs_v and not re.fullmatch(r'\d+(\.\d+)?', fs_v) and any(k in fs_v for k in SKIP_NOTE):
            skip = True
        out.append((m.group(1), major, skip))
    return out


def rows_from_pdf_text(path):
    """PDF 文本流兜底：[序号 专业 方向 编号 姓名 初试 复试 总成绩 备注?]。
    解决 find_tables 跨页丢行问题。"""
    toks = [ln for _, ln in pdf_text_lines(path)]
    out = []
    for i, t in enumerate(toks):
        m = CAND_RE.fullmatch(t)
        if not m:
            continue
        if i < 2 or i + 2 >= len(toks):
            continue
        major = re.sub(r'\s+', '', toks[i - 2])
        if not major or major.isdigit() or '专业' in major:
            continue
        fs_v = re.sub(r'\s+', '', toks[i + 2])
        skip = any(k in fs_v for k in SKIP_NOTE)
        out.append((t, major, skip))
    return out


def main():
    problems = []
    # 1) 录取端
    admit_path = os.path.join(RAW, '2026ssyzymd.pdf')
    if not os.path.exists(admit_path):
        save_raw(SCHOOL, '2026ssyzymd.pdf', fetch(ADMIT_URL))
    admit = parse_admit_pdf(admit_path)
    # 学院+专业 → (code, direction) 映射（admit 为准）
    amap = {}
    for (college, code, major, direction), cnt in admit.items():
        amap.setdefault((college, major), (code, direction))

    # 2) 复试端
    fushi = {}   # (college, major, is_pro) -> set(cand)；is_pro=专业学位标记(专硕/方向名推断)
    for college0, url, kind in SOURCES:
        college = COLLEGE_ALIAS.get(college0, college0)
        try:
            content, path = load(url)
        except Exception as e:
            problems.append(f'fetch失败 {url}: {e}')
            continue
        tables = []
        files = []
        if kind == 'html_inline':
            tables = html_tables(content.decode('utf-8', 'ignore'))
        elif kind == 'attach_page':
            html = content.decode('utf-8', 'ignore')
            links = re.findall(r'href="([^"]*(?:\.xlsx|\.xls|\.pdf|DownloadAttachUrl[^"]*))"', html, re.I)
            dom = re.match(r'(https?://[^/]+)', url).group(1)
            for lk in links:
                if lk.startswith('/'):
                    lk = dom + lk
                elif not lk.startswith('http'):
                    lk = url.rsplit('/', 1)[0] + '/' + lk
                files.append(lk)
        else:
            files = [url]
        file_blobs = []
        for fu in files:
            try:
                fc, fpath = load(fu)
            except Exception as e:
                problems.append(f'附件fetch失败 {fu}: {e}')
                continue
            ext = sniff_ext(fc)
            if ext == '.xlsx':
                tables.extend(parse_xlsx_all(fpath))
            elif ext == '.pdf':
                tables.extend(t for _, t in parse_pdf_tables(fpath))
                file_blobs.append((fu, fc, fpath))
            elif ext == '.html':
                tables.extend(html_tables(fc.decode('utf-8', 'ignore')))
            else:
                problems.append(f'未知附件类型(xls旧格式?) {fu}')
        n_all = n_1v = n_skip = 0
        parsed = []
        for tbl in tables:
            parsed.extend(rows_from_table(tbl))
        for fu, fc, fpath in file_blobs:
            if sniff_ext(fc) == '.pdf':
                parsed.extend(rows_from_pdf_text(fpath))  # 跨页续页兜底
        for cand, major, skip in parsed:
            n_all += 1
            if not cand.startswith(CODE):
                continue  # 调剂复试行剔除
            if skip:
                n_skip += 1
                continue
            n_1v += 1
            is_pro = '专硕' in major
            major = re.sub(r'[（(]专硕[）)]', '', major)
            fushi.setdefault((college, major, is_pro), set()).add(cand)
        print(f'  {college}: 表{len(tables)} 行{n_all} 一志愿有效{n_1v} 缺考跳过{n_skip} {url}')

    # 3) 汇总：以复试端 (college, major, is_pro) 找录取组。
    # 规则：同 (college,major) 只有一个复试条目时，录取端多组全部合并为一行
    # （如 软件工程学硕+专硕、会计全日制+非全 无法从复试表拆分）；
    # 有多个复试条目（如 环境工程 带"专硕"标记）时按 学硕/专硕 类别各取。
    admit_by_cm = {}
    for (college, code, major, direction), tongkao in admit.items():
        admit_by_cm.setdefault((college, major), []).append((code, direction, tongkao))
    agg = {}
    stats = {'fushi': 0, 'tongkao': 0}
    used = set()
    fushi_by_cm = {}
    for (college, major, is_pro), fset in fushi.items():
        fushi_by_cm.setdefault((college, major), []).append((is_pro, fset))
    for (college, major), entries in sorted(fushi_by_cm.items()):
        cands = admit_by_cm.get((college, major))
        major_key = major
        if not cands:
            for (c2, m2), v in admit_by_cm.items():
                if c2 == college and (m2 in major or major in m2):
                    cands = v
                    major_key = m2
                    break
        if not cands:
            problems.append(f'复试端有但录取端无对应组 {college} {major} 复试{sum(len(s) for _, s in entries)}')
            continue

        def is_pro_code(code):
            return len(code) >= 3 and code[2] == '5'

        def emit(pick, fset):
            code = '+'.join(sorted({c[0] for c in pick}))
            direction = '+'.join(sorted({c[1] for c in pick}))
            tongkao = sum(c[2] for c in pick)
            tf = len(fset)
            for c in pick:
                used.add((college, c[0], major_key, c[1]))
            if tf < tongkao:
                problems.append(f'复试<录取(不产出) {college} {code} {major_key} {direction} 复试{tf}/录取{tongkao}')
            else:
                agg[(college, code, major_key, direction)] = dict(
                    fushi=tf, luqu=tongkao, luqu_tiaoji=0, luqu_unknown_id=0)
            stats['fushi'] += tf
            stats['tongkao'] += tongkao

        if len(entries) == 1:
            emit(cands, entries[0][1])
        else:
            for is_pro, fset in entries:
                cls = [c for c in cands if is_pro_code(c[0]) == is_pro]
                if not cls:
                    cls = cands
                emit(cls, fset)
    for (college, code, major, direction), tongkao in sorted(admit.items()):
        if (college, code, major, direction) not in used:
            problems.append(f'复试端缺失 {college} {code} {major} {direction} 录取{tongkao}')

    scope = ('复试端=各学院2026年硕士研究生复试成绩公示(24个页面/附件),仅计考生编号前5位=10140的一志愿行,'
             '剔除备注/成绩列为缺考/弃考/未参加者;调剂批次页面及调剂考生(编号非10140)不计入。'
             '录取端=辽宁大学2026年硕士研究生招生考试拟录取考生名单(一志愿)(grs.lnu.edu.cn/2026ssyzymd.pdf),'
             '全部为10140开头一志愿统考录取;调剂拟录取名单(2026tjnlqmd.pdf)不纳入统考录取。'
             '部分学院(外国语学院/新华国际商学院/日本研究所/哲学院一志愿等)复试成绩页未检索到,见 problems。')
    MIG_NO = 130  # 分配号段 0130-0139
    source_meta = dict(site='grs.lnu.edu.cn',
                       label='辽宁大学2026年拟录取名单(一志愿)+各学院复试成绩公示',
                       article_url=ADMIT_URL,
                       title='辽宁大学2026年硕士研究生招生考试拟录取考生名单(一志愿)/各学院2026年硕士研究生复试成绩',
                       file='2026ssyzymd.pdf')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO,
                             scope_extra=scope)
    print('migration:', path, n, 'rows')
    log_source(SCHOOL, [
        f'{ADMIT_URL} | 全校拟录取名单(一志愿) | {sum(admit.values())}人',
        f'{TIAOJI_URL} | 全校拟录取名单(调剂,未用于统考录取) |',
    ] + [f'{u} | {c}复试成绩' for c, u, _ in SOURCES])
    out_json(SCHOOL, dict(stats=stats, groups=len(agg),
                          rows=[dict(college=k[0], code=k[1], major=k[2], direction=k[3], **v)
                                for k, v in sorted(agg.items())],
                          problems=problems))
    print('PROBLEMS:', len(problems))
    for p in problems:
        print('  !', p)


if __name__ == '__main__':
    main()
