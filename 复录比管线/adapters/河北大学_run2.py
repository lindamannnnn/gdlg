# -*- coding: utf-8 -*-
"""河北大学 2026 复录比推算（全校双端名单，文本行解析版）
表提取(find_tables)受竖排水印干扰失效，改用 get_text 行流解析。
行结构(复试): [学院编号3位] 学院名称 考生编号[ 姓名] [姓名] 专业代码 专业名称 学习方式 分数x5 [备注]
行结构(待录取): 考生编号 姓名 院系所名称 专业代码 专业名称 学习方式 初试总分 复试成绩 总成绩[ 备注]
水印行(河北大学研究生院字符碎片)按字符集过滤。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (aggregate, verify, emit_migration, out_json, log_source, CAND_RE2)
import pymupdf

SCHOOL = '河北大学'
CODE = '10075'
MIG_NO = 150
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)

FUSHI_FILES = ['复试1批_普通.pdf', '复试1批_士兵.pdf', '复试1批_少干.pdf',
               '复试2批_普通.pdf', '复试3批_普通.pdf', '复试4批_普通.pdf']
LUQU_FILES = ['待录取_一志愿.pdf', '待录取_一志愿2批.pdf', '待录取_调剂.pdf']

CODE_RE = re.compile(r'^(\d{6}|\d{4}[A-Z]\d|\d{4}[A-Z]\d{2})$')  # 含自设学科 1205Z1/0703J1
NUM_RE = re.compile(r'^[\d.]+$')
WATERMARK_CHARS = set('河北大学研究生院')
CAND_LINE_RE = re.compile(r'^(.*?)(\d{15})\s*(.*)$')
NAME_CODE_RE = re.compile(r'^(.+?)(\d{6}|\d{5}Z\d)$')      # '刘再强105105'
MODE_SUFFIX_RE = re.compile(r'^(.*?)(全日制|非全日制)$')     # '精神病与精神卫生学全日制'
COLLEGE_SUFFIX = ('学院', '大学', '中心', '研究院', '实验室', '基地', '医院', '学部', '系')


def split_name_college(s):
    """'赵玥璇经济学院' → ('赵玥璇','经济学院')；无法拆分返回 (s, '')。"""
    for n in (3, 2, 4):
        if len(s) > n and s[n:].endswith(COLLEGE_SUFFIX):
            return s[:n], s[n:]
    return s, ''

HEADER_TOKENS = {'考生编号', '姓名', '院系所名称', '报考专业代码', '报考专业名称',
                 '报考学习方式初试总分复试成绩总成绩', '备注', '学院编号', '学院名称',
                 '报考专业代码报考专业名称', '学院编号学院名称',
                 '报考学习方式初试总分科目一科目二科目三科目四备注',
                 '报考学习方式初试总分科目一科目二科目三科目四',
                 '初试总分', '复试成绩', '总成绩', '序号'}


def get_lines(path):
    doc = pymupdf.open(path)
    lines = []
    for page in doc:
        for ln in page.get_text().splitlines():
            ln = ln.strip()
            if not ln:
                continue
            if ln and all(c in WATERMARK_CHARS for c in ln):
                continue  # 水印碎片
            lines.append(ln)
    return lines


def parse_fushi(path):
    lines = get_lines(path)
    rows = []
    i = 0
    while i < len(lines):
        m = CAND_LINE_RE.match(lines[i])
        if not m or lines[i] in HEADER_TOKENS:
            i += 1
            continue
        pre, cand, post = m.group(1).strip(), m.group(2), m.group(3).strip()
        # 学院: 同一行 cand 前缀 > 前一行 > 前前两行(跳过3位学院编号)
        college = pre
        if not college:
            for j in (i - 1, i - 2):
                if j >= 0 and lines[j] not in HEADER_TOKENS \
                        and not NUM_RE.match(lines[j]) and not CAND_LINE_RE.match(lines[j]):
                    college = lines[j]
                    break
        # 姓名: 同行后缀, 否则下一行(若非代码); 姓名行可能粘连专业代码
        name = post
        j = i + 1
        if not name and j < len(lines) and not CODE_RE.match(lines[j]):
            name = lines[j]
            j += 1
        code = ''
        m2 = NAME_CODE_RE.match(name)
        if m2 and not CODE_RE.match(name):
            name, code = m2.group(1), m2.group(2)
        # 专业代码
        if not code and j < len(lines) and CODE_RE.match(lines[j]):
            code = lines[j]
            j += 1
        # 专业名称(可能粘连学习方式)
        major = ''
        if j < len(lines) and not NUM_RE.match(lines[j]) \
                and lines[j] not in ('全日制', '非全日制'):
            major = lines[j]
            j += 1
        mode = ''
        m3 = MODE_SUFFIX_RE.match(major)
        if m3:
            major, mode = m3.group(1), m3.group(2)
        # 学习方式
        if not mode and j < len(lines) and lines[j] in ('全日制', '非全日制'):
            mode = lines[j]
            j += 1
        # 备注: 后续首个非数字行(专项计划)
        note = ''
        k = j
        while k < len(lines) and k < j + 8:
            if CAND_LINE_RE.match(lines[k]):
                break
            if not NUM_RE.match(lines[k]) and lines[k] not in HEADER_TOKENS:
                note = lines[k]
                break
            k += 1
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': mode, 'cand': cand, 'name': name,
                     'kind': '复试', 'note': note})
        i = j
    return rows


def parse_luqu(path):
    lines = get_lines(path)
    rows = []
    i = 0
    while i < len(lines):
        m = CAND_LINE_RE.match(lines[i])
        if not m or lines[i] in HEADER_TOKENS:
            i += 1
            continue
        pre, cand, post = m.group(1).strip(), m.group(2), m.group(3).strip()
        name = post
        j = i + 1
        if not name and j < len(lines):
            name = lines[j]
            j += 1
        college = ''
        code = ''
        if j < len(lines) and CODE_RE.match(lines[j]):
            # 姓名行粘连了学院名: '赵玥璇经济学院'
            name, college = split_name_college(name)
            code = lines[j]
            j += 1
        else:
            college = lines[j] if j < len(lines) else ''
            j += 1
        if not code and j < len(lines) and CODE_RE.match(lines[j]):
            code = lines[j]
            j += 1
        major = ''
        if j < len(lines) and not NUM_RE.match(lines[j]) \
                and lines[j] not in ('全日制', '非全日制'):
            major = lines[j]
            j += 1
        mode = ''
        m3 = MODE_SUFFIX_RE.match(major)
        if m3:
            major, mode = m3.group(1), m3.group(2)
        if not mode and j < len(lines) and lines[j] in ('全日制', '非全日制'):
            mode = lines[j]
            j += 1
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': mode, 'cand': cand, 'name': name,
                     'kind': '拟录取', 'note': ''})
        i = j
    return rows


def main():
    all_rows, stats, problems = [], {}, []
    for f in FUSHI_FILES:
        rows = parse_fushi(os.path.join(RAW, f))
        bad_code = sum(1 for r in rows if not r['code'])
        bad_col = sum(1 for r in rows if not r['college'])
        stats[f] = {'rows': len(rows), 'no_code': bad_code, 'no_college': bad_col}
        if bad_code or bad_col:
            problems.append(f'{f}: 缺代码{bad_code} 缺学院{bad_col}')
        all_rows.extend(rows)
        print(f, 'rows', len(rows), 'no_code', bad_code, 'no_college', bad_col)
    n_fushi = len(all_rows)
    for f in LUQU_FILES:
        rows = parse_luqu(os.path.join(RAW, f))
        bad_code = sum(1 for r in rows if not r['code'])
        stats[f] = {'rows': len(rows), 'no_code': bad_code}
        if bad_code:
            problems.append(f'{f}: 缺代码{bad_code}')
        all_rows.extend(rows)
        print(f, 'rows', len(rows), 'no_code', bad_code)

    # 复试端一志愿一致性: 非10075开头的复试考生数
    n_foreign = sum(1 for r in all_rows[:n_fushi] if not r['cand'].startswith(CODE))
    print('复试端非本校编号(疑似混入调剂):', n_foreign)

    agg = aggregate(all_rows, CODE)
    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    for ln in report:
        print(ln)

    scope_extra = ('复试端=一志愿考生复试名单第一~四批(普通+士兵+少干计划,为进入复试名单);'
                   '录取端=一志愿待录取名单两批+调剂待录取名单,调剂按考生编号前5位!=10075剔除;'
                   '文本行解析(表格提取受竖排水印干扰失效,已过滤水印碎片);'
                   '名单按(学院,专业代码,专业名称,学习方式)聚合')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjsy.hbu.cn',
        'label': '河北大学2026年硕士研究生一志愿复试名单(四批)+一志愿/调剂待录取考生名单公示',
        'article_url': 'https://yjsy.hbu.cn/zsgz/xxgk.htm',
        'title': '河北大学2026年硕士研究生招生考试一志愿考生复试名单及待录取考生名单公示',
        'file': '复录比管线/原始件/河北大学/',
    }, MIG_NO, scope_extra=scope_extra)
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG_NO, 'rows': n,
                      'fushi_total': n_fushi, 'luqu_total': len(all_rows) - n_fushi})
    log_source(SCHOOL, [
        'https://yjsy.hbu.cn/zsgz/xxgk.htm | 信息公开栏 | 2026-03/04',
        '9个PDF齐全; 文本行解析(run2), 表格提取受竖排水印干扰失效',
        f'复试{n_fushi}/待录取{len(all_rows)-n_fushi}; mig {MIG_NO:04d} -> {n} rows'])
    print('migration:', path, 'rows:', n)
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
