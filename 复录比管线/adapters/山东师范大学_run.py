# -*- coding: utf-8 -*-
"""山东师范大学 2026 复录比推算（校级双端名单，文本行解析）
来源: yjszs.sdnu.edu.cn
  - 复试端: 2026年硕士研究生招生考试一志愿考生复试名单(PDF 76页)
  - 录取端: 2026年硕士研究生统考考生拟录取名单公示(不含推免, PDF 85页) info/1026/5135.htm
行结构(复试): 学院代码 学院名称 专业代码 专业名称 研究方向 学习形式 姓名 考生编号 成绩...
行结构(拟录取): 学院名称 专业代码 专业名称 研究方向代码 学习方式 录取类别 考生编号 姓名 成绩...
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import aggregate, verify, emit_migration, out_json, log_source
import pymupdf

SCHOOL = '山东师范大学'
CODE = '10445'
MIG_NO = 152
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)

CODE_RE = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')
CAND_RE = re.compile(r'^\d{15}$')
MODES = ('全日制', '非全日制')
DIRECTION_RE = re.compile(r'^\d{2}$')


def get_lines(path):
    doc = pymupdf.open(path)
    out = []
    for page in doc:
        for ln in page.get_text().splitlines():
            ln = ln.strip()
            if ln:
                out.append(ln)
    return out


CODE_TAIL_RE = re.compile(r'^(.*?)(\d{6}|\d{4}[A-Z]\d)$')


def _backward(lines, i):
    """从考生编号位置 i 向前解析: i-1 姓名/类别, i-2 学习方式, i-3 方向,
    再向前扫描专业代码, 代码前一行=学院; 专业名=代码行~方向行之间(可跨行)。
    兼容学院名与代码粘连('化学化工与材料科学学045106')。"""
    mode = lines[i - 2]
    if mode not in MODES:
        return None
    code, college, j = '', '', -1
    for k in range(i - 4, max(0, i - 9), -1):
        if CODE_RE.match(lines[k]):
            code, j = lines[k], k
            college = lines[k - 1] if k >= 1 else ''
            break
        mt = CODE_TAIL_RE.match(lines[k])
        if mt and mt.group(1) and not mt.group(1).isdigit():
            code, j = mt.group(2), k
            college = mt.group(1)
            break
    if j < 0:
        return None
    major = ''.join(lines[j + 1: i - 3])
    return college, code, major, mode


def parse_fushi(path):
    lines = get_lines(path)
    rows, dropped = [], 0
    for i, ln in enumerate(lines):
        if not CAND_RE.match(ln):
            continue
        if i < 7:
            dropped += 1
            continue
        r = _backward(lines, i)
        if not r:
            dropped += 1
            continue
        college, code, major, mode = r
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': mode, 'cand': ln, 'name': lines[i - 1], 'kind': '复试', 'note': ''})
    return rows, dropped


def parse_luqu(path):
    lines = get_lines(path)
    rows, dropped = [], 0
    for i, ln in enumerate(lines):
        if not CAND_RE.match(ln):
            continue
        if i < 6:
            dropped += 1
            continue
        r = _backward(lines, i)
        if not r:
            dropped += 1
            continue
        college, code, major, mode = r
        name = lines[i + 1] if i + 1 < len(lines) else ''
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': mode, 'cand': ln, 'name': name, 'kind': '拟录取', 'note': ''})
    return rows, dropped


def main():
    fushi, d1 = parse_fushi(os.path.join(RAW, '复试名单_一志愿.pdf'))
    luqu, d2 = parse_luqu(os.path.join(RAW, '拟录取名单_统考.pdf'))
    print(f'复试 {len(fushi)} (丢弃{d1}) / 拟录取 {len(luqu)} (丢弃{d2})')
    n_foreign_fs = sum(1 for r in fushi if not r['cand'].startswith(CODE))
    n_foreign_lq = sum(1 for r in luqu if not r['cand'].startswith(CODE))
    print(f'复试端非本校编号 {n_foreign_fs}; 拟录取端非本校编号(调剂) {n_foreign_lq}')
    problems = []
    if d1 or d2:
        problems.append(f'解析丢弃行: 复试{d1} 拟录取{d2}')
    all_rows = fushi + luqu
    agg = aggregate(all_rows, CODE)
    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    for ln in report:
        print(ln)
    scope_extra = ('复试端=2026年一志愿考生复试名单(全校PDF);'
                   '录取端=2026年统考考生拟录取名单公示(不含推免),调剂按考生编号前5位!=10445剔除;'
                   '名单含研究方向,按(学院,专业代码,专业名称,学习方式)聚合')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'www.yjszs.sdnu.edu.cn',
        'label': '山东师范大学2026年一志愿考生复试名单+统考考生拟录取名单公示',
        'article_url': 'https://www.yjszs.sdnu.edu.cn/info/1026/5135.htm',
        'title': '山东师范大学2026年硕士研究生一志愿复试名单及统考拟录取名单公示',
        'file': '复录比管线/原始件/山东师范大学/',
    }, MIG_NO, scope_extra=scope_extra)
    out_json(SCHOOL, {'stats': {'复试': len(fushi), '拟录取': len(luqu),
                                'drop_fushi': d1, 'drop_luqu': d2,
                                'foreign_fushi': n_foreign_fs, 'foreign_luqu': n_foreign_lq},
                      'problems': problems, 'report': report, 'mig': MIG_NO, 'rows': n})
    log_source(SCHOOL, [
        'https://www.yjszs.sdnu.edu.cn/info/1026/5135.htm | 统考拟录取名单公示(不含推免) | 2026-05-06',
        '一志愿复试名单PDF __local/E/00/37/8935D71FAE68672F9C0753B58DB_2C3B9920_FB157.pdf',
        '拟录取PDF __local/2/54/71/902D6A00DB833E00B68F8E7055E_B690D33E_BBBCB.pdf',
        f'复试{len(fushi)}/拟录取{len(luqu)}; mig {MIG_NO:04d} -> {n} rows'])
    print('migration:', path, 'rows:', n)
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
