# -*- coding: utf-8 -*-
"""石河子大学 2026 复录比推算（迁移 0220）。
来源: 各学院一志愿「复试情况汇总表/复试成绩和拟录取结果公示」双端表
      (法学院HTML页内表; 外国语/信息/动科/食品/马院 PDF附件)
口径: 复试人数=表中参加复试人数(放弃/缺考行不计);
      统考录取=学院意见=拟录取(表内均为一志愿考生,调剂批次另表未收);
      经管/医学/农学/药学/化工/机电/水建/生科/理学院/能源材料/师范/文艺/体育等学院
      双端公示页已淹没或撤下无法采集,为缺口;马克思主义学院表无考生编号列,
      按表序固定专业(学术=030500马克思主义理论,专业=045102学科教学(思政)),均为备注标明的一志愿。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, html_tables, parse_both_ends_table,
                      parse_pdf_tables, aggregate, verify, emit_migration, out_json)

SCHOOL, CODE, MIG = '石河子大学', '10759', 220

# (url, college, kind)  kind: html | pdf | pdf_mks
SOURCES = [
    ('https://zfxy.shzu.edu.cn/_t406/2026/0331/c12845a230360/page.htm', '法学院', 'html'),
    ('https://wyxy.shzu.edu.cn/_upload/article/files/43/24/eb14484446ef990a7b35c8310f0c/6b3965c3-3b27-40de-808a-16ff846f6c15.pdf', '外国语学院', 'pdf'),
    ('https://wyxy.shzu.edu.cn/_upload/article/files/43/24/eb14484446ef990a7b35c8310f0c/3a3bb5c5-8cd7-4044-9e9e-f7b30bf366d1.pdf', '外国语学院', 'pdf'),
    ('https://cs.shzu.edu.cn/_upload/article/files/8f/67/333b32dd42698899822ce2ed188b/4bfc9f39-ad61-4bf4-85cc-8d603d950957.pdf', '信息科学与技术学院', 'pdf'),
    ('https://cs.shzu.edu.cn/_upload/article/files/8f/67/333b32dd42698899822ce2ed188b/7708cc68-3d00-44ab-9b9e-0a9874f78653.pdf', '信息科学与技术学院', 'pdf'),
    ('https://cs.shzu.edu.cn/_upload/article/files/8f/67/333b32dd42698899822ce2ed188b/db504591-a00d-43d1-afe8-6d4fa0fbaec0.pdf', '信息科学与技术学院', 'pdf'),
    ('https://dkxy.shzu.edu.cn/_upload/article/files/11/2b/6bfbc4f64886988072c4f0c45867/55ae5ccf-e04e-4886-ab27-e9fdabf479b6.pdf', '动物科技学院', 'pdf'),
    ('https://dkxy.shzu.edu.cn/_upload/article/files/11/2b/6bfbc4f64886988072c4f0c45867/e8299321-e199-416f-b42a-cb372c4e8248.pdf', '动物科技学院', 'pdf'),
    ('https://dkxy.shzu.edu.cn/_upload/article/files/11/2b/6bfbc4f64886988072c4f0c45867/63ce941e-3536-481b-b98a-c2b5b77a734c.pdf', '动物科技学院', 'pdf'),
    ('https://spxy.shzu.edu.cn/_upload/article/files/23/48/a2291002416ebacfd7eb0954490e/e35aae60-4308-4692-8efc-cf5ca9388b84.pdf', '食品学院', 'pdf'),
    ('https://mksxy.shzu.edu.cn/_upload/article/files/8c/ea/25c4a8174b99a616d245f33db5a4/df7e693b-f0b2-449a-b3cc-1ca20973aad3.pdf', '马克思主义学院', 'pdf_mks'),
]

BAD_ROW = re.compile(r'放弃|缺考')
# 马院PDF两表按出现顺序固定专业
MKS_SEQ = [('030500', '马克思主义理论'), ('045102', '学科教学(思政)')]


def fix_header(table):
    """单元格内换行清洗 + 表头「学院意见」→「是否拟录取」。"""
    out = []
    for r in table:
        rr = [(c or '').replace('\n', '') for c in r]
        out.append(['是否拟录取' if c.strip() == '学院意见' else c for c in rr])
    return out


def parse_tables(tables, college):
    rows_all, inherited = [], None
    for t in tables:
        t = fix_header(t)
        t = [r for r in t if any((c or '') for c in r)
             and not BAD_ROW.search(''.join(c or '' for c in r))]
        rows, s2 = parse_both_ends_table(t, college=college, inherited_cols=inherited)
        if isinstance(s2, dict) and s2.get('_cols'):
            inherited = s2['_cols']
        rows_all.extend(rows)
    return rows_all


def parse_mks(path, college):
    """马院PDF: 无考生编号列; 表头 序号|姓名|政治|英语|业务科一|业务科二|初试成绩|
    复试成绩|总成绩|名次|学院意见|思想政治素质和品德考核|加试一|加试二|备注"""
    rows_all, tidx, cur = [], -1, None
    for _pno, t in parse_pdf_tables(path):
        joined = ''.join(''.join(c or '' for c in r) for r in t[:2])
        if '学院意见' not in joined:
            continue
        hi = next((i for i, r in enumerate(t) if any('学院意见' in (c or '') for c in r)), None)
        if hi is None:
            continue
        header = [(c or '').strip() for c in t[hi]]
        j_fs = next((j for j, h in enumerate(header) if h == '复试成绩'), None)
        j_ad = next((j for j, h in enumerate(header) if h == '学院意见'), None)
        j_no = next((j for j, h in enumerate(header) if h in ('备注',)), None)
        if j_fs is None or j_ad is None:
            continue
        if '序号' in ''.join(header[:2]):  # 新表(带表头)
            tidx += 1
            cur = MKS_SEQ[min(tidx, len(MKS_SEQ) - 1)]
        code, major = cur
        for r in t[hi + 1:]:
            cells = [(c or '').strip() for c in r]
            if not any(cells) or BAD_ROW.search(''.join(cells)):
                continue
            fs = cells[j_fs] if j_fs < len(cells) else ''
            ad = cells[j_ad] if j_ad < len(cells) else ''
            note = cells[j_no] if j_no is not None and j_no < len(cells) else ''
            if not re.search(r'\d{2,}', ''.join(cells[:6])):  # 非数据行
                continue
            attended = bool(re.fullmatch(r'\d+(\.\d+)?', fs))
            is_yes = '拟录取' in ad and '不' not in ad
            if attended or is_yes:
                rows_all.append({'college': college, 'code': code, 'major': major,
                                 'direction': '', 'cand': '', 'kind': '复试', 'note': ''})
            if is_yes:
                rows_all.append({'college': college, 'code': code, 'major': major,
                                 'direction': '', 'cand': '', 'kind': '拟录取', 'note': ''})
    return rows_all


def main():
    all_rows, stats = [], {}
    raw_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           '原始件', SCHOOL)
    for i, (url, college, kind) in enumerate(SOURCES):
        ext = 'html' if kind == 'html' else 'pdf'
        fn = f'src_{i:02d}_{college}.{ext}'
        local = os.path.join(raw_dir, fn)
        if not os.path.exists(local):
            try:
                save_raw(SCHOOL, fn, fetch(url))
            except Exception as e:
                stats[fn] = {'error': str(e)}
                print(f'FAIL {url}: {e}')
                continue
        if kind == 'html':
            html = open(local, encoding='utf-8', errors='ignore').read()
            rows_all = parse_tables(html_tables(html), college)
        elif kind == 'pdf_mks':
            rows_all = parse_mks(local, college)
        else:
            rows_all = parse_tables([t for _p, t in parse_pdf_tables(local)], college)
        stats[fn] = {'rows': len(rows_all)}
        print(f'{fn}: rows={len(rows_all)}')
        all_rows.extend(rows_all)
    if not all_rows:
        print('NO ROWS, abort')
        out_json(SCHOOL, {'stats': stats}, name='失败.json')
        return
    agg = aggregate(all_rows, CODE)
    problems, report = verify(agg, SCHOOL)
    bad = {k: a for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']}
    for k, a in bad.items():
        problems.append(f'{k} 统考录取{a["luqu"] - a["luqu_tiaoji"]}>复试{a["fushi"]}, 该组剔除')
        del agg[k]
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'shzu.edu.cn',
        'label': '石河子大学各学院2026年硕士研究生复试情况汇总表(一志愿)',
        'article_url': 'https://yz.shzu.edu.cn/2026/0323/c6955a229933/page.htm',
        'title': '各学院2026年硕士研究生复试情况汇总表(一志愿双端)',
        'file': '复录比管线/原始件/石河子大学/',
    }, MIG, scope_extra='学院级一志愿双端汇总表(学院意见=拟录取/不予录取/拟不录取);'
                        '放弃/缺考行不计复试;调剂批次(另表)未计入;'
                        '仅覆盖法学院/外国语/信息科学与技术/动物科技/食品/马克思主义6学院,'
                        '经济与管理学院(含125300会计/125700审计)及医学/农学/药学/化工/机电/水建/'
                        '生科/理学院/能源材料/师范/文艺/体育等学院双端公示页已淹没或撤下无法采集;'
                        '马克思主义学院表无考生编号列,按表序固定专业,均为备注标明的一志愿考生;'
                        '校内调剂(同码)无法识别')
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG, 'rows_out': n, 'groups': len(agg)})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[run] {len(SOURCES)} sources -> {n} rows, mig {MIG:04d}']
               + [u for u, _, _ in SOURCES])


if __name__ == '__main__':
    main()
