# -*- coding: utf-8 -*-
"""佛山大学 2026 复录比推算（定制适配器）
来源: 各学院官网(WordPress)「2026年硕士研究生招生XX专业第N批复试结果」页,
      统一表: 序号|考生编号|姓名|政治|外国语|业务课1|业务课2|初试成绩|(折算成绩)|
              复试成绩|总成绩|排名|拟录取与否|志愿类型|备注
口径: 仅取志愿类型=第一志愿的行(两端一致);复试剔除备注/成绩含缺考/弃考/未参加/放弃复试行;
      录取=拟录取与否含'拟录取'(剔除'不录取'/'放弃录取')。调剂批次不纳入。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source, html_tables, emit_migration, out_json

SCHOOL = '佛山大学'
CODE = '11847'
MIG_NO = 91
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

CAND_RE = re.compile(r'\b(\d{15})\b')
SKIP_NOTE = ('缺考', '弃考', '未参加', '放弃复试', '未参加面试')

COLLEGES = {
    'mee': '机电工程与自动化学院', 'ai': '计算机与人工智能学院',
    'eie': '电子信息工程学院', 'me': '材料与能源学院',
    'sece': '环境与化工学院', 'tca': '土木与交通学院',
    'spoe': '物理与光电工程学院', 'abe': '农业与生物工程学院',
    'yixue': '医学部', 'math': '数学学院', 'cfse': '食品科学与工程学院',
    'bls': '管理学院', 'cohe': '人文学院', 'jmxy': '经济贸易学院',
    'fzxy': '法学院', 'jzygh': '建筑与规划学院', 'life': '动物科技学院',
    'sidca': '设计学院', 'szb': '马克思主义学院',
}
SEEDS = {  # 已知招生栏目(加速,抓不到再从首页发现)
    'mee': ['https://www.fosu.edu.cn/mee/postgraduate/postgraduate-admissions'],
    'ai': ['https://www.fosu.edu.cn/ai/gs_main/gs_admission_news'],
    'eie': ['https://www.fosu.edu.cn/eie/yjsjy/zsxx'],
    'me': ['https://www.fosu.edu.cn/me/yanjiusheng/xinxi'],
    'sece': ['https://www.fosu.edu.cn/sece/yjsjy/%e6%8b%9b%e7%94%9f%e4%bf%a1%e6%81%af'],
    'tca': ['https://www.fosu.edu.cn/tca/yanjiusheng/zhaossss'],
    'spoe': ['https://www.fosu.edu.cn/spoe/xsyd/zsxc/sss'],
    'abe': ['https://www.fosu.edu.cn/abe/rcpy/yjsjy/zsxx'],
    'yixue': ['https://www.fosu.edu.cn/yixue/tzgg'],
}
CAT_KW = re.compile(r'(研究生|招生|yjs|zsxx|admission|yanjiusheng|gs_main|gs_admission|postgraduate|rcpy)', re.I)
ART_RE = re.compile(r'href="((?:https?://www\.fosu\.edu\.cn)?/[a-z]+/[^"]*?/\d+\.html)"')


def cache_get(url):
    fn = re.sub(r'[^\w]+', '_', url)[:120] + '.html'
    p = os.path.join(RAW, fn)
    if os.path.exists(p):
        return open(p, encoding='utf-8', errors='ignore').read()
    return None


def cache_put(url, text):
    fn = re.sub(r'[^\w]+', '_', url)[:120] + '.html'
    save_raw(SCHOOL, fn, text)


def get(url, tries=2):
    t = cache_get(url)
    if t is not None:
        return t
    err = None
    for i in range(tries + 1):
        try:
            t = fetch(url).decode('utf-8', 'ignore')
            cache_put(url, t)
            time.sleep(0.8)
            return t
        except Exception as e:
            err = e
            time.sleep(4 * (i + 1))
    raise err


def discover_article_urls(sub):
    """学院列表页(带分页) → 复试结果文章 URL 集"""
    seeds = list(SEEDS.get(sub, []))
    if not seeds:
        home = f'https://www.fosu.edu.cn/{sub}/'
        try:
            t = get(home)
        except Exception:
            return []
        for u, a in re.findall(r'href="((?:https?://www\.fosu\.edu\.cn)?/[^"]+)"[^>]*>([^<]{0,30})',
                               t):
            if CAT_KW.search(u) or CAT_KW.search(a):
                if u.startswith('/'):
                    u = 'https://www.fosu.edu.cn' + u
                u = u.rstrip('/')
                if re.search(r'/\d+\.html', u):
                    continue
                seeds.append(u)
    arts = {}
    for s in dict.fromkeys(seeds):
        for page in range(1, 9):
            url = s if page == 1 else f'{s}/page/{page}'
            try:
                t = get(url, tries=1)
            except Exception:
                break
            found = False
            for m in ART_RE.finditer(t):
                u = m.group(1)
                if u.startswith('/'):
                    u = 'https://www.fosu.edu.cn' + u
                if f'/{sub}/' not in u:
                    continue
                found = True
                arts[u] = None
            if not found or '下一页' not in t and f'/page/{page + 1}' not in t:
                break
    return list(arts)


MAJ_RE = re.compile(r'专业名称[:：]?\s*([^专\d][^,，\s]{1,30}?)\s*专业代码[:：]?\s*(\d{5}[0-9A-Z]\d?|\d{6})')
CODE_RE = re.compile(r'\b(\d{5}[0-9A-Z]\d?|\d{6})\b')


def parse_article(text, college, url):
    """解析 fosu 复试结果文章 → 标准行(仅第一志愿)。"""
    plain = re.sub(r'<[^>]+>', ' ', text)
    plain = re.sub(r'\s+', ' ', plain)
    if '复试结果' not in plain or '2026' not in plain or '硕士' not in plain:
        return [], None
    if '推免' in plain[:800] or '博士' in plain[:800] or '港澳台' in plain[:800]:
        return [], None
    mm = MAJ_RE.search(plain)
    major, code = (mm.group(1).strip(), mm.group(2)) if mm else ('', '')
    if not major:
        m2 = re.search(r'专业名称[:：]?\s*([^专业代码]{1,30})', plain)
        major = m2.group(1).strip(' :：') if m2 else ''
    direction = '非全日制' if '非全日制' in plain else ''
    rows = []
    for tb in html_tables(text):
        hi = None
        for i, r in enumerate(tb[:5]):
            j = ''.join(r)
            if '考生编号' in j and ('拟录取' in j or '志愿类型' in j or '复试' in j):
                hi = i
                break
        if hi is None:
            continue
        hdr = [re.sub(r'\s+', '', c) for c in tb[hi]]
        n = len(hdr)

        def col(*kws):
            for k in range(n):
                if any(w in hdr[k] for w in kws):
                    return k
            return None
        ci_admit = col('拟录取与否', '拟录取')
        ci_vol = col('志愿类型')
        ci_note = col('备注')
        ci_fs = col('复试成绩')
        ci_dir = col('学习方式')
        for r in tb[hi + 1:]:
            r = list(r) + [''] * (n - len(r))
            joined = ' '.join(r)
            m = CAND_RE.search(joined)
            if not m:
                continue
            cand = m.group(1)
            vol = re.sub(r'\s+', '', r[ci_vol]) if ci_vol is not None else ''
            note = re.sub(r'\s+', '', r[ci_note]) if ci_note is not None else ''
            admit_v = re.sub(r'\s+', '', r[ci_admit]) if ci_admit is not None else ''
            fs_v = re.sub(r'\s+', '', r[ci_fs]) if ci_fs is not None else ''
            dir_v = re.sub(r'\s+', '', r[ci_dir]) if ci_dir is not None else direction
            if '调剂' in vol:
                continue  # 只保留第一志愿
            if vol and '一志愿' not in vol and '第1志愿' not in vol:
                continue
            admit = admit_v == '拟录取' or admit_v == '是'
            skip = (any(k in note for k in SKIP_NOTE) or any(k in joined for k in ('缺考', '弃考'))
                    or fs_v in ('', '/', '缺考', '弃考')) and not admit
            if not skip:
                rows.append(dict(college=college, code=code, major=major,
                                 direction=dir_v, cand=cand, kind='复试', note=''))
            if admit:
                rows.append(dict(college=college, code=code, major=major,
                                 direction=dir_v, cand=cand, kind='拟录取', note=''))
    return rows, (major, code)


def main():
    all_rows, stats, problems = [], {}, []
    article_urls = {}
    for sub, college in COLLEGES.items():
        try:
            urls = discover_article_urls(sub)
        except Exception as e:
            problems.append(f'栏目发现失败 {college}: {e}')
            continue
        article_urls[college] = urls
        print(f'{college}: 候选文章 {len(urls)}')
    for college, urls in article_urls.items():
        nf = na = np = 0
        for u in urls:
            try:
                t = get(u, tries=1)
            except Exception as e:
                problems.append(f'fetch失败 {college} {u}: {e}')
                continue
            rows, info = parse_article(t, college, u)
            if info is None:
                continue
            np += 1
            nf += sum(1 for r in rows if r['kind'] == '复试')
            na += sum(1 for r in rows if r['kind'] == '拟录取')
            all_rows.extend(rows)
        stats[college] = {'pages': np, 'fushi': nf, 'admit': na}
        print(f'  {college}: 复试结果页{np} 一志愿复试{nf} 录取{na}')
    if not all_rows:
        out_json(SCHOOL, {'stats': stats, 'problems': problems}, name='失败.json')
        print('NO ROWS')
        return
    agg = {}
    seen = set()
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
    scope = (f'复录比=一志愿复试人数÷一志愿录取。来源=各学院官网2026年硕士研究生招生'
             f'各专业各批次复试结果页(统一表格含拟录取与否/志愿类型列),'
             f'仅取志愿类型=第一志愿行(两端一致),剔除缺考/弃考/未参加/放弃复试行;'
             f'调剂批次不纳入。复试{tf}/一志愿录取{tl}。')
    source_meta = dict(site='www.fosu.edu.cn',
                       label='佛山大学2026年硕士研究生招生各专业复试结果(各学院)',
                       article_url='https://www.fosu.edu.cn/yjszs',
                       title='佛山大学2026年硕士研究生招生复试结果公示(学院级)',
                       file='复录比管线/原始件/佛山大学/')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    log_source(SCHOOL, [f'各学院官网复试结果页 mig {MIG_NO:04d} rows {n}'] +
                       [f'{c}: {len(us)}篇' for c, us in article_urls.items()])
    out_json(SCHOOL, dict(stats=stats, problems=problems,
                          totals={'fushi': tf, 'admit': tl}, mig=MIG_NO, rows=n))
    print('TOTAL 复试', tf, '录取', tl, 'migration:', path, n, 'rows')
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
