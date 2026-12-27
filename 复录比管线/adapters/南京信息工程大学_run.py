# -*- coding: utf-8 -*-
"""南京信息工程大学 2026 复录比推算（迁移 0221）。
来源: 校级一志愿复试名单公示(2026-03-20, yzb 2968) + 一志愿拟录取名单公示(2026-04-02, yzb 2975/xxgk镜像)
口径: 复试人数=一志愿复试名单人数; 统考录取=一志愿拟录取(考生编号前5位10300,调剂自动剔除);
      调剂批/递补批(2026-05-06公示页内容已撤)未计入, 见 ratio_scope。
解析: pdf 文本流, 以15位考生编号为锚点, 组合字段 考试方式_专项_院系_专业_研究方向[_学习形式]。
跨页: 逐页验证两份PDF每页均带表头, 文本流解析天然免疫续页问题。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (pdf_text_lines, aggregate, verify, emit_migration,
                      out_json, log_source)

SCHOOL, CODE, MIG = '南京信息工程大学', '10300', 221
BASE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                    '原始件', SCHOOL)
URL_FS = 'https://yzb.nuist.edu.cn/info/1006/2968.htm'
URL_LQ = 'https://xxgk.nuist.edu.cn/2026/0527/c2594a298338/pagem.htm'

CAND = re.compile(r'^1\d{14}$')
COMBINED = re.compile(r'^\d+_\d+_\d{3}\S+_\S+')
CODEX = re.compile(r'^(\d{6}|\d{4}J\d|\d{4}Z\d{1,2}|\d{5}Z\d)')

def split_combined(s):
    """'21_0_001大气科学学院_070601气象学_不区分研究方向[1]' -> (college, code, major)
    位置优先: parts[2]=院系(3位数字开头), parts[3]=专业代码+名称; 失败则扫描。"""
    parts = s.split('_')
    college, code, major = '', '', ''
    if len(parts) >= 4 and re.match(r'^\d{3}\D', parts[2]) and CODEX.match(parts[3]):
        college = re.sub(r'^\d{3}', '', parts[2])
        cm = CODEX.match(parts[3])
        code = cm.group(1)
        major = parts[3][len(code):]
        return college, code, major
    for p in parts:
        m = re.match(r'^(\d{3})(\D.*)$', p)
        if m and not college:
            college = m.group(2)
            continue
        cm = CODEX.match(p)
        if cm and not code:
            code = cm.group(1)
            major = p[len(code):]
    return college, code, major

def parse_records(path, has_mode_col):
    """文本流 → [(cand, college, code, major, direction)]"""
    lines = [ln for _, ln in pdf_text_lines(path)]
    recs = []
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        if CAND.match(ln):
            # 找组合字段（随后 1-8 行内）
            comb, mode, j = '', '', None
            for k in range(i + 1, min(i + 9, len(lines))):
                t = lines[k].strip()
                if not comb and COMBINED.match(t):
                    comb = t
                    continue
                if comb and not mode and t in ('全日制', '非全日制'):
                    mode = t
                    j = k
                    break
                if comb and has_mode_col is False and k > i + 1:
                    # 复试名单: 学习形式并入组合字段末位
                    pass
            if comb:
                direction = ''
                if mode:
                    direction = mode
                else:
                    m2 = re.search(r'([12])$', comb)
                    if m2:
                        direction = '全日制' if m2.group(1) == '1' else '非全日制'
                        comb = comb[:-1]
                college, code, major = split_combined(comb)
                recs.append((ln, college, code, major, direction))
        i += 1
    return recs

def main():
    fs = parse_records(os.path.join(BASE, '一志愿复试名单.pdf'), has_mode_col=False)
    lq = parse_records(os.path.join(BASE, '一志愿拟录取名单.pdf'), has_mode_col=True)
    print('复试名单记录:', len(fs), ' 拟录取记录:', len(lq))
    rows = []
    for cand, college, code, major, direction in fs:
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': direction, 'cand': cand, 'kind': '复试', 'note': ''})
    for cand, college, code, major, direction in lq:
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': direction, 'cand': cand, 'kind': '拟录取', 'note': ''})
    agg = aggregate(rows, CODE)
    problems, report = verify(agg, SCHOOL)
    # 质量红线: 统考录取>复试 的组剔除并记录
    bad = {k: a for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']}
    for k, a in bad.items():
        problems.append(f'{k} 统考录取{a["luqu"] - a["luqu_tiaoji"]}>复试{a["fushi"]}, 复试端不全, 该组剔除')
        del agg[k]
    # 空白组(解析失败的专业字段)记录
    for k in list(agg):
        if not k[1] or not k[2]:
            problems.append(f'字段缺失组 {k}: {agg[k]}')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yzb.nuist.edu.cn',
        'label': '南京信息工程大学2026年硕士研究生复试名单公示(一志愿)+一志愿考生拟录取名单公示',
        'article_url': URL_FS,
        'title': '南京信息工程大学2026年硕士研究生复试名单公示—一志愿 / 一志愿考生拟录取名单公示',
        'file': '复录比管线/原始件/南京信息工程大学/',
    }, MIG, scope_extra='校级一志愿复试名单(2026-03-20公示)与一志愿拟录取名单(2026-04-02公示,含初试/复试/总成绩)按考生编号配对;'
                        '调剂批次拟录取(另文)未计入;一志愿递补拟录取(2026-05-06公示,页面内容已撤)未计入,统考录取人数可能略偏低;'
                        '复试名单含全部进入复试考生(含未录取),拟录取名单仅一志愿录取')
    out_json(SCHOOL, {'fushi_records': len(fs), 'luqu_records': len(lq),
                      'problems': problems, 'report': report, 'mig': MIG,
                      'rows_out': n, 'groups': len(agg)})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)

if __name__ == '__main__':
    main()
