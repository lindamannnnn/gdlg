#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中南民族大学(10524) 2026 复录比：校级汇总索引 → 21 学院复试名单+拟录取名单。
页面形态：内嵌标准表格(序号/学院/姓名/考生编号/专业代码/专业名称/研究方向码/学习方式/...)
或附件(xlsx/pdf)，部分学院为复试成绩公示表(含录取意见→双端)。
校级拟录取总名单附件: yjsy/info/1052/3757.htm 公示-拟录取名单(0507).pdf。
迁移号硬编码 0326。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from urllib.parse import urljoin
from pipeline import (fetch, save_raw, log_source, html_tables, parse_xlsx_rows,
                      parse_pdf_tables, aggregate, verify, emit_migration, out_json)

SCHOOL, CODE, MIG = '中南民族大学', '10524', 326
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)
B = 'https://www.scuec.edu.cn'
# (college, fushi_url, luqu_url)
SOURCES = [
    ('法学院', f'{B}/fxy/info/1061/2770.htm', f'{B}/fxy/info/1061/2781.htm'),
    ('民族学与社会学学院', f'{B}/mz2025/info/1045/2359.htm', f'{B}/mz2025/info/1045/2362.htm'),
    ('国家安全学院', f'{B}/gggl/info/1103/7599.htm', f'{B}/gggl/info/1103/7604.htm'),
    ('经济学院', f'{B}/economics/info/1045/3189.htm', f'{B}/economics/info/1045/3193.htm'),
    ('文学与新闻传播学院', f'{B}/literature/info/1067/6594.htm', f'{B}/literature/info/1067/6605.htm'),
    ('电子信息工程学院', 'https://dxxy.scuec.edu.cn/info/1015/3304.htm', 'https://dxxy.scuec.edu.cn/info/1015/3306.htm'),
    ('化学与材料科学学院', f'{B}/hxx/info/1040/5065.htm', f'{B}/hxx/info/1040/5070.htm'),
    ('计算机学院', f'{B}/jky/info/1167/5773.htm', f'{B}/jky/info/1167/5778.htm'),
    ('生命科学学院', f'{B}/smkx/info/1035/3948.htm', f'{B}/smkx/info/1035/3955.htm'),
    ('外语学院', f'{B}/wyxy/info/1037/4719.htm', f'{B}/wyxy/info/1037/4721.htm'),
    ('美术学院', f'{B}/art/info/1011/4600.htm', f'{B}/art/info/1011/4618.htm'),
    ('马克思主义学院', f'{B}/mkszyxy/info/1052/5290.htm', f'{B}/mkszyxy/info/1052/5293.htm'),
    ('管理学院', f'{B}/som/info/1057/6581.htm', f'{B}/som/info/1057/6589.htm'),
    ('药学院', f'{B}/yxy/info/1002/3485.htm', f'{B}/yxy/info/1002/3493.htm'),
    ('生物医学工程学院', f'{B}/syxy/info/1296/4376.htm', f'{B}/syxy/info/1297/4377.htm'),
    ('数学与统计学学院', f'{B}/math/info/1038/3480.htm', f'{B}/math/info/1038/3485.htm'),
    ('体育学院', f'{B}/tyxy/info/1136/2033.htm', f'{B}/tyxy/info/1136/2037.htm'),
    ('音乐舞蹈学院', f'{B}/musicdancing/info/1052/3028.htm', f'{B}/musicdancing/info/1052/3030.htm'),
    ('教育学院', f'{B}/jyxy/info/1036/3280.htm', f'{B}/jyxy/info/1036/3283.htm'),
    ('资源与环境学院', f'{B}/zhxy/info/1032/4222.htm', f'{B}/zhxy/info/1032/4224.htm'),
    ('中华民族共同体学院', f'{B}/gttyjy/info/1040/2844.htm', f'{B}/gttyjy/info/1040/2857.htm'),
]

# 法学院页面404但附件直链可用(双端xlsx)；化学学院迁至hcxy(成绩公示pdf双端)
EXTRA = [
    ('法学院', 'https://www.scuec.edu.cn/__local/D/02/43/08556A1C5095FB03569E2E6C0DF_411346DE_555F.xlsx'),
    ('化学与材料科学学院', 'https://www.scuec.edu.cn/hcxy/info/1082/4045.htm'),
]

HDR = {
    'cand': re.compile(r'考生编号|准考证号'),
    'name': re.compile(r'^姓名$|考生姓名'),
    'code': re.compile(r'专业代码'),
    'major': re.compile(r'专业名称|^专业$|报考专业|拟录取专业|复试专业'),
    'mode': re.compile(r'学习方式|学习形式'),
    'admit': re.compile(r'录取意见|录取结果|是否拟录取|拟录取情况'),
    'note': re.compile(r'备注|专项计划'),
}
POS = re.compile(r'拟录取|^是$|录取')
NEG = re.compile(r'不拟录取|不予录取|未录取|候补|递补|放弃|否')
CAND15 = re.compile(r'\d{15}')

def norm(s):
    return re.sub(r'\s+', '', s or '')

def parse_table(tab, college, role, url, problems, bad_year):
    """标准表格 → rows。role: fushi | luqu。含录取意见列的表双端产出。"""
    hi = None
    for i, row in enumerate(tab[:6]):
        j = '|'.join(norm(c) for c in row)
        if ('考生编号' in j or '准考证' in j) and ('姓名' in j or '专业' in j):
            hi = i
            break
    if hi is None:
        return []
    hdr = [norm(c) for c in tab[hi]]
    ci = {k: next((n for n, h in enumerate(hdr) if p.search(h)), None) for k, p in HDR.items()}
    if ci['cand'] is None:
        # 有的表没有编号列（少数名单只给姓名）→ 无法剔调剂，记 problem 仍按姓名计入
        if ci['name'] is None:
            problems.append(f'无考生编号/姓名列 {url} hdr={hdr[:8]}')
            return []
    rows = []
    for r in tab[hi + 1:]:
        cells = [norm(c) for c in r]
        def cell(k):
            i = ci[k]
            return cells[i] if i is not None and i < len(cells) else ''
        candm = CAND15.search(cell('cand')) if ci['cand'] is not None else None
        cand = candm.group(0) if candm else ''
        if cand and cand[5] != '6':
            bad_year.append(cand)
            continue
        name = cell('name')
        if not cand and not name:
            continue
        if not cand:
            problems.append(f'行无考生编号({name}) {url}')
        code = cell('code')
        major = cell('major')
        if not code:
            m = re.match(r'^(\d{6}|\d{5}Z\d)$', major)
            if m:
                code, major = major, ''
        direction = cell('mode')
        direction = '非全日制' if '非全' in direction else ('全日制' if '全' in direction else '')
        admit_v = cell('admit')
        note_v = cell('note')
        base = dict(college=college, code=code, major=major, direction=direction,
                    cand=cand, name=name)
        if '放弃' in note_v or '放弃' in admit_v:
            continue
        if ci['admit'] is not None and admit_v:
            # 双端成绩公示表
            if '缺考' in admit_v:
                continue
            rows.append(dict(base, kind='复试', note=''))
            if POS.search(admit_v) and not NEG.search(admit_v):
                rows.append(dict(base, kind='拟录取',
                                 note='tiaoji' if '调剂' in (note_v + admit_v) else ''))
        elif role == 'fushi':
            rows.append(dict(base, kind='复试', note=''))
        else:
            rows.append(dict(base, kind='拟录取',
                             note='tiaoji' if '调剂' in note_v else ''))
    return rows

def page_tables(url, college, tag, problems):
    """页面 → [table]；无表格时抓附件（含 vsb_pdf iframe）。"""
    html = fetch(url, retries=2, timeout=20).decode('utf-8', 'ignore')
    fn0 = f'{college}_{tag}_{url.split("/")[-1].replace(".htm","")}'
    save_raw(SCHOOL, fn0 + '.html', html)
    tabs = html_tables(html)
    good = []
    for t in tabs:
        j = '|'.join(norm(c) for row in t[:6] for c in row)
        ncand = sum(len(CAND15.findall(c)) for row in t for c in row)
        if ('考生编号' in j or '准考证' in j) and ncand >= 3:
            good.append(t)
    if good:
        return good
    atts = set(re.findall(r'href="([^"]*(?:__local[^"]*|\.xlsx?|\.pdf|download\.jsp[^"]*))"', html))
    atts |= set(re.findall(r'showVsbpdfIframe\("([^"]+\.pdf)"', html))
    atts |= set(re.findall(r'"(/?__local/[^"]+\.(?:pdf|xlsx?))"', html))
    tables = []
    for a in sorted(atts):
        au = urljoin(url, a)
        try:
            data = fetch(au, retries=1, timeout=40)
        except Exception as e:
            problems.append(f'附件失败 {au}: {str(e)[:50]}')
            continue
        fn = os.path.join(RAW, f'{college}_{tag}_att{len(tables)}')
        if data[:2] == b'PK':
            fn += '.xlsx'
        elif data[:4] == b'\xd0\xcf\x11\xe0':
            fn += '.xls'
        elif data[:4] == b'%PDF':
            fn += '.pdf'
        else:
            problems.append(f'附件格式未知 {au} head={data[:8]!r}')
            continue
        with open(fn, 'wb') as f:
            f.write(data)
        if fn.endswith('.xlsx'):
            tables.append([[('' if c is None else str(c)) for c in r]
                           for r in parse_xlsx_rows(fn)])
        elif fn.endswith('.xls'):
            import xlrd
            wb = xlrd.open_workbook(fn, ignore_workbook_corruption=True)
            sh = wb.sheet_by_index(0)
            tables.append([[str(sh.cell_value(r, c)) for c in range(sh.ncols)]
                           for r in range(sh.nrows)])
        else:
            tables += [t for _, t in parse_pdf_tables(fn)]
    return tables

def main():
    os.makedirs(RAW, exist_ok=True)
    all_rows, problems, per_page = [], {'parse': [], 'fetch': [], 'year': []}, {}
    for college, furl, lurl in SOURCES:
        for role, url in (('fushi', furl), ('luqu', lurl)):
            try:
                tabs = page_tables(url, college, role, problems['fetch'])
            except Exception as e:
                problems['fetch'].append(f'页面失败 {url}: {str(e)[:60]}')
                continue
            rows = []
            for t in tabs:
                rows += parse_table(t, college, role, url, problems['parse'], problems['year'])
            nf = sum(1 for r in rows if r['kind'] == '复试')
            nl = sum(1 for r in rows if r['kind'] == '拟录取')
            per_page[url] = dict(college=college, role=role, rows=len(rows), fushi=nf, luqu=nl)
            all_rows += rows
            print(f'{college:12s} {role:6s} {url.split("/")[-1]:10s} 复试{nf:4d} 录取{nl:4d}')
            sys.stdout.flush()
    for college, url in EXTRA:
        try:
            if url.endswith('.xlsx'):
                data = fetch(url, retries=1, timeout=40)
                fn = os.path.join(RAW, f'{college}_extra.xlsx')
                with open(fn, 'wb') as f:
                    f.write(data)
                tabs = [[[('' if c is None else str(c)) for c in r]
                         for r in parse_xlsx_rows(fn)]]
            else:
                tabs = page_tables(url, college, 'extra', problems['fetch'])
        except Exception as e:
            problems['fetch'].append(f'补采失败 {url}: {str(e)[:60]}')
            continue
        rows = []
        for t in tabs:
            rows += parse_table(t, college, 'luqu', url, problems['parse'], problems['year'])
        nf = sum(1 for r in rows if r['kind'] == '复试')
        nl = sum(1 for r in rows if r['kind'] == '拟录取')
        per_page[url] = dict(college=college, role='extra', rows=len(rows), fushi=nf, luqu=nl)
        all_rows += rows
        print(f'{college:12s} extra   {url.split("/")[-1][:20]:20s} 复试{nf:4d} 录取{nl:4d}')
    bad_year = problems['year']
    if bad_year:
        print('届次不符(已剔除):', bad_year[:10])
    agg = aggregate(all_rows, CODE)
    vprob, rep = verify(agg, SCHOOL)
    problems['verify'] = vprob
    print(rep[0])
    dropped = {}
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tongkao > 0 and a['fushi'] < tongkao:
            dropped[str(k)] = dict(fushi=a['fushi'], luqu=a['luqu'], tiaoji=a['luqu_tiaoji'])
            del agg[k]
    zero_fushi = {str(k): v['luqu'] for k, v in agg.items() if v['fushi'] == 0}
    print(f'ratio<1 剔除 {len(dropped)} 组; 无复试端组 {len(zero_fushi)} 个(不产出行)')
    meta = dict(site='中南民族大学研究生院/各学院官网',
                label='2026硕士复试录取信息公开平台:各学院一志愿复试名单+拟录取名单(部分为复试成绩公示表双端)',
                article_url='https://www.scuec.edu.cn/yjsy/info/1052/3676.htm(校级汇总索引);'
                            'https://www.scuec.edu.cn/yjsy/info/1052/3757.htm(校级拟录取名单公示)',
                title='中南民族大学2026年硕士研究生各学院复试名单/拟录取名单',
                file='原始件/中南民族大学/')
    scope_extra = ('校级汇总索引页逐学院采集；复试端=一志愿复试名单(含双端成绩公示表)，'
                   '录取端=拟录取名单，调剂按考生编号前5位!=10524剔除；'
                   '专项计划(少骨/士兵)未单独剔除')
    path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG, scope_extra=scope_extra)
    print('emit:', path, n, '行')
    out_json(SCHOOL, {'rep': rep, 'problems': problems, 'per_page': per_page,
                      'dropped': dropped, 'zero_fushi_groups': zero_fushi,
                      'agg': {str(k): {kk: vv for kk, vv in v.items() if kk != 'names'}
                              for k, v in agg.items()}})
    log_source(SCHOOL, ['2026-12-28 采集 校级汇总索引 https://www.scuec.edu.cn/yjsy/info/1052/3676.htm',
                        '  逐学院页面见附件 html/pdf/xlsx；届次鉴定: 考生编号第6位=6'] +
                       [f'  {c} fushi={f} luqu={l}' for c, f, l in SOURCES])

if __name__ == '__main__':
    main()
