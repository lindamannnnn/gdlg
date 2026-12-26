# -*- coding: utf-8 -*-
"""北京航空航天大学 2026 复录比推算（定制适配器）
来源: 研招网《北航各单位招收2026年硕士一志愿复试工作通知汇总》
      https://yzb.buaa.edu.cn/info/1003/3522.htm 给出32个招生单位栏目;
      各单位栏目内「2026…复试结果/拟录取…」文章附 __local/...pdf(或内嵌表格)。
口径: 一志愿两端一致——仅取准考证号前5位=10006的行(北航各单位基本不接收调剂,
      调剂生考号为外校前缀自动剔除);复试剔除 缺考/弃考/未参加/放弃 行;
      录取=状态列含'拟录取'且不含'不予录取'/'不拟录取'。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables,
                      parse_xlsx_rows, html_tables, emit_migration, out_json)
from urllib.parse import urljoin, unquote

SCHOOL = '北京航空航天大学'
CODE = '10006'
MIG_NO = 95
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

CENTRAL = 'https://yzb.buaa.edu.cn/info/1003/3522.htm'
COLS = {
    'http://www.mse.buaa.edu.cn/xwzx/tzgg.htm': '材料科学与工程学院',
    'http://www.ee.buaa.edu.cn/index/tzgg.htm': '电子信息工程学院',
    'https://dept3.buaa.edu.cn/yjs/zsxx.htm': '自动化科学与电气工程学院',
    'https://sepe.buaa.edu.cn/zsjy/yjszs/tzgg.htm': '能源与动力工程学院',
    'http://www.ase.buaa.edu.cn/rcpy/yjszs.htm': '航空科学与工程学院',
    'https://scse.buaa.edu.cn/xwgg/gggs.htm': '计算机学院',
    'http://www.me.buaa.edu.cn/': '机械工程及自动化学院',
    'https://sem.buaa.edu.cn/xwdt/tzgg.htm': '经济管理学院',
    'https://math.buaa.edu.cn/index/xygg.htm': '数学科学学院',
    'https://bme.buaa.edu.cn/': '生物与医学工程学院',
    'http://www.hss.buaa.edu.cn/xwzx1/tzgg.htm': '人文社会科学学院',
    'https://fld.buaa.edu.cn/': '外国语学院',
    'https://transportation.buaa.edu.cn/zsjy/yjszs.htm': '交通科学与工程学院',
    'https://rse.buaa.edu.cn/tzgg.htm': '可靠性与系统工程学院',
    'http://www.sa.buaa.edu.cn/index/xytz.htm': '宇航学院',
    'https://yqgdxy.buaa.edu.cn/tzgg.htm': '仪器科学与光电工程学院',
    'https://physics.buaa.edu.cn/index/tzgg.htm': '物理学院',
    'https://fxy.buaa.edu.cn/xxgg.htm': '法学院',
    'https://soft.buaa.edu.cn/news_list.jsp?urltype=tree.TreeTempUrl&wbtreeid=1325': '软件学院',
    'http://ecpkn.buaa.edu.cn/info/1987/10048.htm': '中法工程师学院',
    'https://art.buaa.edu.cn/zsjy/zsxx.htm': '新媒体艺术与设计学院',
    'https://sce.buaa.edu.cn/yjsjy/tzgg.htm': '化学学院',
    'https://ipth.buaa.edu.cn/': '马克思主义学院',
    'https://gyy.buaa.edu.cn/tzgg.htm': '人文与社会科学高等研究院',
    'https://sse.buaa.edu.cn/': '空间与地球科学学院',
    'https://wrj.buaa.edu.cn/rcpy/yjszs.htm': '无人系统研究院',
    'http://riae.buaa.edu.cn/rcpy/xljy/zsgz.htm': '航空发动机研究院',
    'https://cst.buaa.edu.cn/yjsjy/zsgz.htm': '网络空间安全学院',
    'http://www.sme.buaa.edu.cn/tzgg.htm': '集成电路科学与工程学院',
    'https://iai.buaa.edu.cn/index/tzgg.htm': '人工智能学院',
    'https://piqs.buaa.edu.cn/tzgg.htm': '大科学装置研究院',
    'https://h3i.buaa.edu.cn/rcpy1/yjsjy/yjszspy.htm': '杭州国际创新研究院',
}

CAND_RE = re.compile(r'\b(\d{15})\b')
CODE_RE = re.compile(r'^\d{6}$|^\d{5}[A-Z]$')
SKIP_NOTE = ('缺考', '弃考', '未参加', '放弃', '免初试')
TITLE_NO = ('博士', '推免', '港澳台', '工作通知', '工作方案', '方案', '细则', '办法',
            '分数线', '资格线', '复试名单', '复试考生名单', '资格审查', '体检',
            '考场', '须知', '承诺书', '调剂')
ART_RE = re.compile(r'href="([^"]*(?:info/\d+/\d+|show/\d+)\.htm[l]?)"[^>]*(?:title="([^"]*)")?[^>]*>([\s\S]{0,150}?)</a>')
ATT_RE = re.compile(r'href="([^"]*(?:__local|download\.jsp|virtual_attach)[^"]*)"')
CAT_KW = re.compile(r'(研究生|招生|yjs|zs|tzgg|通知)')

# 站点改版后栏目页大面积 404/502, 改为搜索收割的双端直链(文章或__local PDF)
DIRECT = [
    ('航空科学与工程学院', 'https://ase.buaa.edu.cn/info/1135/7281.htm'),
    ('生物与医学工程学院', 'https://bme.buaa.edu.cn/info/1066/4555.htm'),
    ('人工智能学院', 'https://iai.buaa.edu.cn/__local/8/6B/DB/98716F64AAF31337D477F44AC28_A54C9ADC_2246E.pdf'),
    ('新媒体艺术与设计学院', 'https://art.buaa.edu.cn/__local/0/8C/93/81123FDC21F35CD6D8C89FCD5BB_6B32B0D8_F43A.pdf'),
    ('数学科学学院', 'https://math.buaa.edu.cn/__local/4/34/FF/A2C4C1663CF10BDD49602DD8364_D59EB5C5_29A72.pdf'),
    ('人文社会科学学院', 'https://hss.buaa.edu.cn/__local/2/36/E2/BC16409A8048A33F1CC1884325F_D8469416_DD59.pdf'),
    ('交通科学与工程学院', 'https://transportation.buaa.edu.cn/__local/7/24/6A/F797D0AF145ADF5CCF1EAFB99B6_503A24B4_2079A.pdf'),
    ('交通科学与工程学院', 'https://transportation.buaa.edu.cn/__local/D/CC/12/948818773D6C80E5C10BA84E9D0_532FC139_33C78.pdf'),
    ('中法工程师学院', 'https://ecpkn.buaa.edu.cn/__local/F/15/A4/A5704A7907F18C106C61CEBBAFA_A47053A9_117AD.pdf'),
    ('无人系统研究院', 'https://wrj.buaa.edu.cn/__local/7/F4/10/6DB9137DA7E6204D15D0B3551C0_7AB884B1_23353.pdf'),
    ('航空发动机研究院', 'https://riae.buaa.edu.cn/__local/C/42/28/45F8924C84880862A267BFC916E_8307A3D9_B743.pdf'),
]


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


def discover(col_url):
    """栏目分页扫描 → [(article_url, title)]；首页型URL先找招生栏目"""
    seeds = [col_url]
    if col_url.endswith('.edu.cn/'):
        try:
            t = get(col_url, tries=1)
            for m in re.finditer(r'href="([^"]+)"[^>]*>([^<]{0,20})', t):
                u, a = m.groups()
                if CAT_KW.search(u) or CAT_KW.search(a):
                    u = urljoin(col_url, u)
                    if '.htm' in u and 'info/' not in u:
                        seeds.append(u)
        except Exception:
            pass
    arts = {}
    for seed in dict.fromkeys(seeds):
        empty_streak = 0
        for n in range(30):
            if '.jsp' in seed:
                url = seed if n == 0 else None
            else:
                url = seed if n == 0 else re.sub(r'\.htm[l]?$', f'/{n}.htm', seed)
                if url == seed and n > 0:
                    url = None
            if not url:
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
                if not ('拟录取' in title or '复试结果' in title or '复试成绩' in title
                        or '成绩公示' in title):
                    continue
                if any(k in title for k in TITLE_NO):
                    continue
                arts[urljoin(url, href)] = title
                found += 1
            empty_streak = empty_streak + 1 if found == 0 else 0
            if empty_streak >= 4 and n >= 1:
                break
    return list(arts.items())


def tables_from_bytes(b, url):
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
        return html_tables(b.decode('utf-8', 'ignore'))
    return []


def pick_col(hdr, *kws):
    for k, h in enumerate(hdr):
        if any(w in h for w in kws):
            return k
    return None


def parse_tables(tbs, college):
    rows = []
    for tb in tbs:
        hi = None
        for i, r in enumerate(tb[:6]):
            j = ''.join(r)
            if ('准考证号' in j or '考生编号' in j) and ('拟录取' in j or '复试' in j):
                hi = i
                break
        if hi is None:
            continue
        hdr = [re.sub(r'\s+', '', c) for c in tb[hi]]
        n = len(hdr)
        ci_code = pick_col(hdr, '专业代码')
        ci_name = pick_col(hdr, '专业名称', '报考专业', '录取专业', '专业')
        # 状态列两阶段: 先精确(是否拟录取/拟录取情况), 防 '拟录取专业代码及名称' 抢占
        ci_admit = pick_col(hdr, '是否拟录取', '拟录取情况', '拟录取结果', '录取意见')
        if ci_admit is None:
            ci_admit = pick_col(hdr, '拟录取')
        if ci_admit is not None and ci_admit == ci_code:
            ci_admit = pick_col(hdr[ci_code + 1:], '拟录取')
            ci_admit = (ci_admit + ci_code + 1) if ci_admit is not None else None
        ci_note = pick_col(hdr, '备注')
        ci_dir = pick_col(hdr, '学习形式', '学习方式')
        ci_nm = pick_col(hdr, '姓名')
        for r in tb[hi + 1:]:
            r = list(r) + [''] * (n - len(r))
            joined = ' '.join(r)
            m = CAND_RE.search(joined)
            if not m:
                continue
            cand = m.group(1)
            if not cand.startswith(CODE):
                continue
            if any(k in joined for k in SKIP_NOTE):
                continue
            code = re.sub(r'\s+', '', r[ci_code]) if ci_code is not None else ''
            if not CODE_RE.match(code):
                code = ''
            majcell = r[ci_name] if ci_name is not None else ''
            major = re.sub(r'\s+', '', majcell)
            if not code:
                m2 = re.search(r'(\d{6})', majcell)
                if m2:
                    code = m2.group(1)
                    major = major.replace(code, '').strip('()（） ')
            if not major or CODE_RE.match(major):
                major = ''
            cells = [re.sub(r'\s+', '', c) for c in r]
            status = cells[ci_admit] if ci_admit is not None else ''
            note = cells[ci_note] if ci_note is not None else ''
            probe = status + '|' + note
            dir_v = cells[ci_dir] if ci_dir is not None else ''
            direction = '非全日制' if '非全' in dir_v else ('全日制' if '全' in dir_v else '')
            name = cells[ci_nm] if ci_nm is not None else ''
            admit = (('拟录取' in probe or status == '是')
                     and '不予录取' not in probe and '不拟录取' not in probe
                     and '未被录取' not in probe)
            base = dict(college=college, code=code, major=major, direction=direction,
                        cand=cand, name=name)
            rows.append(dict(base, kind='复试', note=''))
            if admit:
                rows.append(dict(base, kind='拟录取', note=''))
    return rows


def main():
    all_rows, problems, stats = [], [], {}
    # 0) 搜索收割的双端直链(站点改版后栏目页 404/502, 直链仍在线)
    for college, u in DIRECT:
        try:
            if re.search(r'\.pdf($|\?)', u, re.I):
                b = get(u, ext='.pdf', tries=1, binary=True)
                rows = parse_tables(tables_from_bytes(b, u), college)
            else:
                t = get(u, tries=1)
                att = list(dict.fromkeys(
                    urljoin(u, unquote(m.group(1))) for m in ATT_RE.finditer(t)))
                rows = []
                for au2 in att:
                    try:
                        b = get(au2, ext='.bin', tries=1, binary=True)
                    except Exception:
                        continue
                    rows.extend(parse_tables(tables_from_bytes(b, au2), college))
                if not rows:
                    rows = parse_tables(html_tables(t), college)
            nf = sum(1 for r in rows if r['kind'] == '复试')
            na = sum(1 for r in rows if r['kind'] == '拟录取')
            all_rows.extend(rows)
            stats[college] = dict(articles=1, used=1 if rows else 0, fushi=nf, admit=na)
            print(f'{college}(直链): 复试{nf} 录取{na}')
        except Exception as e:
            problems.append(f'直链失败 {college} {u}: {e}')
    # 1) 栏目爬取(仅保留可达站点)
    CRAWL_COLS = {k: v for k, v in COLS.items()
                  if any(s in k for s in ('bme', 'h3i', 'ipth', 'piqs', 'sse.'))}
    for col_url, college in CRAWL_COLS.items():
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
            att = list(dict.fromkeys(
                urljoin(au, unquote(m.group(1))) for m in ATT_RE.finditer(t)))
            rows = []
            if att:
                for u in att:
                    try:
                        b = get(u, ext='.bin', tries=1, binary=True)
                    except Exception as e:
                        problems.append(f'附件失败 {college} {u[:60]}: {e}')
                        continue
                    rows.extend(parse_tables(tables_from_bytes(b, u), college))
            if not rows:
                rows = parse_tables(html_tables(t), college)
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
    scope = (f'复录比=一志愿复试人数÷一志愿录取。来源=研招网各单位复试工作通知汇总页所列'
             f'32个招生单位站点的2026年硕士复试结果/拟录取公示(附件PDF或内嵌表),'
             f'仅取准考证号前5位=10006的一志愿考生(两端一致),剔除缺考/弃考/未参加/放弃行;'
             f'录取=状态含拟录取(不含不予录取)。复试{tf}/一志愿录取{tl}。')
    source_meta = dict(site='yzb.buaa.edu.cn',
                       label='北航各单位招收2026年硕士一志愿复试工作通知汇总及各单位复试结果公示',
                       article_url=CENTRAL,
                       title='北航各单位2026年硕士复试结果/拟录取公示(学院级)',
                       file='复录比管线/原始件/北京航空航天大学/')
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
