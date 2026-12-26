# -*- coding: utf-8 -*-
"""华侨大学 2026 复录比推算（定制适配器）
来源: 研招网汇总页 https://yjszs.hqu.edu.cn/info/1013/3599.htm
      《华侨大学2026年硕士复试调剂录取查询、咨询及申诉方式（分学院）》给出33个学院
      招生栏目; 各学院栏目(VSB)内「2026…复试成绩/总成绩…」文章附 virtual_attach_file.vsb PDF。
口径: 一志愿两端一致——仅取考生编号前5位=10385的行(调剂生考号为外校前缀,自动剔除);
      复试剔除 缺考/弃考/未参加/放弃 行; 录取=备注含'拟录取'且不含'不予录取';
      专业取 录取/调剂/报考/一志愿专业代码列(优先级序)。admit-only名单文章不纳入。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables,
                      parse_xlsx_rows, emit_migration, out_json)

SCHOOL = '华侨大学'
CODE = '10385'
MIG_NO = 94
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

CENTRAL = 'https://yjszs.hqu.edu.cn/info/1013/3599.htm'
COLS = {
    'https://spsd.hqu.edu.cn/yjsjy/zsxx.htm': '哲学与社会发展学院',
    'https://sef.hqu.edu.cn/rcpy/zsjy.htm': '经济与金融学院',
    'https://sta-iqe.hqu.edu.cn/yjsjy/zsxx.htm': '数量经济与统计研究院',
    'https://law.hqu.edu.cn/fsjy/yjszs.htm': '法学院',
    'https://cir.hqu.edu.cn/yjsjy/yjszs.htm': '国际关系学院',
    'https://mkszy.hqu.edu.cn/zszp/zsgz.htm': '马克思主义学院',
    'https://rigcas.hqu.edu.cn/rcpy/zspy.htm': '华侨华人与区域国别研究院',
    'https://tyxy.hqu.edu.cn/yjsjy/zsxx.htm': '体育学院',
    'https://hwxy.hqu.edu.cn/tzgg.htm': '华文学院',
    'https://wxy.hqu.edu.cn/yjsjy.htm': '文学院',
    'https://flc.hqu.edu.cn/yjsjy/zsxx.htm': '外国语学院',
    'https://sjc.hqu.edu.cn/index/tzgg.htm': '新闻与传播学院',
    'https://maths.hqu.edu.cn/yjsjy/zsxx.htm': '数学科学学院',
    'https://sbm.hqu.edu.cn/yjsjx/zsxx.htm': '医学院',
    'https://med.hqu.edu.cn/yjsjy1/zsxx.htm': '机电及自动化学院',
    'https://clxy.hqu.edu.cn/yjsjy/zsxx.htm': '材料科学与工程学院',
    'https://eee.hqu.edu.cn/yjsjy/zsxx.htm': '信息科学与工程学院',
    'https://cst.hqu.edu.cn/yjsjy/zsxx.htm': '计算机科学与技术学院',
    'https://gxy.hqu.edu.cn/yjsjy/zsxx.htm': '工学院',
    'https://jzxy.hqu.edu.cn/yjsjy/zsxx.htm': '建筑学院',
    'https://civil.hqu.edu.cn/yjssw/zsgl.htm': '土木工程学院',
    'https://hgxy.hqu.edu.cn/zsxx/ssyjszs.htm': '化工学院',
    'https://ime.hqu.edu.cn/rcpy/yjszs.htm': '制造工程研究院',
    'https://ggxy.hqu.edu.cn/zsjy/yjszs.htm': '工商管理学院',
    'https://lyxy.hqu.edu.cn/yjs/zsxx.htm': '旅游学院',
    'https://mem.hqu.edu.cn/zsxx/fsxx.htm': 'MEM教育中心',
    'https://mpacc.hqu.edu.cn/zsxx.htm': 'MPAcc教育中心',
    'https://mba.hqu.edu.cn/zsdt1/zsxx.htm': 'MBA教育中心',
    'https://mpa.hqu.edu.cn/': 'MPA教育中心',
    'https://mta.hqu.edu.cn/zslq/fsxx.htm': 'MTA教育中心',
    'https://cfa.hqu.edu.cn/jxgz/yjs.htm': '美术学院',
    'https://mdc.hqu.edu.cn/yjsjy.htm': '音乐舞蹈学院',
}

# 直接附件PDF(一志愿双端成绩表, 文章已下架但附件仍可下载, 经搜索引擎快照确认标题与内容)
DIRECT_PDFS = {
    '法学院': 'https://law.hqu.edu.cn/virtual_attach_file.vsb?afc=fL8lkiol-YUm7bnRRUinmCsnl-iM4n7RUN-YLzV2LmrkM7C0gihFp2hmCIa0LYh2okyYnShRnmW7UmvsLRAVUmWfMzV2Ll-8M8LDU8r2oRAFLmn2LzrfL8VFLmC8UNCJv2nto4OeoDPA6YhXptQ0g47aMmC0LzlPMzvJqdVnx',
    'MPAcc教育中心': 'https://mpacc.hqu.edu.cn/virtual_attach_file.vsb?afc=2nNMdfnlM7nmf7U-mU8Mm7PoRLZUmnWfUlQ7M7l8nm67M4-0gihFp2hmCIa0LkyDMYy4MkyaMNUsLzrkM7LPoRnRnmnRUmNanRUaMN-aU8rFL4NDLzNiLRAFLmWRM4-Jv2nto4OeoDiaCIMmgDTJQty0LzG4oSy4LR7agtA8pUHcc',
}

CAND_RE = re.compile(r'\b(\d{15})\b')
CODE_RE = re.compile(r'^\d{6}$|^\d{5}[A-Z]$')
SKIP_NOTE = ('缺考', '弃考', '未参加', '放弃')
TITLE_NO = ('博士', '硕博', '推免', '澳门', '港澳台', '工作办法', '实施方案', '细则',
            '分数线', '复试名单', '资格审查', '体检', '申诉')
ART_RE = re.compile(r'href="([^"]*info/\d+/\d+\.htm)"[^>]*(?:title="([^"]*)")?[^>]*>([\s\S]{0,120}?)</a>')
VSB_RE = re.compile(r'(?:href="|file=)([^";]*virtual_attach_file\.vsb[^";]*)')


def cache_path(url, ext='.html'):
    fn = re.sub(r'[^\w]+', '_', url)[-110:] + ext
    return os.path.join(RAW, fn)


def get(url, ext='.html', tries=2, binary=False):
    p = cache_path(url, ext)
    if os.path.exists(p):
        return open(p, 'rb').read() if binary else open(p, encoding='utf-8', errors='ignore').read()
    err = None
    for i in range(tries + 1):
        try:
            b = fetch(url)
            open(p, 'wb').write(b)
            time.sleep(0.7)
            return b if binary else b.decode('utf-8', 'ignore')
        except Exception as e:
            err = e
            time.sleep(4 * (i + 1))
    raise err


def norm_url(base, href):
    from urllib.parse import urljoin
    return urljoin(base, href)


def discover(col_url):
    """栏目分页扫描 → [(article_url, title)]"""
    arts = {}
    for n in range(6):
        url = col_url if n == 0 else re.sub(r'\.htm$', f'/{n}.htm', col_url)
        if url == col_url and n > 0:
            break
        try:
            t = get(url, tries=1)
        except Exception:
            break
        found = 0
        for m in ART_RE.finditer(t):
            href, ti, txt = m.groups()
            title = re.sub(r'<[^>]+>|\s+', '', ti or txt)
            if '2026' not in title:
                continue
            if not ('复试' in title or '成绩' in title or '拟录取' in title):
                continue
            if any(k in title for k in TITLE_NO):
                continue
            arts[norm_url(url, href)] = title
            found += 1
        if found == 0 and n >= 1:
            break
    return list(arts.items())


def tables_from_bytes(b, url):
    """按内容嗅探 → list[table]"""
    if b[:4] == b'%PDF':
        p = cache_path(url, '.pdf')
        if not os.path.exists(p):
            open(p, 'wb').write(b)
        return [t for _, t in parse_pdf_tables(p)]
    if b[:2] == b'PK':
        p = cache_path(url, '.xlsx')
        if not os.path.exists(p):
            open(p, 'wb').write(b)
        rows = parse_xlsx_rows(p)
        return [rows] if rows else []
    if b[:4] == b'\xd0\xcf\x11\xe0':
        import xlrd
        wb = xlrd.open_workbook(file_contents=b)
        out = []
        for sh in wb.sheets():
            tb = [[str(sh.cell_value(r, c)).strip() for c in range(sh.ncols)]
                  for r in range(sh.nrows)]
            out.append([r for r in tb if any(r)])
        return out
    if b[:200].lstrip()[:1] == b'<':
        from pipeline import html_tables
        return html_tables(b.decode('utf-8', 'ignore'))
    return []


def pick_col(hdr, *kws):
    for k, h in enumerate(hdr):
        if any(w in h for w in kws):
            return k
    return None


def parse_tables(tbs, college):
    rows = []
    last_hdr = None
    for tb in tbs:
        hi = None
        for i, r in enumerate(tb[:6]):
            j = ''.join(r)
            if '考生编号' in j:
                hi = i
                break
        if hi is None:
            if last_hdr is not None and tb and abs(len(tb[0]) - len(last_hdr)) <= 2:
                hdr, n, start = last_hdr, len(last_hdr), 0
            else:
                continue
        else:
            hdr = [re.sub(r'\s+', '', c) for c in tb[hi]]
            n = len(hdr)
            start = hi + 1
            last_hdr = hdr
        ci_code = None
        for kws in (('录取专业代码',), ('调剂专业代码',), ('报考专业代码', '一志愿专业代码'),
                    ('专业代码',)):
            ci_code = pick_col(hdr, *kws)
            if ci_code is not None:
                break
        ci_name = None
        for kws in (('录取专业名称',), ('调剂专业名称',), ('报考专业名称', '一志愿专业名称'),
                    ('专业名称',)):
            ci_name = pick_col(hdr, *kws)
            if ci_name is not None:
                break
        ci_note = pick_col(hdr, '备注')
        ci_dir = pick_col(hdr, '学习形式', '学习方式')
        ci_nm = pick_col(hdr, '姓名')
        for r in tb[start:]:
            r = list(r) + [''] * (n - len(r))
            joined = ' '.join(r)
            m = CAND_RE.search(joined)
            if not m:
                continue
            cand = m.group(1)
            if not cand.startswith(CODE):
                continue  # 只要一志愿(本校前缀)
            if any(k in joined for k in SKIP_NOTE):
                continue
            code = re.sub(r'\s+', '', r[ci_code]) if ci_code is not None else ''
            if not CODE_RE.match(code):
                code = ''
            major = re.sub(r'\s+', '', r[ci_name]) if ci_name is not None else ''
            note = re.sub(r'\s+', '', r[ci_note]) if ci_note is not None else joined
            dir_v = re.sub(r'\s+', '', r[ci_dir]) if ci_dir is not None else ''
            direction = '非全日制' if '非全' in dir_v else ('全日制' if '全' in dir_v else '')
            name = re.sub(r'\s+', '', r[ci_nm]) if ci_nm is not None else ''
            admit = ('拟录取' in note) and ('不予录取' not in note) and ('不录取' not in note)
            base = dict(college=college, code=code, major=major, direction=direction,
                        cand=cand, name=name)
            rows.append(dict(base, kind='复试', note=''))
            if admit:
                rows.append(dict(base, kind='拟录取', note=''))
    return rows


def main():
    all_rows, problems, stats = [], [], {}
    for college, u in DIRECT_PDFS.items():
        try:
            b = get(u, ext='.bin', tries=2, binary=True)
            rows = parse_tables(tables_from_bytes(b, u), college)
        except Exception as e:
            problems.append(f'直取附件失败 {college}: {e}')
            continue
        nf = sum(1 for r in rows if r['kind'] == '复试')
        na = sum(1 for r in rows if r['kind'] == '拟录取')
        stats[college] = dict(articles=1, used=1 if rows else 0, fushi=nf, admit=na)
        all_rows.extend(rows)
        print(f'{college}: 直取PDF 一志愿复试{nf} 录取{na}')
    for col_url, college in COLS.items():
        if college in stats:
            continue
        try:
            arts = discover(col_url)
        except Exception as e:
            problems.append(f'栏目抓取失败 {college} {col_url}: {e}')
            continue
        nf = na = used = 0
        for au, title in arts:
            try:
                t = get(au, tries=1)
            except Exception as e:
                problems.append(f'文章抓取失败 {college} {au}: {e}')
                continue
            att = []
            for m in VSB_RE.finditer(t):
                from urllib.parse import unquote
                u = unquote(m.group(1))
                if u.startswith('/'):
                    u = 'https://' + au.split('/')[2] + u
                att.append(u)
            att = list(dict.fromkeys(att))
            if not att:
                # 文章内嵌表格直接解析
                from pipeline import html_tables
                rows = parse_tables(html_tables(t), college)
            else:
                rows = []
                for u in att:
                    try:
                        b = get(u, ext='.bin', tries=1, binary=True)
                    except Exception as e:
                        problems.append(f'附件失败 {college} {u[:60]}: {e}')
                        continue
                    rows.extend(parse_tables(tables_from_bytes(b, u), college))
            if rows:
                used += 1
                nf += sum(1 for r in rows if r['kind'] == '复试')
                na += sum(1 for r in rows if r['kind'] == '拟录取')
                all_rows.extend(rows)
        stats[college] = dict(articles=len(arts), used=used, fushi=nf, admit=na)
        print(f'{college}: 文章{len(arts)} 有效{used} 一志愿复试{nf} 录取{na}')
    if not all_rows:
        out_json(SCHOOL, dict(stats=stats, problems=problems), name='失败.json')
        print('NO ROWS')
        return
    agg, seen = {}, set()
    for r in all_rows:
        key = (r['college'], r.get('code', ''), r.get('major', ''), r.get('direction', ''))
        a = agg.setdefault(key, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0,
                                 'luqu_unknown_id': 0})
        dk = (r['kind'], r['cand'], key)
        if dk in seen:
            continue
        seen.add(dk)
        if r['kind'] == '复试':
            a['fushi'] += 1
        else:
            a['luqu'] += 1
    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    for k in [k for k, a in agg.items() if a['luqu'] > a['fushi']]:
        problems.append(f'录取>复试 {k} {agg[k]}')
        del agg[k]
    scope = (f'复录比=一志愿复试人数÷一志愿录取。来源=研招网分学院查询页所列33个学院站点'
             f'2026年硕士复试成绩/总成绩公示(附件PDF),仅取考生编号前5位=10385的一志愿考生'
             f'(两端一致),剔除缺考/弃考/未参加/放弃行;录取=备注含拟录取(不含不予录取)。'
             f'复试{tf}/一志愿录取{tl}。')
    source_meta = dict(site='yjszs.hqu.edu.cn',
                       label='华侨大学2026年硕士复试调剂录取查询（分学院）及各学院复试成绩公示',
                       article_url=CENTRAL,
                       title='华侨大学2026年硕士复试成绩及拟录取结果公示(学院级)',
                       file='复录比管线/原始件/华侨大学/')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    log_source(SCHOOL, [f'{CENTRAL} mig {MIG_NO:04d} rows {n}'] +
                       [f'{c}: {s}' for c, s in stats.items()])
    out_json(SCHOOL, dict(stats=stats, problems=problems,
                          totals={'fushi': tf, 'admit': tl}, mig=MIG_NO, rows=n))
    print('TOTAL 复试', tf, '录取', tl, 'migration:', path, n, 'rows')
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
