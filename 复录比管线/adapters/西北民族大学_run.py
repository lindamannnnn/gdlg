# -*- coding: utf-8 -*-
"""西北民族大学 2026 复录比推算（路线 c：校级复试名单 + 校级拟录取名单配对）

来源（均官网 VSB download.jsp 附件，验证码已人工过）：
  复试端: yz/info/1351/3741.htm 一志愿复试考生名单公示 3 个 PDF
          普通计划 446 + 骨干 55 + 士兵 12 = 513（考生编号第6位=6, 2026届）
  录取端: yz/info/1351/3771.htm 一志愿拟录取考生名单公示 3 个 PDF
          普通 433 + 骨干 47 + 士兵 10 = 490；另有 3811.htm 取消 1 人(107426123450812)
口径：均为一志愿（含专项计划），考生编号前5位=10742，基本无调剂；
      复试名单即进入复试人数（名单不含缺考标注）；
      统考录取=拟录取-取消1人；未剔除推免（推免单独公示不在名单内）。
跨页续页：逐页 find_tables，首页表头确定列映射后，后续页若无表头按列数继承。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, is_tiaoji, verify, emit_migration,
                      out_json, log_source)

SCHOOL = '西北民族大学'
CODE = '10742'
MIG_NO = 332
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
CAND_RE = re.compile(r'\b(\d{15})\b')
CANCEL = {'107426123450812'}  # 3811.htm 取消一志愿拟录取资格 1 人


def parse_list_pdf(path, mode):
    """mode='fushi'|'luqu' → list of (college, code, major, cand)"""
    out = []
    colmap = None  # (ci_college, ci_code, ci_major, ci_cand)
    for pno, tab in parse_pdf_tables(path):
        if not tab:
            continue
        hdr_i = None
        for i, row in enumerate(tab[:3]):
            j = ' '.join(row)
            if '考生编号' in j and ('院系' in j or '专业' in j):
                hdr_i = i
                break
        if hdr_i is not None:
            hdr = [re.sub(r'\s+', '', c or '') for c in tab[hdr_i]]
            def find(*kws, excl=()):
                for j, h in enumerate(hdr):
                    if any(k in h for k in kws) and not any(x in h for x in excl):
                        return j
                return None
            ci_cand = find('考生编号')
            ci_college = find('院系所名称')
            ci_code = find('专业代码')
            ci_major = find('专业名称')
            if ci_cand is None:
                continue
            colmap = (ci_college, ci_code, ci_major, ci_cand)
            data = tab[hdr_i + 1:]
        else:
            # 跨页续页：无表头，继承上一页列映射
            if colmap is None:
                continue
            data = tab
        ci_college, ci_code, ci_major, ci_cand = colmap
        for row in data:
            row = row + [''] * 12
            cell = row[ci_cand] if ci_cand < len(row) else ''
            m = CAND_RE.search(cell or '') or CAND_RE.search(' '.join(row))
            if not m:
                continue
            cand = m.group(1)
            college = re.sub(r'\s+', '', row[ci_college] or '') if ci_college is not None else ''
            code = (row[ci_code] or '').strip() if ci_code is not None else ''
            major = re.sub(r'\s+', '', row[ci_major] or '') if ci_major is not None else ''
            out.append((college, code, major, cand))
    return out


def main():
    problems = []
    fushi, luqu = [], []
    for f in ['一志愿复试名单_1.pdf', '一志愿复试名单_2.pdf', '一志愿复试名单_3.pdf']:
        rs = parse_list_pdf(os.path.join(RAW, f), 'fushi')
        # 届次检查
        bad = [c for _, _, _, c in rs if c[5] != '6']
        if bad:
            problems.append(f'{f} 含非2026届编号 {len(bad)} 个，已剔除')
        rs = [r for r in rs if r[3][5] == '6']
        print(f, '复试行', len(rs))
        fushi += rs
    for f in ['一志愿拟录取_普通计划.pdf', '一志愿拟录取_骨干计划.pdf', '一志愿拟录取_士兵计划.pdf']:
        rs = parse_list_pdf(os.path.join(RAW, f), 'luqu')
        rs = [r for r in rs if r[3][5] == '6' and r[3] not in CANCEL]
        print(f, '拟录取行', len(rs))
        luqu += rs

    # 聚合：(college, code) 双键
    groups = {}
    def gkey(college, code, major):
        return (college, code, major)
    for college, code, major, cand in fushi:
        k = gkey(college, code, major)
        g = groups.setdefault(k, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0,
                                  'luqu_unknown_id': 0, '_fset': set(), '_lset': set()})
        if cand not in g['_fset']:
            g['_fset'].add(cand)
            g['fushi'] += 1
    for college, code, major, cand in luqu:
        k = gkey(college, code, major)
        g = groups.setdefault(k, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0,
                                  'luqu_unknown_id': 0, '_fset': set(), '_lset': set()})
        if cand not in g['_lset']:
            g['_lset'].add(cand)
            g['luqu'] += 1
            tj = is_tiaoji(cand, CODE)
            if tj is True:
                g['luqu_tiaoji'] += 1
            elif tj is None:
                g['luqu_unknown_id'] += 1

    # 录取>复试 的专业（复试名单撤人不全或转专业录取）→ 不产出，记 problems
    agg = {}
    for k, g in groups.items():
        tongkao = g['luqu'] - g['luqu_tiaoji']
        if g['fushi'] == 0:
            problems.append(f'无复试端(仅录取) {k} 录取{g["luqu"]}')
            continue
        if tongkao > g['fushi']:
            problems.append(f'录取>复试 {k} 复试{g["fushi"]}/录取{tongkao}，该组不产出')
            continue
        if tongkao <= 0:
            problems.append(f'录取为0 {k} 复试{g["fushi"]}')
            continue
        agg[(k[0], k[1], k[2], '')] = {kk: g[kk] for kk in ('fushi', 'luqu', 'luqu_tiaoji', 'luqu_unknown_id')}

    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    scope = ('一志愿复试名单(普通446+骨干55+士兵12=513) vs 一志愿拟录取名单(普通433+骨干47+士兵10=490,'
             '再减去取消资格1人=489)，按(学院,专业代码,专业名称)配对；均为一志愿考生(编号前5位=10742)，'
             '调剂未进入本口径；推免单独公示不含在内。')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'www.xbmu.edu.cn',
        'label': '西北民族大学2026年一志愿复试考生名单+一志愿拟录取考生名单公示',
        'article_url': 'https://www.xbmu.edu.cn/yz/info/1351/3771.htm',
        'title': '西北民族大学2026年全国硕士研究生招生一志愿复试/拟录取考生名单公示',
        'file': '复录比管线/原始件/西北民族大学/',
    }, MIG_NO, scope_extra=scope)
    print(report)
    print('migration:', path, n, 'rows')
    for p in problems:
        print('PROBLEM:', p)
    out_json(SCHOOL, {'problems': problems, 'report': report, 'mig': MIG_NO, 'rows': n,
                      'groups': {str(k): {kk: v for kk, v in g.items() if not kk.startswith('_')}
                                 for k, g in groups.items()}})
    log_source(SCHOOL, [
        'https://www.xbmu.edu.cn/yz/info/1351/3741.htm | 一志愿复试考生名单公示 | 3 PDF(普通446/骨干55/士兵12)',
        'https://www.xbmu.edu.cn/yz/info/1351/3771.htm | 一志愿拟录取考生名单公示 | 3 PDF(普通433/骨干47/士兵10)',
        'https://www.xbmu.edu.cn/yz/info/1351/3811.htm | 取消一志愿拟录取资格1人(107426123450812)已剔除',
        'VSB download.jsp 验证码人工过; 考生编号第6位=6 核验为2026届',
        f'mig {MIG_NO:04d} rows {n}'])


if __name__ == '__main__':
    main()
