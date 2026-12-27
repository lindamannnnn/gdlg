# -*- coding: utf-8 -*-
"""河北大学 2026 复录比推算（全校双端名单）
来源: yjsy.hbu.cn 信息公开栏
  - 一志愿考生复试名单(第一~四批, 普通计划+士兵+少干) → 复试端
  - 一志愿待录取考生名单(两批) + 调剂待录取考生名单 → 录取端
附件经 VSB download.jsp 验证码下载(会话+人工识码), 见 原始件/河北大学/来源.txt。
口径: 复录比=复试人数÷统考录取；统考录取=待录取(含调剂件)中考生编号前5位=10075者。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, aggregate, verify, emit_migration,
                      out_json, log_source, CAND_RE2)

SCHOOL = '河北大学'
CODE = '10075'
MIG_NO = 150
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)

FUSHI_FILES = ['复试1批_普通.pdf', '复试1批_士兵.pdf', '复试1批_少干.pdf',
               '复试2批_普通.pdf', '复试3批_普通.pdf', '复试4批_普通.pdf']
LUQU_FILES = ['待录取_一志愿.pdf', '待录取_一志愿2批.pdf', '待录取_调剂.pdf']

CODE_RE = re.compile(r'^(\d{6}|\d{5}Z\d|\d{4}Z\d{2})$')


def norm(s):
    return re.sub(r'\s+', '', s or '')


def parse_fushi(path):
    """复试名单表: 学院编号|学院名称|考生编号|姓名|报考专业代码|报考专业名称|报考学习方式|初试总分|科目1-4|备注"""
    rows = []
    n_tab = 0
    for pno, tab in parse_pdf_tables(path):
        n_tab += 1
        for r in tab:
            cells = [norm(c) for c in r]
            joined = ' '.join(cells)
            m = CAND_RE2.search(joined)
            if not m or '考生编号' in joined:
                continue
            cand = m.group(1)
            ci = next((i for i, c in enumerate(cells) if cand in c), None)
            college = cells[ci - 1] if ci and ci >= 1 else ''
            code, major, mode = '', '', ''
            for c in cells[ci + 1:]:
                if CODE_RE.match(c) and not code:
                    code = c
                elif c in ('全日制', '非全日制'):
                    mode = c
                elif code and not major and not re.fullmatch(r'[\d.]+', c):
                    major = c
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': mode, 'cand': cand, 'kind': '复试', 'note': ''})
    return rows, n_tab


def parse_luqu(path):
    """待录取表: 考生编号|姓名|院系所名称|报考专业代码|报考专业名称|报考学习方式|初试总分|复试成绩|总成绩|备注(拟录取)"""
    rows = []
    n_tab = 0
    for pno, tab in parse_pdf_tables(path):
        n_tab += 1
        for r in tab:
            cells = [norm(c) for c in r]
            joined = ' '.join(cells)
            m = CAND_RE2.search(joined)
            if not m or '考生编号' in joined:
                continue
            cand = m.group(1)
            ci = next((i for i, c in enumerate(cells) if cand in c), None)
            rest = cells[ci + 1:]
            college = rest[1] if len(rest) > 1 else ''
            code, major, mode = '', '', ''
            for c in rest:
                if CODE_RE.match(c) and not code:
                    code = c
                elif c in ('全日制', '非全日制'):
                    mode = c
                elif code and not major and not re.fullmatch(r'[\d.]+', c) and c not in ('拟录取',):
                    major = c
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': mode, 'cand': cand, 'kind': '拟录取', 'note': ''})
    return rows, n_tab


def cross_page_check(path):
    """跨页续页检查: 页面含>=5个考生编号但无表头关键词 → 警告"""
    import pymupdf
    doc = pymupdf.open(path)
    bad = []
    for pno, page in enumerate(doc):
        t = page.get_text()
        n_cand = len(CAND_RE2.findall(t))
        if n_cand >= 5 and '考生编号' not in t:
            bad.append((pno, n_cand))
    return bad


def main():
    all_rows, stats, problems = [], {}, []
    for f in FUSHI_FILES:
        p = os.path.join(RAW, f)
        rows, nt = parse_fushi(p)
        bad = cross_page_check(p)
        if bad:
            problems.append(f'{f} 跨页无表头页: {bad}')
        stats[f] = {'tables': nt, 'rows': len(rows), 'bad_pages': bad}
        all_rows.extend(rows)
        print(f, 'tables', nt, 'rows', len(rows), 'bad_pages', bad)
    for f in LUQU_FILES:
        p = os.path.join(RAW, f)
        rows, nt = parse_luqu(p)
        bad = cross_page_check(p)
        if bad:
            problems.append(f'{f} 跨页无表头页: {bad}')
        stats[f] = {'tables': nt, 'rows': len(rows), 'bad_pages': bad}
        all_rows.extend(rows)
        print(f, 'tables', nt, 'rows', len(rows), 'bad_pages', bad)

    agg = aggregate(all_rows, CODE)
    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    # 组级 ratio<1 检查
    dropped = []
    for k, a in agg.items():
        tk = a['luqu'] - a['luqu_tiaoji']
        if tk > a['fushi'] and a['fushi'] > 0:
            dropped.append((k, a['fushi'], tk))
    if dropped:
        problems.append(f'录取>复试的组(emit时该校级错位需核查): {dropped[:10]}')
    for ln in report:
        print(ln)

    scope_extra = ('复试端=一志愿复试名单第一~四批(普通+士兵+少干计划,为进入复试名单含可能缺考者);'
                   '录取端=一志愿待录取名单两批+调剂待录取名单,调剂按考生编号前5位!=10075剔除;'
                   '名单按(学院,专业代码,专业名称,学习方式)聚合')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjsy.hbu.cn',
        'label': '河北大学2026年硕士研究生一志愿复试名单(四批)+一志愿/调剂待录取考生名单公示',
        'article_url': 'https://yjsy.hbu.cn/zsgz/xxgk.htm',
        'title': '河北大学2026年硕士研究生招生考试一志愿考生复试名单及待录取考生名单公示',
        'file': '复录比管线/原始件/河北大学/',
    }, MIG_NO, scope_extra=scope_extra)
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG_NO, 'rows': n})
    log_source(SCHOOL, [
        'https://yjsy.hbu.cn/zsgz/xxgk.htm | 信息公开栏(全部7个公示页入口) | 2026-03/04',
        '附件经 download.jsp 验证码(人工识码)下载, 9个PDF齐全',
        f'mig {MIG_NO:04d} -> {n} rows'])
    print('migration:', path, 'rows:', n)
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
