#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""闽南师范大学(10402) 2026 复录比：校级公示撤页(404/502)，按学院级页面拼接。
口径：复试端=各学院一志愿复试名单页（无名单页时用一志愿结果页全体）；调剂批结果页不纳入复试端；
     录取端=一志愿拟录取（结果页中"拟录取"行）+调剂拟录取，按考生编号前5位剔调剂。
页面形态：内嵌<table> 或 download.jsp 附件(xlsx)。迁移号硬编码 0321。"""
import sys, os, re, io
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from urllib.parse import urljoin
from pipeline import fetch, html_tables, parse_xlsx_rows, aggregate, verify, emit_migration, out_json, save_raw

SCHOOL, CODE, MIG = '闽南师范大学', '10402', 321
AD = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.join(os.path.dirname(AD), '原始件', SCHOOL)

# (college, role, url)  role: fushi=复试名单 | result=双端(复试+拟录取行) | result_luqu=结果页仅取拟录取行
#       luqu=拟录取名单(全行) | tj_result=调剂结果页仅取拟录取行
SOURCES = [
    ('计算机学院', 'fushi', 'https://cs.mnnu.edu.cn/info/1055/9523.htm'),
    ('计算机学院', 'result_luqu', 'https://cs.mnnu.edu.cn/info/1055/9563.htm'),
    ('计算机学院', 'tj_result', 'https://cs.mnnu.edu.cn/info/1055/9713.htm'),
    ('计算机学院', 'tj_result', 'https://cs.mnnu.edu.cn/info/1055/9733.htm'),
    ('计算机学院', 'tj_result', 'https://cs.mnnu.edu.cn/info/1055/9833.htm'),
    ('计算机学院', 'tj_result', 'https://cs.mnnu.edu.cn/info/1055/9963.htm'),  # 9923(三批结果)已404
    ('法学院', 'fushi', 'https://law.mnnu.edu.cn/info/1099/8835.htm'),
    ('法学院', 'luqu', 'https://law.mnnu.edu.cn/info/1099/8895.htm'),
    ('法学院', 'luqu', 'https://law.mnnu.edu.cn/info/1099/9035.htm'),
    ('法学院', 'luqu', 'https://law.mnnu.edu.cn/info/1099/9055.htm'),
    ('化学化工与环境学院', 'luqu', 'https://hxxy.mnnu.edu.cn/info/1047/9573.htm'),
    ('化学化工与环境学院', 'luqu', 'https://hxxy.mnnu.edu.cn/info/1047/9603.htm'),
    ('化学化工与环境学院', 'luqu', 'https://hxxy.mnnu.edu.cn/info/1047/9663.htm'),
    ('化学化工与环境学院', 'luqu', 'https://hxxy.mnnu.edu.cn/info/1047/9673.htm'),
    ('生物科学与技术学院', 'result', 'https://bio.mnnu.edu.cn/info/1051/14358.htm'),
    ('生物科学与技术学院', 'tj_result', 'https://bio.mnnu.edu.cn/info/1051/14458.htm'),
    ('生物科学与技术学院', 'tj_result', 'https://bio.mnnu.edu.cn/info/1051/14478.htm'),
    ('生物科学与技术学院', 'tj_result', 'https://bio.mnnu.edu.cn/info/1051/14508.htm'),
    ('数学与统计学院', 'result', 'https://math.mnnu.edu.cn/info/1091/24711.htm'),
    ('商学院', 'fushi', 'https://sxy.mnnu.edu.cn/info/1581/35301.htm'),
    ('商学院', 'result_luqu', 'https://sxy.mnnu.edu.cn/info/1581/35281.htm'),
    ('商学院', 'tj_result', 'https://sxy.mnnu.edu.cn/info/1581/35251.htm'),
    ('体育学院', 'result', 'https://tyxy.mnnu.edu.cn/info/1033/7079.htm'),
    ('体育学院', 'tj_result', 'https://tyxy.mnnu.edu.cn/info/1033/7169.htm'),
    ('闽南文化研究院', 'result', 'https://mnwh.mnnu.edu.cn/info/1012/6388.htm'),
    ('闽南文化研究院', 'tj_result', 'https://mnwh.mnnu.edu.cn/info/1012/6468.htm'),
    ('马克思主义学院', 'result', 'https://marx.mnnu.edu.cn/info/1024/14542.htm'),
    ('文学院', 'result', 'https://zwx.mnnu.edu.cn/info/1101/57753.htm'),
    ('文学院', 'tj_result', 'https://zwx.mnnu.edu.cn/info/1101/57853.htm'),
    ('艺术学院', 'result', 'https://yishu.mnnu.edu.cn/info/1094/11336.htm'),
    ('艺术学院', 'tj_result', 'https://yishu.mnnu.edu.cn/info/1094/11616.htm'),
    ('新闻传播学院', 'fushi', 'https://sjc.mnnu.edu.cn/info/1058/7054.htm'),
    ('新闻传播学院', 'luqu', 'https://sjc.mnnu.edu.cn/info/1058/7074.htm'),
    ('新闻传播学院', 'tj_result', 'https://sjc.mnnu.edu.cn/info/1090/7234.htm'),
    ('新闻传播学院', 'tj_result', 'https://sjc.mnnu.edu.cn/info/1090/7324.htm'),
    ('外国语学院', 'fushi', 'https://dfl.mnnu.edu.cn/info/1018/7396.htm'),
    ('外国语学院', 'result_luqu', 'https://dfl.mnnu.edu.cn/info/1018/7426.htm'),
    ('外国语学院', 'tj_result', 'https://dfl.mnnu.edu.cn/info/1018/7476.htm'),
    ('物理与信息工程学院', 'result', 'https://wxxy.mnnu.edu.cn/info/1032/10190.htm'),
]
# 待 probe6 结果补充: wxxy 调剂结果页, jkxy 全部

HDR_MAP = {
    'cand': re.compile(r'考生编号|准考证号'),
    'name': re.compile(r'^姓名$|考生姓名'),
    'major': re.compile(r'报考专业|拟录取专业|复试专业|录取专业|^专业$|专业名称'),
    'code': re.compile(r'专业代码'),
    'opinion': re.compile(r'录取意见|录取结果|是否拟录取|拟录取情况|学院意见'),
}
NEG = re.compile(r'不拟录取|不予录取|未录取|候补|备选|递补|放弃|否')
POS = re.compile(r'拟录取|^是$|录取')

def pick_col(hdr, pat):
    for i, h in enumerate(hdr):
        if pat.search(h or ''):
            return i
    return None

def norm_table(tab):
    """定位表头行并返回 (hdr, data_rows)。"""
    for hi, row in enumerate(tab[:6]):
        joined = '|'.join(c or '' for c in row)
        if ('姓名' in joined and '专业' in joined) or '考生编号' in joined:
            return row, tab[hi+1:]
    return None, []

def parse_rows(tab, college, role, url, problems):
    hdr, data = norm_table(tab)
    if hdr is None:
        return []
    ci = {k: pick_col(hdr, p) for k, p in HDR_MAP.items()}
    if ci['name'] is None and ci['cand'] is None:
        problems.append(f'无法定位姓名/考生编号列: {url} hdr={hdr}')
        return []
    out = []
    for row in data:
        def cell(k):
            i = ci[k]
            return (row[i] or '').strip() if i is not None and i < len(row) else ''
        cand = cell('cand')
        m = re.search(r'\d{15}', cand)
        cand = m.group(0) if m else ''
        name = cell('name')
        if not name and cand:
            pass
        elif not name and not cand:
            continue
        if re.fullmatch(r'\d+', name or 'x') and cand:      # 序号列错位
            continue
        major = cell('major')
        opinion = cell('opinion')
        code = cell('code')
        if not major and not cand:
            continue
        base = dict(cand=cand, name=name, college=college, code=code, major=major, direction='')
        if role == 'fushi':
            out.append(dict(base, kind='复试'))
        elif role == 'luqu':
            out.append(dict(base, kind='录取'))
        elif role == 'result':
            out.append(dict(base, kind='复试'))
            if opinion and POS.search(opinion) and not NEG.search(opinion):
                out.append(dict(base, kind='录取'))
        elif role == 'result_luqu':
            if opinion and POS.search(opinion) and not NEG.search(opinion):
                out.append(dict(base, kind='录取'))
        elif role == 'tj_result':
            if opinion and POS.search(opinion) and not NEG.search(opinion):
                out.append(dict(base, kind='录取'))
            elif not opinion:                                 # 调剂拟录取名单页无意见列
                out.append(dict(base, kind='录取'))
    return out

def fetch_page_tables(url, college, problems):
    """页面 → [table]；无有效表格时尝试附件 xlsx。"""
    html = fetch(url, retries=2, timeout=20).decode('utf-8', 'ignore')
    tabs = html_tables(html)
    good = [t for t in tabs if norm_table(t)[0] is not None]
    if good:
        return good
    atts = sorted(set(re.findall(
        r'href="([^"]*(?:download\.jsp[^"]*|\.xlsx?|\.pdf)(?:\?[^"]*)?)"', html)))
    tables = []
    for a in atts:
        au = urljoin(url, a)
        try:
            data = fetch(au, retries=1, timeout=30)
        except Exception as e:
            problems.append(f'附件下载失败 {au}: {e}')
            continue
        fn = os.path.join(RAW, f'{college}_{url.split("/")[-1].replace(".htm","")}_{len(tables)}')
        if data[:2] == b'PK':
            fn += '.xlsx'
        elif data[:4] == b'\xd0\xcf\x11\xe0':
            fn += '.xls'
        elif data[:4] == b'%PDF':
            fn += '.pdf'
        else:
            fn += '.bin'
        with open(fn, 'wb') as f:
            f.write(data)
        if fn.endswith('.xlsx'):
            rows = parse_xlsx_rows(fn)
            tables.append([[('' if c is None else str(c)) for c in r] for r in rows])
        elif fn.endswith('.xls'):
            import xlrd
            wb = xlrd.open_workbook(fn, ignore_workbook_corruption=True)
            sh = wb.sheet_by_index(0)
            tables.append([[str(sh.cell_value(r, c)) for c in range(sh.ncols)]
                           for r in range(sh.nrows)])
        else:
            problems.append(f'附件非表格格式 {fn}')
    return tables

def main():
    os.makedirs(RAW, exist_ok=True)
    all_rows, problems, per_page = [], {}, {}
    for college, role, url in SOURCES:
        try:
            tabs = fetch_page_tables(url, college, problems.setdefault('fetch', []))
        except Exception as e:
            problems.setdefault('fetch', []).append(f'页面失败 {url}: {e}')
            continue
        rows = []
        for t in tabs:
            rows += parse_rows(t, college, role, url, problems.setdefault('parse', []))
        per_page[url] = dict(college=college, role=role, rows=len(rows),
                             fushi=sum(1 for r in rows if r['kind'] == '复试'),
                             luqu=sum(1 for r in rows if r['kind'] == '录取'))
        all_rows += rows
        print(f'{college:12s} {role:12s} {url.split("/")[-1]:9s} rows={len(rows)} '
              f'(复试{per_page[url]["fushi"]}/录取{per_page[url]["luqu"]})')
    # 届次鉴定
    bad_year = [r['cand'] for r in all_rows if r['cand'] and r['cand'][5] != '6']
    if bad_year:
        problems.setdefault('year', []).extend(bad_year)
        print('届次不符:', bad_year[:10])
    agg = aggregate(all_rows, CODE)
    vprob, rep = verify(agg, SCHOOL)
    problems['verify'] = vprob
    print(rep[0])
    dropped = {}
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tongkao > 0 and a['fushi'] < tongkao:
            dropped[k] = dict(fushi=a['fushi'], luqu=a['luqu'], tiaoji=a['luqu_tiaoji'])
            del agg[k]
    print(f'ratio<1 剔除 {len(dropped)} 组')
    meta = dict(site='闽南师范大学各学院官网', label='2026硕士各学院一志愿复试名单/复试结果/拟录取公示(校级公示已撤页,学院级拼接)',
                article_url=';'.join(sorted({u for _, _, u in SOURCES})[:40]),
                title='闽南师范大学2026年硕士研究生各学院复试/拟录取公示',
                file='原始件/闽南师范大学/(附件存档);学院页面在线解析')
    path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG,
                             scope_extra='校级拟录取公示(yjsc.mnnu.edu.cn/info/1072/5595.htm)502/撤页,改学院级拼接；复试端仅一志愿；历史地理学院页面内容已清空、化学化工与环境学院一志愿复试名单未发布,均缺复试端')
    print('emit:', path, n, '行')
    out_json(SCHOOL, {'rep': rep, 'problems': problems, 'per_page': per_page,
                      'dropped': {str(k): v for k, v in dropped.items()},
                      'agg': {str(k): {kk: vv for kk, vv in v.items() if kk != 'names'}
                              for k, v in agg.items()}})

if __name__ == '__main__':
    main()
