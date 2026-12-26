# -*- coding: utf-8 -*-
"""河南师范大学 2026 复录比推算
来源: 研招网汇总页 https://www.htu.edu.cn/yjszsw/2026/0402/c22965a378024/page.htm
     《河南师范大学2026年各学院(部、中心、实验室)一志愿复试结果汇总》→ 24个学院结果页
     (页面附件 /_upload/...pdf 双端成绩表)。
口径: 一志愿两端一致——仅取考生编号前5位=10476的行; 复试剔除 未参加/放弃/缺考 行;
     录取=录取结果/备注含'拟录取'且不含'不予录取/不录取/放弃'; 考生编号14~15位。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, parse_pdf_tables, html_tables, emit_migration, out_json, log_source

SCHOOL = '河南师范大学'
CODE = '10476'
MIG_NO = 101
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

CENTRAL = 'https://www.htu.edu.cn/yjszsw/2026/0402/c22965a378024/page.htm'
ARTICLES = [
    'https://www.htu.edu.cn/math/2026/0330/c1143a377523/page.htm',
    'https://www.htu.edu.cn/physics/2026/0330/c2223a377466/page.htm',
    'https://www.htu.edu.cn/hxxy/2026/0329/c3668a377410/page.htm',
    'https://www.htu.edu.cn/smkx/2026/0331/c3086a377639/page.htm',
    'https://www.htu.edu.cn/fl/2026/0331/c3410a377781/page.htm',
    'https://www.htu.edu.cn/pe/2026/0402/c2383a377975/page.htm',
    'https://www.htu.edu.cn/zgxy/2026/0330/c4987a377547/page.htm',
    'https://www.htu.edu.cn/cs/2026/0402/c1006a378019/page.htm',
    'https://www.htu.edu.cn/zwx/2026/0403/c2294a378242/page.htm',
    'https://www.htu.edu.cn/tjb/2026/0403/c2865a378240/page.htm',
    'https://www.htu.edu.cn/history/2026/0407/c873a378458/page.htm',
    'https://www.htu.edu.cn/meishu/2026/0401/c10592a377907/page.htm',
    'https://www.htu.edu.cn/fxy/2026/0329/c430a377398/page.htm',
    'https://www.htu.edu.cn/yyxy/2026/0330/c2774a377598/page.htm',
    'https://www.htu.edu.cn/sxy/2026/0331/c337a377659/page.htm',
    'https://www.htu.edu.cn/ggsw/2026/0403/c3163a378192/page.htm',
    'https://www.htu.edu.cn/hjxy/2026/0401/c10964a377954/page.htm',
    'https://www.htu.edu.cn/scxy/2026/0331/c6039a377776/page.htm',
    'https://www.htu.edu.cn/lyxy/2026/0402/c5940a378117/page.htm',
    'https://www.htu.edu.cn/CEEE/2026/0330/c14916a377479/page.htm',
    'https://www.htu.edu.cn/szb/2026/0404/c5604a378353/page.htm',
    'https://www.htu.edu.cn/clxy/2026/0329/c12278a377396/page.htm',
    'https://www.htu.edu.cn/lib/2026/0401/c20937a377909/page.htm',
    'https://www.htu.edu.cn/sklad/2026/0329/c19276a377411/page.htm',
]
# 学院名映射(路径前缀 → 学院); ggsw 等待标题确认
COLLEGE_MAP = {
    'math': '数学与统计学院', 'physics': '物理学院', 'hxxy': '化学化工学院',
    'smkx': '生命科学学院', 'fl': '外国语学院', 'pe': '体育学院',
    'zgxy': '政治与公共管理学院', 'cs': '计算机与信息工程学院', 'zwx': '文学院',
    'tjb': '教育学部', 'history': '历史文化学院', 'meishu': '美术学院',
    'fxy': '法学院', 'yyxy': '音乐舞蹈学院', 'sxy': '商学院',
    'ggsw': '公共管理学院', 'hjxy': '环境学院', 'scxy': '水产学院',
    'lyxy': '地理与旅游学院', 'CEEE': '光电工程学院', 'szb': '马克思主义学院',
    'clxy': '材料科学与工程学院', 'lib': '图书与档案信息中心',
    'sklad': '抗病毒性传染病创新药物全国重点实验室',
}

CAND_RE = re.compile(r'\b(10476\d{7,10})\b')  # 河师大考生编号为12位(10476+7位)
CODE_RE = re.compile(r'^\d{6}$|^\d{5}[A-Z]$')
SKIP_NOTE = ('缺考', '弃考', '未参加', '放弃')
ATT_RE = re.compile(r'href="([^"]*(?:_upload/[^"]*\.(?:pdf|xlsx?|docx?)|virtual_attach[^"]*))"',
                    re.I)


def cache_path(url, ext='.html'):
    fn = re.sub(r'[^\w]+', '_', url)[-110:] + ext
    return os.path.join(RAW, fn)


def get(url, ext='.html', binary=False):
    p = cache_path(url, ext)
    if os.path.exists(p):
        return open(p, 'rb').read() if binary else open(p, encoding='utf-8', errors='ignore').read()
    err = None
    for i in range(3):
        try:
            b = fetch(url)
            open(p, 'wb').write(b)
            time.sleep(0.6)
            return b if binary else b.decode('utf-8', 'ignore')
        except Exception as e:
            err = e
            time.sleep(3 * (i + 1))
    raise err


def tables_from_bytes(b, url):
    if b[:4] == b'%PDF':
        p = cache_path(url, '.pdf')
        if not os.path.exists(p):
            open(p, 'wb').write(b)
        return [t for _, t in parse_pdf_tables(p)]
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
    last_hdr = None
    for tb in tbs:
        hi = None
        for i, r in enumerate(tb[:6]):
            if '考生编号' in ''.join(r):
                hi = i
                break
        if hi is None:
            if last_hdr is not None and tb and abs(len(tb[0]) - len(last_hdr)) <= 3:
                hdr, start = last_hdr, 0
            else:
                continue
        else:
            hdr = [re.sub(r'\s+', '', c) for c in tb[hi]]
            start = hi + 1
            last_hdr = hdr
        n = len(hdr)
        ci_code = None
        for kws in (('录取专业代码',), ('拟录取专业代码',), ('专业代码',), ('专业码',)):
            ci_code = pick_col(hdr, *kws)
            if ci_code is not None:
                break
        ci_name = None
        for kws in (('拟录专业名称',), ('录取专业名称',), ('报考专业', '专业名称'), ('专业',)):
            ci_name = pick_col(hdr, *kws)
            if ci_name is not None:
                break
        ci_res = pick_col(hdr, '录取结果', '拟录取结果', '录取情况', '学院拟录取结论',
                          '拟录取意见', '录取结论', '拟录取结论', '录取意见')
        ci_note = pick_col(hdr, '备注')
        ci_dir = pick_col(hdr, '学习方式', '学习形式')
        for r in tb[start:]:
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
            major = re.sub(r'\s+', '', r[ci_name]) if ci_name is not None else ''
            res = re.sub(r'\s+', '', r[ci_res]) if ci_res is not None else ''
            note = re.sub(r'\s+', '', r[ci_note]) if ci_note is not None else ''
            dir_v = re.sub(r'\s+', '', r[ci_dir]) if ci_dir is not None else ''
            direction = '非全日制' if '非全' in dir_v else ('全日制' if '全' in dir_v else '')
            verdict = res + '|' + note
            admit = ('拟录取' in verdict or res == '是') and \
                    not any(k in verdict for k in ('不予录取', '不录取', '拟不录取', '放弃'))
            base = dict(college=college, code=code, major=major, direction=direction,
                        cand=cand)
            rows.append(dict(base, kind='复试'))
            if admit:
                rows.append(dict(base, kind='拟录取'))
    return rows


def main():
    all_rows, problems, stats = [], [], {}
    for au in ARTICLES:
        pref = au.split('/')[3]
        college = COLLEGE_MAP.get(pref, pref)
        try:
            t = get(au)
        except Exception as e:
            problems.append(f'文章抓取失败 {college} {au}: {e}')
            continue
        m = re.search(r'<title>(.*?)</title>', t, re.S)
        if m and college == pref:
            college = re.sub(r'[-_].*$', '', m.group(1)).strip()[:20]
        atts = list(dict.fromkeys(
            ('https://www.htu.edu.cn' + u if u.startswith('/') else u)
            for u in (ATT_RE.findall(t) +
                      re.findall(r'pdfsrc="([^"]+\.pdf)"', t))))
        rows = []
        if atts:
            for u in atts:
                try:
                    b = get(u, ext='.bin', binary=True)
                except Exception as e:
                    problems.append(f'附件失败 {college} {u[:60]}: {e}')
                    continue
                rows.extend(parse_tables(tables_from_bytes(b, u), college))
        else:
            rows = parse_tables(html_tables(t), college)
        nf = sum(1 for r in rows if r['kind'] == '复试')
        na = sum(1 for r in rows if r['kind'] == '拟录取')
        stats[college] = dict(atts=len(atts), fushi=nf, admit=na)
        all_rows.extend(rows)
        print(f'{college}: 附件{len(atts)} 一志愿复试{nf} 录取{na}')
    if not all_rows:
        out_json(SCHOOL, dict(stats=stats, problems=problems), name='失败.json')
        print('NO ROWS')
        return
    agg, seen = {}, set()
    for r in all_rows:
        key = (r['college'], r['code'], r['major'], r['direction'])
        a = agg.setdefault(key, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0,
                                 'luqu_unknown_id': 0})
        dk = (r['kind'], r['cand'], key)
        if dk in seen:
            continue
        seen.add(dk)
        a['fushi' if r['kind'] == '复试' else 'luqu'] += 1
    for k in [k for k, a in agg.items() if a['luqu'] > a['fushi']]:
        problems.append(f'录取>复试 {k} {agg[k]}')
        del agg[k]
    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    scope = (f'复录比=一志愿复试人数÷一志愿录取。来源=校研招网《2026年各学院一志愿复试结果汇总》'
             f'所列{len(ARTICLES)}个学院结果页(附件PDF双端成绩表),仅取考生编号前5位=10476的一志愿'
             f'考生(两端一致),剔除未参加/放弃/缺考行;录取=录取结果含拟录取(不含不予录取/放弃)。'
             f'复试{tf}/一志愿录取{tl}。')
    source_meta = dict(site='www.htu.edu.cn',
                       label='河南师范大学2026年各学院一志愿复试结果汇总',
                       article_url=CENTRAL,
                       title='河南师范大学2026年各学院(部、中心、实验室)一志愿复试结果汇总',
                       file='复录比管线/原始件/河南师范大学/')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    log_source(SCHOOL, [f'{CENTRAL} mig {MIG_NO:04d} rows {n}'] +
                       [f'{c}: {s}' for c, s in stats.items()])
    out_json(SCHOOL, dict(stats=stats, problems=problems,
                          totals={'fushi': tf, 'admit': tl}, mig=MIG_NO, rows=n))
    print('TOTAL 复试', tf, '录取', tl, 'migration:', path, n, 'rows')
    for p in problems[:30]:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
