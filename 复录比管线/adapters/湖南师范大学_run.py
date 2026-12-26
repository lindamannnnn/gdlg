# -*- coding: utf-8 -*-
"""湖南师范大学 2026 复录比推算（定制适配器）
来源: 研究生院汇总页 yjsc.hunnu.edu.cn/info/1028/16138.htm 列出的各学院
      「2026年硕士研究生一志愿复试结果公示」页(双端单表: 备注列标拟录取;
      部分学院为 download.jsp 附件 xls)。
口径: 仅一志愿批次,复试=表内全部行(剔除备注含缺考/放弃/未参加),
      录取=备注含'拟录取';调剂批次未纳入两端(口径一致)。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, html_tables, parse_pdf_tables,
                      emit_migration, out_json)

SCHOOL = '湖南师范大学'
CODE = '10542'
MIG_NO = 90
CENTRAL = 'https://yjsc.hunnu.edu.cn/info/1028/16138.htm'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

CAND_RE = re.compile(r'\b(\d{15})\b')
SKIP_NOTE = ('缺考', '放弃', '未参加')

SUB2COLLEGE = {
    'fxy': '法学院', 'ggxy': '公共管理学院', 'zxxy': '哲学学院', 'sxy': '商学院',
    'sdwxy': '文学院', 'ls': '历史文化学院', 'xwxy': '新闻与传播学院',
    'lyxy': '旅游学院', 'fsc': '外国语学院', 'jky': '教育科学学院',
    'mc': '数学与统计学院', 'wdy': '物理与电子科学学院', 'hgxy': '化学化工学院',
    'dlkx': '地理科学学院', 'lifescience': '生命科学学院', 'tyxy': '体育学院',
    'yyxy': '音乐学院', 'msxy': '美术学院', 'gsy': '工程与设计学院',
    'med': '医学部', 'icclc': '国际汉语文化学院', 'mks': '马克思主义学院',
    'cise': '信息科学与工程学院', 'yjsy': '第二附属医院',
}
# 汇总页 href 有误/404 的学院: 用页面文字中的候选 URL
EXTRA_CANDIDATES = {
    '化学化工学院': ['http://hgxy.hunnu.edu.cn/info/1131/12009.htm'],
    '信息科学与工程学院': ['https://cise.hunnu.edu.cn/info/1126/7412.htm'],
    '旅游学院': ['https://lyxy.hunnu.edu.cn/info/1059/10699.htm'],
    '美术学院': ['https://msxy.hunnu.edu.cn/info/10434/92156.htm'],
}


def college_of(url):
    m = re.match(r'https?://([a-z]+)\.hunnu\.edu\.cn', url)
    return SUB2COLLEGE.get(m.group(1), m.group(1)) if m else ''


def parse_table(tb, college):
    """list[list[str]] 表格 → 标准行。hunnu 格式: 考生编号|姓名|复试专业|...|备注1|备注2"""
    out = []
    hi = None
    for i, row in enumerate(tb[:6]):
        j = ''.join(row)
        if '考生编号' in j and ('复试' in j or '综合' in j or '录取' in j):
            hi = i
            break
    if hi is None:
        return out
    hdr = [re.sub(r'\s+', '', c) for c in tb[hi]]
    n = len(hdr)

    def col(*kws):
        for k in range(n):
            if any(w in hdr[k] for w in kws):
                return k
        return None
    ci_cand = col('考生编号', '准考证')
    ci_major = col('复试专业', '专业名称')
    ci_mode = col('学习方式', '学习形式')
    ci_fs = col('复试成绩', '复试总')
    if ci_cand is None:
        return out
    cur_major = ''
    for row in tb[hi + 1:]:
        row = list(row) + [''] * (n - len(row))
        joined = ' '.join(row)
        m = CAND_RE.search(joined)
        if not m:
            if ci_major is not None and (row[ci_major] or '').strip():
                cur_major = row[ci_major].strip()
            continue
        cand = m.group(1)
        if ci_major is not None and (row[ci_major] or '').strip():
            cur_major = row[ci_major].strip()
        major = re.sub(r'\s+', '', cur_major)
        direction = (row[ci_mode] or '').strip() if ci_mode is not None else ''
        tail = ''.join(row[ci_fs + 1:] if ci_fs is not None else row[-3:])
        tail = re.sub(r'\s+', '', tail)
        admit = '拟录取' in tail
        skip = any(k in tail for k in SKIP_NOTE)
        if not skip or admit:
            out.append(dict(college=college, code='', major=major,
                            direction=direction, cand=cand, kind='复试', note=''))
        if admit:
            out.append(dict(college=college, code='', major=major,
                            direction=direction, cand=cand, kind='拟录取', note=''))
    return out


def rows_from_file(path, college):
    ext = os.path.splitext(path)[1].lower()
    tables = []
    if ext == '.pdf':
        tables = [t for _, t in parse_pdf_tables(path)]
    elif ext in ('.xlsx', '.xlsm'):
        from pipeline import parse_xlsx_rows
        tables = [parse_xlsx_rows(path)]
    elif ext == '.xls':
        import xlrd
        wb = xlrd.open_workbook(path)
        for sh in wb.sheets():
            tb = [[str(sh.cell_value(i, j)).strip() for j in range(sh.ncols)]
                  for i in range(sh.nrows)]
            tables.append(tb)
    rows = []
    for tb in tables:
        rows.extend(parse_table(tb, college))
    return rows


def main():
    cp = os.path.join(RAW, 'central_16138.html')
    if os.path.exists(cp):
        text = open(cp, encoding='utf-8', errors='ignore').read()
    else:
        text = fetch(CENTRAL).decode('utf-8', 'ignore')
        save_raw(SCHOOL, 'central_16138.html', text)
    links = re.findall(r'href="(https?://[a-z]+\.hunnu\.edu\.cn/info/[^"]+)"', text)
    seen, pages = set(), []
    for u in links:
        c = college_of(u)
        if u not in seen:
            seen.add(u)
            pages.append((c, u))
    for c, us in EXTRA_CANDIDATES.items():
        for u in us:
            if u not in seen:
                pages.append((c, u))
    print('学院页数:', len(pages))
    all_rows, stats, problems = [], {}, []
    for college, u in pages:
        fn = college + '_' + u.rsplit('/', 1)[-1].replace('.htm', '.html')
        local = os.path.join(RAW, fn)
        alt = local[:-1]  # .htm 旧缓存
        if os.path.exists(local):
            text = open(local, encoding='utf-8', errors='ignore').read()
        elif os.path.exists(alt):
            text = open(alt, encoding='utf-8', errors='ignore').read()
        else:
            text = None
            for attempt in range(3):
                try:
                    text = fetch(u).decode('utf-8', 'ignore')
                    break
                except Exception as e:
                    err = e
                    print(f'  retry{attempt} {college} {e}')
                    time.sleep(15 * (attempt + 1))
            if text is None:
                problems.append(f'fetch失败 {college} {u}: {err}')
                continue
            save_raw(SCHOOL, fn, text)
            time.sleep(1.5)
        rows = []
        for tb in html_tables(text):
            rows.extend(parse_table(tb, college))
        if not rows:
            # 附件: download.jsp / 相对路径 xls / 直链 pdf|xlsx
            atts = re.findall(r'(?:href|src)="([^"]*(?:download\.jsp[^"]*|\.(?:pdf|xlsx?|xls)(?:\?[^"]*)?))"',
                              text, re.I)
            atts = [a for a in atts if 'fileTypeImages' not in a]
            for j, lk in enumerate(atts[:4]):
                from urllib.parse import urljoin
                lk = urljoin(u, lk).replace('&amp;', '&')
                try:
                    data = fetch(lk, referer=u)
                except Exception as e:
                    problems.append(f'附件失败 {college} {lk[:80]}: {e}')
                    continue
                if data[:4] == b'%PDF':
                    af = f'{college}_att{j}.pdf'
                elif data[:2] == b'PK':
                    af = f'{college}_att{j}.xlsx'
                elif data[:4] == b'\xd0\xcf\x11\xe0':
                    af = f'{college}_att{j}.xls'
                else:
                    continue
                save_raw(SCHOOL, af, data)
                rows.extend(rows_from_file(os.path.join(RAW, af), college))
        nf = sum(1 for r in rows if r['kind'] == '复试')
        na = sum(1 for r in rows if r['kind'] == '拟录取')
        stats[college] = {'fushi': nf, 'admit': na}
        print(f'  {college}: 复试{nf} 拟录取{na}')
        if not rows:
            problems.append(f'无数据 {college} {u}')
        all_rows.extend(rows)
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
    scope = (f'复录比=一志愿复试人数÷一志愿录取。来源=研究生院汇总页(info/1028/16138)'
             f'列出的各学院一志愿复试结果公示(双端单表,备注列标拟录取;部分为xls附件),'
             f'剔除备注含缺考/放弃/未参加行;调剂批次另行公示未纳入(两端口径一致)。'
             f'复试{tf}/一志愿录取{tl}。')
    source_meta = dict(site='yjsc.hunnu.edu.cn',
                       label='湖南师范大学2026年硕士研究生一志愿复试结果公示(各学院)',
                       article_url=CENTRAL,
                       title='湖南师范大学2026年硕士研究生一志愿复试结果公示',
                       file='复录比管线/原始件/湖南师范大学/')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    log_source(SCHOOL, [f'{CENTRAL} | 全校一志愿复试结果汇总页',
                        f'mig {MIG_NO:04d} rows {n}'] +
                       [f'{c} {u}' for c, u in pages])
    out_json(SCHOOL, dict(stats=stats, problems=problems,
                          totals={'fushi': tf, 'admit': tl}, mig=MIG_NO, rows=n))
    print('TOTAL 复试', tf, '录取', tl, 'migration:', path, n, 'rows')
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
