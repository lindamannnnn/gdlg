# -*- coding: utf-8 -*-
"""东南大学 2026 复录比推算（定制适配器）
结构特殊：中央汇总页(560303)列 41 个院系复试结果公示页(无是否拟录取列)，
录取端=全校统考拟录取名单 xls(568643, 4023 行, 含院系码/专业码/考生编号)。
口径：复试人数=各院系公示表去重(剔除备注含未参加/放弃,剔除调剂批次页面)；
统考录取=拟录取名单内考生编号前5位=10286(一志愿)；调剂另计剔除。
"""
import sys, os, re, time, json, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, html_tables, log_source, verify,
                      emit_migration, out_json)

SCHOOL = '东南大学'
CODE = '10286'
KY_YEAR = 2026
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

CENTRAL = 'https://yzb.seu.edu.cn/2026/0401/c6676a560303/page.htm'
ADMIT_XLS_URL = ('https://yzb.seu.edu.cn/_upload/article/files/76/1f/'
                 '13f858d7444bba89f2e316220b47/'
                 '77065801-05bc-4de4-961e-bd34014a8cac.xls')
ADMIT_PAGE = 'https://yzb.seu.edu.cn/2026/0525/c6676a568643/page.htm'

CAND_RE = re.compile(r'\b(\d{15})\b')
CODE_RE = re.compile(r'(\d{6})')
SKIP_NOTE = ('未参加', '放弃', '缺考')


def cache_name(url):
    import hashlib
    h = hashlib.md5(url.encode()).hexdigest()[:8]
    base = url.rstrip('/').split('/')[-1] or 'index'
    return re.sub(r'[^\w\-.]', '_', base) + '_' + h


def load(url, binary=False):
    p = os.path.join(RAW, cache_name(url))
    if os.path.exists(p):
        with open(p, 'rb') as f:
            c = f.read()
    else:
        for i in range(4):
            try:
                c = fetch(url)
                break
            except Exception as e:
                print('  retry', i, url, e)
                time.sleep(3)
        else:
            raise RuntimeError('fetch fail ' + url)
        save_raw(SCHOOL, cache_name(url), c)
    return c if binary else c.decode('utf-8', 'ignore')


def parse_fushi_table(text):
    """从院系公示页提取 (cand, code, major, note) 行"""
    out = []
    for tb in html_tables(text):
        hdr_idx, hdr = -1, None
        for i, row in enumerate(tb[:5]):
            joined = ''.join(row)
            if '考生编号' in joined and ('复试' in joined or '综合' in joined):
                hdr_idx, hdr = i, row
                break
        if hdr is None:
            continue
        n = len(hdr)
        def col(*kws):
            for j in range(n):
                if any(k in hdr[j] for k in kws):
                    return j
            return None
        ci_cand = col('考生编号', '准考证')
        ci_code = col('专业代码')
        ci_major = col('专业名称')
        ci_dir = col('研究方向')
        ci_note = col('备注', '说明')
        if ci_cand is None:
            continue
        for row in tb[hdr_idx + 1:]:
            row = row + [''] * (n - len(row))
            m = CAND_RE.search(row[ci_cand])
            if not m:
                m = CAND_RE.search(' '.join(row))
            if not m:
                continue
            cand = m.group(1)
            code = (row[ci_code] or '').strip() if ci_code is not None else ''
            major = (row[ci_major] or '').strip() if ci_major is not None else ''
            if not code and major:
                mm = CODE_RE.search(major)
                if mm:
                    code = mm.group(1)
                    major = major.replace(code, '')
            major = re.sub(r'\s+', '', major).strip('（）()')
            note = (row[ci_note] if ci_note is not None else '') or ''
            out.append((cand, code, major, re.sub(r'\s+', '', note)))
    return out


def main():
    # 1) 中央页提取院系链接（带文字标签）
    central = load(CENTRAL)
    links = re.findall(r'href="(https?://[^"]*?seu\.edu\.cn/2026/[^"]+?page\.\w+)"[^>]*>([^<]{0,80})',
                       central)
    seen, pages = set(), []
    for u, label in links:
        if u in seen:
            continue
        seen.add(u)
        pages.append((u, re.sub(r'\s+', '', label)))
    print('院系页数:', len(pages))

    # 2) 逐页抓复试名单
    fushi = {}   # (code, major) -> {cand: note}
    page_college = {}  # (code, major) -> 院系文字标签
    problems = []
    tiaoji_pages = []
    for u, label in pages:
        try:
            text = load(u)
        except Exception as e:
            problems.append(f'fetch失败 {u}: {e}')
            continue
        mt = re.search(r'<title>(.*?)</title>', text, re.S)
        title = re.sub(r'\s+', '', mt.group(1)) if mt else ''
        rows = parse_fushi_table(text)
        is_tj_page = '调剂' in title
        if is_tj_page:
            tiaoji_pages.append((u, title))
        # 学院名从页标题提取：'2026年XX学院硕士研究生复试结果公示'
        college = title
        for pat in ('2026年', '硕士研究生复试结果公示', '硕士研究生', '复试结果公示', '复试结果', '公示'):
            college = college.replace(pat, '')
        college = college.strip('-_ ')
        if not rows:
            problems.append(f'无表格行 {u} | {title}')
            continue
        n_dup = 0
        for cand, code, major, note in rows:
            key = (college, code, major)
            d = fushi.setdefault(key, {})
            if cand in d:
                n_dup += 1
                continue
            if any(k in note for k in SKIP_NOTE):
                continue  # 缺考不计入复试人数
            d[cand] = 'TIAOJI' if is_tj_page else ''
            if label:
                page_college.setdefault(key, label)
        print(f'  {len(rows):4d}行(重复{n_dup}) {"[调剂页]" if is_tj_page else ""} {title or u}')

    # 3) 录取端：全校统考拟录取 xls
    import xlrd
    xls_path = os.path.join(RAW, 'admit_all_568643.xls')
    if not os.path.exists(xls_path):
        c = fetch(ADMIT_XLS_URL)
        save_raw(SCHOOL, 'admit_all_568643.xls', c)
    wb = xlrd.open_workbook(xls_path)
    sh = wb.sheet_by_index(0)
    hdr = [str(sh.cell_value(0, j)).strip() for j in range(sh.ncols)]
    def hcol(name):
        return hdr.index(name)
    admit_1v = collections.Counter()   # (college, code, major) 一志愿统考录取
    admit_tj = collections.Counter()
    for i in range(1, sh.nrows):
        cand = str(sh.cell_value(i, hcol('考生编号'))).strip()
        code = str(sh.cell_value(i, hcol('录取专业码'))).strip()
        major = str(sh.cell_value(i, hcol('录取专业'))).strip()
        college = re.sub(r'\s+', '', str(sh.cell_value(i, hcol('录取院系'))).strip())
        if code.endswith('.0'):
            code = code[:-2]
        key = (college, code, re.sub(r'\s+', '', major))
        if cand.startswith(CODE):
            admit_1v[key] += 1
        else:
            admit_tj[key] += 1
    print('录取端: 一志愿', sum(admit_1v.values()), '调剂', sum(admit_tj.values()))

    # 4) 汇总（学院+专业双键对齐，同学院同代码才配对）
    rows = []
    stats = {'复试': 0, '拟录取': 0, '统考录取': 0, '调剂': 0}
    unmatched = []
    for key, d in fushi.items():
        tf = sum(1 for v in d.values() if v != 'TIAOJI')
        if tf == 0:
            continue
        college, code, major = key
        al = admit_1v.get(key)
        tj = admit_tj.get(key, 0)
        if al is None:
            # 专业名不一致时按 (学院,代码) 回退
            cands = [(k, v) for k, v in admit_1v.items()
                     if k[0] == college and k[1] == code]
            if cands:
                al = sum(v for _, v in cands)
                tj = sum(admit_tj.get(k, 0) for k, _ in cands)
                major = cands[0][0][2] if len(cands) == 1 else major
            else:
                unmatched.append((college, code, major, tf))
                continue
        ratio = round(tf / al, 2) if al else None
        if al and al > tf:
            # 复试端页面撤下不全导致录取>复试，比值失真，不产出
            problems.append(f'复试<录取(撤页失真) {college} {code} {major} 复试{tf}/录取{al}')
            stats['复试'] += tf
            stats['统考录取'] += al
            stats['调剂'] += tj
            continue
        rows.append(dict(college=college, code=code, major=major,
                         fushi=tf, admit_1v=al, tiaoji=tj, ratio=ratio))
        stats['复试'] += tf
        stats['统考录取'] += al
        stats['调剂'] += tj
    rows.sort(key=lambda r: (r['college'], r['code']))
    zero_admit = [r for r in rows if not r['admit_1v']]
    print('专业组数:', len(rows), '其中录取=0:', len(zero_admit), '未配对:', len(unmatched))
    for r in zero_admit[:10]:
        print('  零录取:', r['college'], r['code'], r['major'], '复试', r['fushi'])
    for u in unmatched[:10]:
        print('  未配对:', u)

    final = [r for r in rows if r['admit_1v']]
    stats['拟录取'] = sum(r['admit_1v'] + r['tiaoji'] for r in rows)
    scope = (f'复录比=复试人数÷统考录取(一志愿)。复试端=41个院系复试结果公示页(中央汇总页560303),'
             f'剔除备注未参加/放弃/缺考及调剂批次页({len(tiaoji_pages)}个);'
             f'录取端=全校统考拟录取名单xls(568643,共4023人),'
             f'考生编号前5位=10286记一志愿{sum(admit_1v.values())}人、其余调剂{sum(admit_tj.values())}人。'
             f'复试{stats["复试"]}/一志愿录取{stats["统考录取"]}/调剂{stats["调剂"]}。'
             f'录取为0的专业未产出行({len(zero_admit)}组)。')

    agg = {}
    for r in final:
        agg[(r['college'], r['code'], r['major'], '')] = dict(
            fushi=r['fushi'], luqu=r['admit_1v'] + r['tiaoji'],
            luqu_tiaoji=r['tiaoji'], luqu_unknown_id=0)
    from pipeline import next_mig_no
    source_meta = dict(site='yzb.seu.edu.cn',
                       label='东南大学2026年院系复试结果汇总+全校统考拟录取名单',
                       article_url=CENTRAL,
                       title='东南大学2026年院系复试结果汇总/全国统考拟录取名单公示',
                       file=cache_name(ADMIT_XLS_URL))
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, next_mig_no(),
                             scope_extra=scope)
    print('migration:', path, n, 'rows')
    log_source(SCHOOL, [
        f'{CENTRAL} | 中央汇总页 | 东南大学2026年院系复试结果汇总 | {len(pages)}个院系页(多数已410撤下,实际可读{sum(1 for p in problems)}页报错)',
        f'{ADMIT_PAGE} | 全校拟录取公示 | 东南大学2026年硕士研究生全国统考拟录取名单公示 | xls附件4023行'])
    out_json(SCHOOL, dict(stats=stats, rows=rows, problems=problems,
                          tiaoji_pages=tiaoji_pages))
    print('PROBLEMS:', len(problems))
    for p in problems:
        print('  !', p)


if __name__ == '__main__':
    main()
