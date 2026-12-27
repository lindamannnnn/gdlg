# -*- coding: utf-8 -*-
"""广州大学 2026 复录比推算（校级双端名单，文本行解析）
来源: yjsy.gzhu.edu.cn
  - 复试端: 《关于公布2026年硕士研究生招生复试分数线及复试有关事项的通知》附件一/二
    (复试名单_普通计划.pdf + 士兵计划.pdf) info/1006/113911.htm
  - 录取端: 《广州大学2026年硕士研究生拟录取名单公示》附件(全校) info/1006/114141.htm
拟录取表含「是否一志愿」列: 否=调剂(直接识别), 兼用考生编号前5位!=11078 交叉。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import aggregate, verify, emit_migration, out_json, log_source
import pymupdf

SCHOOL = '广州大学'
CODE = '11078'
MIG_NO = 151
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)

CODE_RE = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')
NUM_RE = re.compile(r'^[\d.]+$')
CAND_RE = re.compile(r'^(\d{15})$')
MODES = ('全日制', '非全日制')

HEADER_WORDS = {'考生编号', '姓名', '报考院系名称', '报考专业代码', '报考专业',
                '报考学习方式', '政治理论/管理', '类综合成绩', '外国语成', '绩',
                '业务课一', '业务课二', '初试总分', '考生姓名', '拟录取学院名称',
                '拟录取专业', '代码', '拟录取专业名称', '拟录取学', '习方式',
                '初试', '总分', '复试', '成绩', '总成', '是否一', '志愿', '备注',
                '报考院系', '名称'}


def get_lines(path):
    doc = pymupdf.open(path)
    out = []
    for page in doc:
        for ln in page.get_text().splitlines():
            ln = ln.strip()
            if ln:
                out.append(ln)
    return out


def parse_fushi(path):
    """考生编号 姓名 报考院系名称 报考专业代码 报考专业 报考学习方式 成绩x5"""
    lines = get_lines(path)
    rows = []
    i = 0
    while i < len(lines):
        if not CAND_RE.match(lines[i]):
            i += 1
            continue
        cand = lines[i]
        name = lines[i + 1] if i + 1 < len(lines) else ''
        college = lines[i + 2] if i + 2 < len(lines) else ''
        code = lines[i + 3] if i + 3 < len(lines) and CODE_RE.match(lines[i + 3]) else ''
        major = lines[i + 4] if i + 4 < len(lines) else ''
        mode = lines[i + 5] if i + 5 < len(lines) and lines[i + 5] in MODES else ''
        if college in HEADER_WORDS or not code:
            i += 1
            continue
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': mode, 'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
        i += 6
    return rows


def parse_luqu(path):
    """姓名 考生编号 学院 代码 名称 学习方式 初试 复试 总成绩 是否一志愿 [备注]"""
    lines = get_lines(path)
    rows = []
    for i, ln in enumerate(lines):
        if not CAND_RE.match(ln):
            continue
        cand = ln
        name = lines[i - 1] if i >= 1 else ''
        college = lines[i + 1] if i + 1 < len(lines) else ''
        code = lines[i + 2] if i + 2 < len(lines) and CODE_RE.match(lines[i + 2]) else ''
        major = lines[i + 3] if i + 3 < len(lines) else ''
        mode = lines[i + 4] if i + 4 < len(lines) and lines[i + 4] in MODES else ''
        yzy = ''
        for j in range(i + 4, min(i + 10, len(lines))):
            if lines[j] in ('是', '否'):
                yzy = lines[j]
                break
            if CAND_RE.match(lines[j]):
                break
        if not code or college in HEADER_WORDS:
            continue
        note = '调剂' if yzy == '否' else ''
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': mode, 'cand': cand, 'name': name,
                     'kind': '拟录取', 'note': note})
    return rows


def main():
    all_rows, stats, problems = [], {}, []
    fushi = parse_fushi(os.path.join(RAW, '复试名单_普通计划.pdf'))
    fushi_sb = parse_fushi(os.path.join(RAW, '复试名单_士兵计划.pdf'))
    luqu = parse_luqu(os.path.join(RAW, '拟录取名单_全校.pdf'))
    stats = {'复试_普通': len(fushi), '复试_士兵': len(fushi_sb), '拟录取': len(luqu)}
    print(stats)
    # 完整性抽查
    bad = [r for r in fushi + fushi_sb + luqu if not r['college'] or not r['code']]
    if bad:
        problems.append(f'缺学院/代码行 {len(bad)}')
    n_yzy_no = sum(1 for r in luqu if r['note'] == '调剂')
    n_foreign = sum(1 for r in luqu if not r['cand'].startswith(CODE))
    print(f'拟录取: 是否一志愿=否 {n_yzy_no} 人; 编号前缀非11078 {n_foreign} 人')
    all_rows = fushi + fushi_sb + luqu
    agg = aggregate(all_rows, CODE)
    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    for ln in report:
        print(ln)
    scope_extra = ('复试端=校研招网2026复试分数线通知附件一复试名单(普通计划)+附件二士兵计划复试名单;'
                   '录取端=2026拟录取名单公示(全校),含是否一志愿列,否=调剂直接识别,'
                   '并以考生编号前5位!=11078交叉;名单按(学院,专业代码,专业名称,学习方式)聚合')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjsy.gzhu.edu.cn',
        'label': '广州大学2026年硕士研究生复试名单(附件一/二)+拟录取名单公示',
        'article_url': 'https://yjsy.gzhu.edu.cn/info/1006/114141.htm',
        'title': '广州大学2026年硕士研究生招生复试名单及拟录取名单公示',
        'file': '复录比管线/原始件/广州大学/',
    }, MIG_NO, scope_extra=scope_extra)
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG_NO, 'rows': n,
                      'yizhiyuan_no': n_yzy_no, 'foreign_id': n_foreign})
    log_source(SCHOOL, [
        'https://yjsy.gzhu.edu.cn/info/1006/113911.htm | 复试分数线通知(附件一普通计划/附件二士兵计划复试名单) | 2026-03-15',
        'https://yjsy.gzhu.edu.cn/info/1006/114141.htm | 拟录取名单公示(全校PDF) | 2026-05-10',
        f'复试{len(fushi)}+士兵{len(fushi_sb)}/拟录取{len(luqu)}; mig {MIG_NO:04d} -> {n} rows'])
    print('migration:', path, 'rows:', n)
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
