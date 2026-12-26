# -*- coding: utf-8 -*-
"""南昌航空大学 2026 复录比推算（路线c: 全校一志愿复试名单PDF + 全校拟录取名单PDF 配对）
复试端: yjs.nchu.edu.cn 2026-03-15 附件1《南昌航空大学2026年硕士研究生招生
        一志愿考生复试名单.pdf》(学院代码/学院名称/专业代码/专业名称/研究方向/
        姓名/考生编号/各科成绩/总成绩/学习形式/备注)
录取端: yjs.nchu.edu.cn 2026-04-30 附件《南昌航空大学2026年硕士研究生
        拟录取名单.pdf》(不含推免生;考生编号/姓名/院系所码/院系所名称/
        专业代码/专业名称/学习方式/初试总分/复试成绩/加权总成绩/备注)
口径: 复录比=一志愿复试人数÷一志愿统考录取;拟录取名单已不含推免;
      调剂按考生编号前5位!=10406剔除;按(学院,专业代码,学习方式)配对。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, aggregate, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '南昌航空大学'
CODE = '10406'
MIG_NO = 81
FUSHI_URL = ('https://yjs.nchu.edu.cn/upload/yjs/contentmanage/article/file/2026/03/15/'
             '%E9%99%84%E4%BB%B61%EF%BC%9A%E5%8D%97%E6%98%8C%E8%88%AA%E7%A9%BA%E5%A4%A7'
             '%E5%AD%A62026%E5%B9%B4%E7%A1%95%E5%A3%AB%E7%A0%94%E7%A9%B6%E7%94%9F%E6%8B%9B'
             '%E7%94%9F%E4%B8%80%E5%BF%97%E6%84%BF%E8%80%83%E7%94%9F%E5%A4%8D%E8%AF%95'
             '%E5%90%8D%E5%8D%95.pdf')
ADMIT_URL = ('https://yjs.nchu.edu.cn/upload/yjs/contentmanage/article/file/2026/04/30/'
             '%E5%8D%97%E6%98%8C%E8%88%AA%E7%A9%BA%E5%A4%A7%E5%AD%A62026%E5%B9%B4%E7%A1%95'
             '%E5%A3%AB%E7%A0%94%E7%A9%B6%E7%94%9F%E6%8B%9F%E5%BD%95%E5%8F%96%E5%90%8D%E5%8D%95.pdf')
FUSHI_PAGE = 'https://yjs.nchu.edu.cn/zsgz/tzgg0__xwdt/tzgg4/zsgg/content_188689'
ADMIT_PAGE = 'https://yjs.nchu.edu.cn/zsgz/tzgg0__xwdt/tzgg4/zsgg/content_190955'
CAND = re.compile(r'\b(\d{15})\b')
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)


def get(fn, url):
    p = os.path.join(RAW, fn)
    if not os.path.exists(p):
        save_raw(SCHOOL, fn, fetch(url))
    return p


def col_of(header, *kws):
    for j, hh in enumerate(header):
        if any(k in hh for k in kws):
            return j
    return None


def main():
    all_rows, stats, problems = [], {}, []

    # ---- 复试端: 全校一志愿复试名单 PDF ----
    fp = get('fushi_all.pdf', FUSHI_URL)
    n_fs = 0
    for _, t in parse_pdf_tables(fp):
        hi = None
        for i, r in enumerate(t[:5]):
            if any('考生编号' in (c or '') for c in r):
                hi = i
                break
        if hi is None:
            continue
        header = [re.sub(r'\s+', '', c or '') for c in t[hi]]
        c_col = col_of(header, '学院名称')
        c_code = col_of(header, '专业代码')
        c_maj = col_of(header, '专业名称')
        c_cand = col_of(header, '考生编号', '准考证')
        c_mode = col_of(header, '学习形式', '学习方式')
        c_note = col_of(header, '备注')
        if c_cand is None:
            continue
        for r in t[hi + 1:]:
            r = list(r) + [''] * (len(header) - len(r))
            m = CAND.search(r[c_cand] or '') or CAND.search(' '.join(r))
            if not m:
                continue
            note = re.sub(r'\s+', '', r[c_note] or '') if c_note is not None else ''
            if any(k in note for k in ('放弃', '未参加', '缺考')):
                continue
            code = re.sub(r'\s+', '', r[c_code] or '') if c_code is not None else ''
            if code and not re.fullmatch(r'\d{5}[0-9A-Z]\d?', code):
                code = ''
            mode = re.sub(r'\s+', '', r[c_mode] or '') if c_mode is not None else ''
            all_rows.append({
                'college': re.sub(r'\s+', '', r[c_col] or '') if c_col is not None else '',
                'code': code,
                'major': re.sub(r'\s+', '', r[c_maj] or '') if c_maj is not None else '',
                'direction': '非全日制' if '非全' in mode else '全日制',
                'cand': m.group(1), 'kind': '复试', 'note': '', 'name': ''})
            n_fs += 1
    stats['fushi_all'] = n_fs
    print('fushi rows:', n_fs)

    # ---- 录取端: 全校拟录取名单 PDF(不含推免) ----
    ap = get('admit_all.pdf', ADMIT_URL)
    n_ad = 0
    for _, t in parse_pdf_tables(ap):
        hi = None
        for i, r in enumerate(t[:5]):
            if any('考生编号' in (c or '') for c in r):
                hi = i
                break
        if hi is None:
            continue
        header = [re.sub(r'\s+', '', c or '') for c in t[hi]]
        c_col = col_of(header, '院系所名称')
        c_code = col_of(header, '专业代码')
        c_maj = col_of(header, '专业名称')
        c_cand = col_of(header, '考生编号', '准考证')
        c_mode = col_of(header, '学习方式', '学习形式')
        if c_cand is None:
            continue
        for r in t[hi + 1:]:
            r = list(r) + [''] * (len(header) - len(r))
            m = CAND.search(r[c_cand] or '') if c_cand is not None else None
            if not m:
                continue
            mode = re.sub(r'\s+', '', r[c_mode] or '') if c_mode is not None else ''
            code = re.sub(r'\s+', '', r[c_code] or '') if c_code is not None else ''
            if code and not re.fullmatch(r'\d{5}[0-9A-Z]\d?', code):
                code = ''
            all_rows.append({
                'college': re.sub(r'\s+', '', r[c_col] or '') if c_col is not None else '',
                'code': code,
                'major': re.sub(r'\s+', '', r[c_maj] or '') if c_maj is not None else '',
                'direction': '非全日制' if '非全' in mode else '全日制',
                'cand': m.group(1), 'kind': '拟录取', 'note': '', 'name': ''})
            n_ad += 1
    stats['admit_all'] = n_ad
    print('admit rows:', n_ad)

    # ---- 年份校验 ----
    fs6 = sum(1 for r in all_rows if r['kind'] == '复试' and r['cand'].startswith(CODE + '6'))
    if n_fs and fs6 * 2 < n_fs:
        problems.append(f'复试名单104066占比异常({fs6}/{n_fs}),疑混入往年名单')

    # ---- 学院名归一化: 拟录取PDF院系所名称列截断(缺尾字'院'/'院）') ----
    def norm_college(name):
        if not name:
            return name
        if '（' in name and '）' not in name:
            name += '院）'
        elif not name.endswith('院') and not name.endswith('）'):
            name += '院'
        return name
    for r in all_rows:
        r['college'] = norm_college(r['college'])

    # ---- 学院名对齐检查 ----
    ad_colleges = {r['college'] for r in all_rows if r['kind'] == '拟录取'}
    fs_colleges = {r['college'] for r in all_rows if r['kind'] == '复试'}
    unmatched = sorted(c for c in fs_colleges if c not in ad_colleges)
    if unmatched:
        problems.append(f'复试端学院名在拟录取中不存在(将被孤立): {unmatched}')

    agg = aggregate(all_rows, CODE)
    problems0, report = verify(agg, SCHOOL)
    problems = problems0 + problems
    bad = [k for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']]
    for k in bad:
        problems.append(f'录取>复试(复试端缺失,剔组) {k} 复试{agg[k]["fushi"]}/录取{agg[k]["luqu"]}')
        del agg[k]
    scope = ('复试端=研招办2026-03-15全校一志愿考生复试名单PDF(学院/专业代码/研究方向/学习形式);'
             '录取端=研招办2026-04-30全校拟录取名单PDF(公示注明不含推免生);'
             '调剂按考生编号前5位!=10406剔除;按(学院,专业代码,学习方式)配对。')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjs.nchu.edu.cn',
        'label': '南昌航空大学2026年一志愿复试名单+拟录取名单(不含推免)',
        'article_url': FUSHI_PAGE,
        'title': '南昌航空大学2026年硕士研究生招生一志愿考生复试名单/拟录取名单公示',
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
        f'{FUSHI_PAGE} | 一志愿考生复试名单PDF | fushi_all.pdf {n_fs}行',
        f'{ADMIT_PAGE} | 拟录取名单PDF(不含推免) | admit_all.pdf {n_ad}行',
    ])


if __name__ == '__main__':
    main()
