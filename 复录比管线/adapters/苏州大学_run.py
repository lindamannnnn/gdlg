# -*- coding: utf-8 -*-
"""苏州大学 2026 复录比推算（学院级:复试名单PDF + 拟录取名单PDF 配对）
覆盖11个学院: 社会/材化/物理/外国语/轨道交通/未来科学与工程/教育/商(会计)/
机电/纺织与服装/沙钢钢铁(金属材料与先进制造)。
复试端=各学院复试录取实施细则附件1(一志愿复试名单,3月发布);
录取端=各学院2026年硕士研究生招生拟录取名单公示PDF(含调剂录取,按考生编号
前5位!=10285剔除)。调剂复试名单不并入(保持一志愿口径)。
未覆盖: 计算机(复试名单有,拟录取PDF未检索到)、文、医学部、艺术、能源、MPA等。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, aggregate, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '苏州大学'
CODE = '10285'
MIG_NO = 71
CAND = re.compile(r'\b(\d{15})\b')

U = 'https://{}'
# (college, fushi_pdf_urls[], admit_pdf_urls[])
SOURCES = [
    ('社会学院',
     ['https://shxy.suda.edu.cn/_upload/article/files/33/d5/6439926e40b59e79aea437393b20/1c44cae5-f844-44b3-a2b5-fe92fced304a.pdf'],
     ['https://shxy.suda.edu.cn/_upload/article/files/56/aa/61f38ed342909a0b499368beddae/12e1dd2b-4bb5-4b6b-b218-af2907cb1ed8.pdf']),
    ('材料与化学化工学部',
     ['https://chemistry.suda.edu.cn/_upload/article/files/6f/5e/05c948584984a25d7e4ba799488e/ded9d0cc-610d-4a27-85af-29c745223ca8.pdf'],
     ['https://chemistry.suda.edu.cn/_upload/article/files/98/36/46e80e6d4d45b6bfd09731a69111/c957a638-2fb3-4f6b-a888-67b5c6e77c21.pdf']),
    ('物理科学与技术学院',
     ['https://physics.suda.edu.cn/_upload/article/files/97/13/0c47e523432ab84b28bc284fc963/695fe19e-bc97-4ac6-a9bc-d0ea79f8fb05.pdf'],
     ['https://physics.suda.edu.cn/_upload/article/files/8f/52/4adc6a524df0802a23a477ee1d0c/085fb7a3-9c2c-4282-8c4f-dfc2c1ae338e.pdf']),
    ('外国语学院',
     ['https://sfl.suda.edu.cn/_upload/article/files/89/4c/d705f50b446380583336c9d131b8/8aa78eb9-1965-4c38-b151-ccc46b472da2.pdf',
      'https://sfl.suda.edu.cn/_upload/article/files/89/4c/d705f50b446380583336c9d131b8/f6afd604-334b-4a4c-80e7-11ad9bdf9718.pdf'],
     ['https://sis.suda.edu.cn/_upload/article/files/48/7f/7a8b7cfd42e3bcd8ab832e84973f/f74735be-8bbc-45ee-8c2b-27385b71f164.pdf']),
    ('轨道交通学院',
     ['https://jtxy.suda.edu.cn/_upload/article/files/6d/57/77b59b824e9582fb04b8c319f9ac/125c047d-426c-4838-a4f4-d390d3164d24.pdf',
      'https://jtxy.suda.edu.cn/_upload/article/files/6d/57/77b59b824e9582fb04b8c319f9ac/6cb677ce-bc11-4048-bd64-013f0d1db535.pdf'],
     ['https://jtxy.suda.edu.cn/_upload/article/files/32/9c/283c689a43d486853d5738b7554b/8f10295d-dcc1-4f97-b97e-898f33d9ee86.pdf']),
    ('未来科学与工程学院',
     ['https://future.suda.edu.cn/_upload/article/files/92/58/4fea44164c85bb42074631b78e84/075b598e-6636-490e-865f-157525a0aec9.pdf'],
     ['https://future.suda.edu.cn/_upload/article/files/5d/8d/5e71f56c4c129fb87c4e2db48c75/bb4dffdf-df7d-4e98-b0df-03a6dfdce336.pdf']),
    ('教育学院',
     ['https://jyxy.suda.edu.cn/_upload/article/files/f1/ee/ebafbc514517a46c5ba6cd7965f1/9eb010d8-d7df-4b92-8366-6802611473f7.pdf'],
     ['https://jyxy.suda.edu.cn/_upload/article/files/0e/c6/59f9ebb04176ab28380620d9f838/6230ded1-162c-444e-8c94-e9b532b228ae.pdf']),
    ('商学院',
     ['https://sxy.suda.edu.cn/_upload/article/files/08/fb/5f6fafcb4fd3a2f4b5d554948561/3ac5496b-a153-4a1f-802a-97b8a54cc05c.pdf'],
     ['https://sxy.suda.edu.cn/_upload/article/files/bb/9a/0099ed414e71825e3dd47457d3dc/3be4bfc3-53d9-4739-87c1-eb29e7a9bb07.pdf']),
    ('机电工程学院',
     ['PAGE:https://jdxy.suda.edu.cn/8d/13/c12042a691475/page.htm'],
     ['https://jdxy.suda.edu.cn/_upload/article/files/9a/48/3d8d61014a25947272082e492cd5/7a3b1c8b-335c-4f1b-8c27-6d9e406ba1e5.pdf']),
    ('纺织与服装工程学院',
     ['PAGE:https://textile.suda.edu.cn/8d/c0/c6584a691648/page.htm'],
     ['https://textile.suda.edu.cn/_upload/article/files/d9/d2/d93ad93f4f0e81fe7ee846cc31ef/9e1d4eba-f442-41f9-a128-227af7504f8e.pdf']),
    ('金属材料与先进制造学院',
     ['https://ssis.suda.edu.cn/_upload/article/files/b2/5f/42993e3d4d85a9d3dd40d887727b/7fc1668a-a60e-4ebd-9af7-8181a5c9142b.pdf',
      'https://ssis.suda.edu.cn/_upload/article/files/b2/5f/42993e3d4d85a9d3dd40d887727b/b39c3520-7f98-4cb6-bea2-8210ab831c05.pdf'],
     ['https://ssis.suda.edu.cn/_upload/article/files/7c/ec/87d3588b47f29c7f7e525136adfe/2a67448d-e5d1-4b25-abc1-b317ff9b8738.pdf']),
]

RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)


def load(url, tag):
    fn = re.sub(r'[^\w.-]', '_', url.split('/')[-1])[:40] + '_' + tag
    p = os.path.join(RAW, fn)
    if not os.path.exists(p):
        save_raw(SCHOOL, fn, fetch(url))
    return p


def expand_page(url):
    """细则 page.htm → 全部 PDF 附件链接(复试名单+细则+须知,解析端自动跳过非名单)"""
    h = fetch(url).decode('utf-8', 'ignore')
    host = url.split('/')[2]
    cands = []
    for m in re.finditer(r'((?:https?://[^"\']*?suda\.edu\.cn)?/?_upload/article/files/[^"\']+?\.pdf)', h, re.I):
        lk = m.group(1)
        if lk.startswith('/'):
            lk = f'https://{host}{lk}'
        if lk not in cands:
            cands.append(lk)
    return cands


def find_col(header, *kws):
    for j, h in enumerate(header):
        hs = re.sub(r'\s+', '', h or '')
        if any(k in hs for k in kws):
            return j
    return None


def parse_name_list(path, college, kind):
    """复试名单/拟录取名单 PDF → std rows。
    识别: 考生编号列 + (报考|拟录取)专业代码/名称列 + 学习方式列。"""
    rows = []
    for _, t in parse_pdf_tables(path):
        hi = None
        for i, r in enumerate(t[:6]):
            if any('考生编号' in (c or '') for c in r):
                hi = i
                break
        if hi is None:
            continue
        header = t[hi]
        c_cand = find_col(header, '考生编号', '准考证')
        c_code = find_col(header, '专业代码')
        c_maj = find_col(header, '专业名称', '报考专业', '拟录取专业')
        c_mode = find_col(header, '学习方式', '学习形式')
        c_note = find_col(header, '备注')
        c_cat = find_col(header, '考试类别')
        if c_cand is None:
            continue
        for r in t[hi + 1:]:
            r = list(r) + [''] * (len(header) - len(r))
            m = CAND.search(r[c_cand] or '') or CAND.search(' '.join(r))
            if not m:
                continue
            cand = m.group(1)
            code = re.sub(r'\s+', '', r[c_code] or '') if c_code is not None else ''
            major = re.sub(r'\s+', '', r[c_maj] or '') if c_maj is not None else ''
            if c_maj is not None and not code:
                m2 = re.match(r'(\d{5}[0-9A-Z]\d?|\d{6})(.+)', major)
                if m2:
                    code, major = m2.group(1), m2.group(2)
            mode = re.sub(r'\s+', '', r[c_mode] or '') if c_mode is not None else ''
            direction = '非全日制' if '非全' in mode else ('全日制' if '全' in mode else '')
            note = re.sub(r'\s+', '', r[c_note] or '') if c_note is not None else ''
            cat = re.sub(r'\s+', '', r[c_cat] or '') if c_cat is not None else ''
            if cat and '统考' not in cat:
                continue  # 单独考试/其他不算统考
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand, 'kind': kind,
                         'note': 'tiaoji' if '调剂' in note else '', 'name': ''})
    return rows


def main():
    all_rows, stats = [], {}
    for college, fushi_urls, admit_urls in SOURCES:
        fs_n = ad_n = 0
        for u in fushi_urls:
            if u.startswith('PAGE:'):
                for lk in expand_page(u[5:]):
                    try:
                        p = load(lk, 'fushi')
                    except Exception:
                        continue
                    rs = parse_name_list(p, college, '复试')
                    fs_n += len(rs)
                    all_rows.extend(rs)
                continue
            try:
                p = load(u, 'fushi')
            except Exception as e:
                stats[college + '_fushi'] = f'FAIL {e}'
                continue
            rs = parse_name_list(p, college, '复试')
            fs_n += len(rs)
            all_rows.extend(rs)
        for u in admit_urls:
            try:
                p = load(u, 'admit')
            except Exception as e:
                stats[college + '_admit'] = f'FAIL {e}'
                continue
            rs = parse_name_list(p, college, '拟录取')
            ad_n += len(rs)
            all_rows.extend(rs)
        stats[college] = {'fushi': fs_n, 'admit': ad_n}
        print(f'  {college}: 复试{fs_n} 拟录取{ad_n}')

    agg = aggregate(all_rows, CODE)
    # 质量红线: 组内 录取>复试 → 剔除该组并记问题
    problems, report = verify(agg, SCHOOL)
    for college, _, _ in SOURCES:
        st = stats.get(college, {})
        if st.get('fushi') == 0 or st.get('admit') == 0:
            problems.append(f'{college}: 复试{st.get("fushi")}/拟录取{st.get("admit")} — '
                            f'部分PDF为矢量转曲(无文本层,find_tables/get_text均为空),本机无OCR,该学院未产出')
    problems.append('轨道交通学院086100交通运输等组: 复试名单第二份PDF为矢量件无法解析,复试端不全已按红线剔组')
    bad = [k for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']]
    for k in bad:
        problems.append(f'录取>复试(名单不全,剔除该组) {k} 复试{agg[k]["fushi"]}/录取{agg[k]["luqu"]}')
        del agg[k]
    zero_fs = [k for k, a in agg.items() if a['fushi'] == 0]
    for k in zero_fs:
        problems.append(f'复试端缺失(剔除该组) {k}')
        del agg[k]
    scope = ('学院级配对:复试端=各学院复试录取实施细则附件1一志愿复试名单(3月);'
             '录取端=学院2026拟录取名单公示PDF(全国统考行,调剂按考生编号前5位!=10285剔除);'
             '覆盖11学院:社会/材化/物理/外国语/轨道交通/未来/教育/商(会计)/机电/纺织/金属材料的先进制造;'
             '计算机、文、医学部等未覆盖(partial)。')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'suda.edu.cn各学院官网',
        'label': '苏州大学2026年硕士研究生学院复试名单+拟录取名单公示(部分学院)',
        'article_url': 'https://chemistry.suda.edu.cn/8d/a2/c16711a691618/page.htm',
        'title': '苏州大学2026年硕士研究生复试名单/拟录取名单公示(学院级)',
        'file': f'复录比管线/原始件/{SCHOOL}/',
    }, MIG_NO, scope_extra=scope)
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG_NO, 'rows': n})
    log_source(SCHOOL, [
        '苏州大学各学院官网 复试录取实施细则(附件1复试名单)+拟录取名单公示PDF',
        '示例: https://chemistry.suda.edu.cn/8d/a2/c16711a691618/page.htm 材化部细则',
        '示例: https://sis.suda.edu.cn/91/af/c11830a692655/page.htm 外国语拟录取',
    ] + [u for _, fs, ad in SOURCES for u in fs + ad if not u.startswith('PAGE:')])


if __name__ == '__main__':
    main()
