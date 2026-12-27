#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""海南大学 2026 复录比推算（迁移号 0171）。
复试端: 25 个学院《复试考生名单》附件（att_manifest.json，单端名单）。
录取端: 全校拟录取名单PDF（含学院代码/专业代码，表格每页有表头）。
配对: 复试考生编号 ∩ 拟录取编号 = 统考录取（一志愿复试名单天然不含调剂）。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_xlsx_rows, parse_pdf_tables, aggregate, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '海南大学'
CODE = '10589'
MIG_NO = 171
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

CAND_RE = re.compile(r'(1\d{14})')
CODE6 = re.compile(r'^\d{6}$')

def rows_from_cells(table_rows, college):
    """从二维表行里按内容提取：cand、6位代码、代码后首个文本=专业、含'全'的单元格=学习方式。"""
    out, skipped = [], 0
    for r in table_rows:
        line = ' '.join(c for c in r if c)
        m = CAND_RE.search(line)
        if not m:
            continue
        cand = m.group(1)
        if any(k in line for k in ('缺考', '放弃', '未参加')):
            skipped += 1
            continue
        code, code_j = '', None
        for j, c in enumerate(r):
            c2 = (c or '').strip().replace('\n', '')
            if CODE6.match(c2):
                code, code_j = c2, j
                break
        major = ''
        if code_j is not None:
            for c in r[code_j + 1:]:
                c2 = (c or '').strip().replace('\n', '')
                if c2 and not re.fullmatch(r'[\d.]+', c2):
                    major = c2
                    break
        mode = ''
        for c in r:
            c2 = (c or '').replace('\n', '')
            if '非全' in c2:
                mode = '非全日制'
                break
            if '全日制' in c2:
                mode = '全日制'
        major = re.sub(r'\s+', '', major)
        out.append({'college': college, 'code': code, 'major': major,
                    'direction': mode or '全日制', 'cand': cand,
                    'kind': '复试', 'note': ''})
    return out, skipped

def parse_att(path, college):
    if path.lower().endswith('.xlsx'):
        return rows_from_cells(parse_xlsx_rows(path), college)
    if path.lower().endswith('.pdf'):
        out, sk = [], 0
        for pno, t in parse_pdf_tables(path):
            o, s = rows_from_cells(t, college)
            out += o
            sk += s
        return out, sk
    return [], 0

def luqu_set():
    s = set()
    n = 0
    for pno, t in parse_pdf_tables(os.path.join(RAW, '全校拟录取名单.pdf')):
        for r in t:
            line = ' '.join(c for c in r if c)
            m = CAND_RE.search(line)
            if m:
                s.add(m.group(1))
                n += 1
    return s, n

def main():
    man = json.load(open(os.path.join(RAW, 'att_manifest.json'), encoding='utf-8'))
    all_rows, stats, problems = [], {}, []
    for k, v in sorted(man.items()):
        if 'file' not in v:
            if 'error' in v:
                problems.append(f"附件下载失败 {v.get('label','')}: {v['error']}")
            continue
        f = v['file']
        college = v.get('college', '')
        p = os.path.join(RAW, f)
        if f.lower().endswith('.xls'):
            problems.append(f'老格式xls无法解析(openpyxl不支持): {f}')
            stats[f] = {'skip': 'xls'}
            continue
        rows, sk = parse_att(p, college)
        stats[f] = {'rows': len(rows), 'absent_skip': sk, 'college': college}
        all_rows.extend(rows)
        print(f, college, 'rows', len(rows), flush=True)
    lq, n_lq = luqu_set()
    print('拟录取编号行', n_lq, '去重', len(lq), flush=True)
    n_match = 0
    for r in list(all_rows):
        if r['cand'] in lq:
            all_rows.append(dict(r, kind='拟录取'))
            n_match += 1
    print('配对录取', n_match, flush=True)
    agg = aggregate(all_rows, CODE)
    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '海南大学研究生院',
        'label': '海南大学2026年硕士研究生拟录取名单+各学院复试考生名单',
        'article_url': 'https://gs.hainanu.edu.cn/',
        'title': '海南大学2026年硕士研究生拟录取名单公示',
        'file': f'复录比管线/原始件/{SCHOOL}/',
    }, MIG_NO, scope_extra=('复试端=各学院复试考生名单附件(一志愿)；录取端=全校拟录取名单PDF；'
                            '配对法:复试考生编号∩拟录取编号=统考录取,一志愿复试名单不含调剂生'))
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'luqu_rows': n_lq, 'matched': n_match, 'mig': MIG_NO, 'rows': n})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[run] mig {MIG_NO:04d} rows {n} matched {n_match}'])

if __name__ == '__main__':
    main()
