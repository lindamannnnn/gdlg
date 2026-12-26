# -*- coding: utf-8 -*-
"""深圳大学 2026 复录比推算（partial，B类学院级分散）
覆盖:
  1) 机电与控制工程学院: 拟录取情况及复试成绩公示 4 个 PDF(双端单表,
     081100控制科学与工程/080200机械工程/085406控制工程/085501机械工程)
  2) 教育学部: 复试名单.xls(257人一志愿复试,无专业列) + 拟录取名单PDF×3
     (全日制/非全日制/调剂分开) → 学部级聚合
未覆盖: 全校统考拟录取汇总(4472人,yz.szu.edu.cn附件已撤)、医学部/心理学院等
多数学院名单公示期结束附件已撤。
口径: 复录比=复试人数÷统考录取; 调剂按考生编号前5位!=10590 及调剂批次文件识别。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, pdf_text_lines,
                      aggregate, verify, emit_migration, out_json, log_source)

SCHOOL = '深圳大学'
CODE = '10590'
MIG_NO = 70
CAND = re.compile(r'\b(\d{15})\b')
MAJ = re.compile(r'专业序号：\s*\d+\s*(学术学位|专业学位)?\s*(\d{6})\s*(\S+)')

CMCE_PAGE = 'https://cmce.szu.edu.cn/info/1016/7915.htm'
FE_FUSHI_XLS = ('https://fe.szu.edu.cn/system/_content/download.jsp?'
                'urltype=news.DownloadAttachUrl&owner=1848532295&wbfileid=2417A1939DCE0E475D28909200D87DC8')
FE_ADMIT_PAGE = 'https://fe.szu.edu.cn/info/1016/3716.htm'
FE_BASE = 'https://fe.szu.edu.cn'
FE_PDFS = [  # (wbfileid, 文件名, 批次标签)
    ('0CA2DB1995F2E1B523AD05F63E43595C', 'fe_拟录取_全日制.pdf', '全日制'),
    ('8AA59E8030314135A59E4A74352F7D31', 'fe_拟录取_非全.pdf', '非全日制'),
    ('FD102D7272456C60487FC062DDA16D0C', 'fe_拟录取_调剂.pdf', '调剂批'),
]


def major_from_title(path):
    """PDF 文本行里找「专业序号：xxx 学术学位 081100控制科学与工程」"""
    for _, ln in pdf_text_lines(path):
        m = MAJ.search(ln.replace(' ', ' '))
        if m:
            kind, code, major = m.group(1) or '', m.group(2), m.group(3)
            return code, re.sub(r'\s+', '', major), kind
    return '', '', ''


def parse_score_pdf(path):
    """深大「拟录取名单」双端表 → std rows。
    列: 序号/考生编号/姓名/录取情况/备注/初试总分/复试成绩×5/复试总分/总成绩/..."""
    rows = []
    for _, t in parse_pdf_tables(path):
        hi = None
        for i, r in enumerate(t[:5]):
            if any('考生编号' in (c or '') for c in r):
                hi = i
                break
        if hi is None:
            continue
        for r in t[hi + 1:]:
            cand = None
            for c in r[:3]:
                m = CAND.search(c or '')
                if m:
                    cand = m.group(1)
                    break
            if not cand:
                continue
            status = (r[3] or '').strip()
            note = (r[4] or '').strip()
            fs = (r[11] or '').strip() if len(r) > 11 else ''
            attended = bool(re.fullmatch(r'\d+(\.\d+)?', fs))
            is_yes = '拟录取' in status and '未' not in status and '候补' not in status
            if attended or is_yes:
                rows.append({'cand': cand, 'kind': '复试', 'note': ''})
            if is_yes:
                rows.append({'cand': cand, 'kind': '拟录取',
                             'note': 'tiaoji' if '调剂' in note + status else ''})
    return rows


def main():
    all_rows = []
    stats = {}

    # ---- 1) 机电与控制工程学院: 页面 → 4 个双端 PDF ----
    html = fetch(CMCE_PAGE).decode('utf-8', 'ignore')
    save_raw(SCHOOL, 'cmce_7915_page.html', html)
    links = re.findall(r'href="([^"]*download\.jsp[^"]*)"[^>]*>\s*(?:附件【)?([^]<]{0,40})', html)
    n_cmce = 0
    for lk, label in links:
        if not lk.startswith('http'):
            lk = 'https://cmce.szu.edu.cn' + lk
        label = re.sub(r'[】\s]', '', label)
        fn = f'cmce_{label}.pdf'
        p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         '原始件', SCHOOL, fn)
        if not os.path.exists(p):
            d = fetch(lk)
            if d[:4] != b'%PDF':
                print('  skip non-pdf', fn)
                continue
            save_raw(SCHOOL, fn, d)
        code, major, kind = major_from_title(p)
        if not code:  # 从文件名兜底
            m2 = re.match(r'(\d{6})(.+)', re.sub(r'\.pdf$', '', label, flags=re.I))
            if m2:
                code, major = m2.group(1), m2.group(2)
        rs = parse_score_pdf(p)
        for r in rs:
            r.update({'college': '机电与控制工程学院', 'code': code,
                      'major': major, 'direction': '全日制', 'name': ''})
        all_rows.extend(rs)
        stats[fn] = {'code': code, 'major': major, 'rows': len(rs)}
        n_cmce += 1
        print(f'  cmce {fn}: {code} {major} rows={len(rs)}')

    # ---- 2) 教育学部: 复试名单.xls + 拟录取 PDF×3 ----
    import xlrd
    raw = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                       '原始件', SCHOOL)
    xls = os.path.join(raw, 'fe_复试名单.xls')
    if not os.path.exists(xls):
        save_raw(SCHOOL, 'fe_复试名单.xls', fetch(FE_FUSHI_XLS))
    wb = xlrd.open_workbook(xls)
    sh = wb.sheet_by_index(0)
    n_fe_fushi = 0
    for i in range(1, sh.nrows):
        v = sh.cell_value(i, 1)
        cand = str(int(v)) if isinstance(v, float) else str(v).strip()
        if len(cand) != 15:
            continue
        all_rows.append({'college': '教育学部', 'code': '', 'major': '',
                         'direction': '', 'cand': cand, 'kind': '复试',
                         'note': '', 'name': ''})
        n_fe_fushi += 1
    stats['fe_复试名单.xls'] = {'fushi': n_fe_fushi}
    fe_tj_extra = 0  # 调剂批中考生编号仍为本校(校内调剂),aggregate按编号识别不到,手工补
    for fid, fn, tag in FE_PDFS:
        p = os.path.join(raw, fn)
        if not os.path.exists(p):
            u = (f'{FE_BASE}/system/_content/download.jsp?urltype=news.DownloadAttachUrl'
                 f'&owner=1848532295&wbfileid={fid}')
            save_raw(SCHOOL, fn, fetch(u))
        rs = parse_score_pdf(p)
        for r in rs:
            r.update({'college': '教育学部', 'code': '', 'major': '',
                      'direction': '', 'name': ''})
            if r['kind'] == '复试':
                continue  # 复试端以复试名单xls为准,拟录取PDF只取录取端
        admit = [r for r in rs if r['kind'] == '拟录取']
        if tag == '调剂批':
            for r in admit:
                r['note'] = 'tiaoji'
                if r['cand'].startswith(CODE):
                    fe_tj_extra += 1
        all_rows.extend(admit)
        stats[fn] = {'admit_rows': len(admit), 'tag': tag}
        print(f'  fe {fn}: admit={len(admit)} ({tag})')

    agg = aggregate(all_rows, CODE)
    if fe_tj_extra:
        k = ('教育学部', '', '', '')
        if k in agg:
            agg[k]['luqu_tiaoji'] += fe_tj_extra
        stats['fe_调剂批本校编号补记'] = fe_tj_extra
    problems, report = verify(agg, SCHOOL)
    problems.append('partial: 全校统考拟录取汇总页附件已撤;仅覆盖机电学院(4专业双端)+教育学部(学部级);'
                    '医学部/心理学院/法学院等多数学院名单公示结束附件已撤')
    scope = ('覆盖:机电与控制工程学院4个专业双端表(复试成绩+录取情况同表);'
             '教育学部=复试名单xls(一志愿,无专业列,学部级聚合)+拟录取PDF(全日制/非全/调剂分批,调剂批整批记调剂);'
             '其余学院公示附件已撤,partial。')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'cmce.szu.edu.cn/fe.szu.edu.cn',
        'label': '深圳大学2026年硕士研究生学院复试结果/拟录取公示(部分学院)',
        'article_url': CMCE_PAGE,
        'title': '深圳大学2026年硕士研究生拟录取情况及复试成绩公示(学院级,部分)',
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
        f'{CMCE_PAGE} | 机电与控制工程学院拟录取情况及复试成绩公示 | 4个双端PDF',
        f'{FE_ADMIT_PAGE} | 教育学部拟录取名单公示 | 全日制/非全/调剂 3 PDF',
        f'https://fe.szu.edu.cn/info/1016/3596.htm | 教育学部复试工作细则 | 附件复试名单.xls {n_fe_fushi}行',
        'https://yz.szu.edu.cn/info/1031/14666.htm | 全校统考拟录取4472人公示 | 附件已撤下,无法获取',
    ])


if __name__ == '__main__':
    main()
