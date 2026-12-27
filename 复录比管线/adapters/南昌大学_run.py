# -*- coding: utf-8 -*-
"""南昌大学 2026 复录比推算（定制适配器）
双端均为学校研究生院中央公示 PDF:
  - 复试端: 2026年硕士研究生一志愿考生复试名单(普通计划) fushi_att1.pdf
    来源页 https://yjsy.ncu.edu.cn/info/1012/47216.htm (附件1)
  - 录取端: 2026年统招硕士研究生拟录取名单 luqu_all.pdf
    来源页 https://yjsy.ncu.edu.cn/info/1014/47326.htm
口径: 复录比=一志愿复试人数(普通计划)÷统考一志愿录取(拟录取中考生编号前5位=10403,
      剔除备注含少干/士兵/退役/立功等专项计划行,与复试端普通计划口径对齐)。
"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, pdf_text_lines,
                      log_source, emit_migration, out_json, CAND_RE2)

SCHOOL = '南昌大学'
CODE = '10403'
MIG_NO = 123  # B组号段 0120-0129
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
PAGE_FS = 'https://yjsy.ncu.edu.cn/info/1012/47216.htm'
PAGE_LQ = 'https://yjsy.ncu.edu.cn/info/1014/47326.htm'
SPEC_RE = re.compile(r'(少干|少数民族骨干|士兵|退役|立功|单独考试|单考)')

FUSHI_PDF = os.path.join(RAW, 'fushi_att1.pdf')
LUQU_PDF = os.path.join(RAW, 'luqu_all.pdf')


def ensure_files():
    os.makedirs(RAW, exist_ok=True)
    if not os.path.exists(FUSHI_PDF):
        u = ('https://yjsy.ncu.edu.cn/system/_content/download.jsp?urltype=news.DownloadAttachUrl'
             '&owner=2125996941&wbfileid=8688BF31DD84AFFD0BD39BBA6688F218')
        save_raw(SCHOOL, 'fushi_att1.pdf', fetch(u, referer=PAGE_FS))
    if not os.path.exists(LUQU_PDF):
        save_raw(SCHOOL, 'luqu_all.pdf', fetch(
            'https://yjsy.ncu.edu.cn/__local/1/40/DD/D4363BDFFF0E263221936E949A8_19E1FF08_ECD9D.pdf',
            referer=PAGE_LQ))


def page_cand_coverage(path):
    """跨页续页检查: 每页文字流中的15位编号数 vs find_tables 捕获行数"""
    import pymupdf
    doc = pymupdf.open(path)
    text_cnt = {}
    for pno, page in enumerate(doc):
        n = len(set(CAND_RE2.findall(page.get_text())))
        if n:
            text_cnt[pno] = n
    tab_cnt = collections.Counter()
    for pno, t in parse_pdf_tables(path):
        for row in t:
            if CAND_RE2.search(' '.join(c or '' for c in row)):
                tab_cnt[pno] += 1
    bad = []
    for pno, n in text_cnt.items():
        got = tab_cnt.get(pno, 0)
        if got < n:
            bad.append((pno, n, got))
    return text_cnt, tab_cnt, bad


def parse_fushi(path):
    """复试名单: (院系,专业代码,专业,学习形式,cand)"""
    out = []
    for pno, t in parse_pdf_tables(path):
        for row in t:
            cells = [(c or '').replace('\n', '').strip() for c in row]
            joined = ' '.join(cells)
            m = CAND_RE2.search(joined)
            if not m:
                continue
            cand = m.group(1)
            # 固定列序: 院系代码/院系/专业代码/专业/方向代码/方向/姓名/编号/学习形式
            if len(cells) < 9 or not re.fullmatch(r'\d{3}', cells[0] or ''):
                continue
            college, code, major, mode = cells[1], cells[2], cells[3], cells[8]
            if cand[:5] != CODE:
                continue  # 普通计划一志愿名单理论上全为10403
            out.append((college, code, major, mode, cand))
    return out


def parse_luqu(path):
    """拟录取: (学院,专业代码,专业,学习方式,cand,note)"""
    out = []
    for pno, t in parse_pdf_tables(path):
        for row in t:
            cells = [(c or '').replace('\n', '').strip() for c in row]
            joined = ' '.join(cells)
            m = CAND_RE2.search(joined)
            if not m:
                continue
            cand = m.group(1)
            if len(cells) < 7 or not re.fullmatch(r'\d{3}', cells[2] or ''):
                continue
            college, code, major, mode = cells[3], cells[4], cells[5], cells[6]
            note = cells[10] if len(cells) > 10 else ''
            out.append((college, code, major, mode, cand, note))
    return out


def main():
    ensure_files()
    # 跨页续页检查
    for name, path in (('复试名单', FUSHI_PDF), ('拟录取', LUQU_PDF)):
        tc, gc, bad = page_cand_coverage(path)
        print(f'{name}: 文字流编号总数 {sum(tc.values())} / 表格捕获 {sum(gc.values())} / 页数 {len(tc)}')
        if bad:
            print('  !! 丢行页:', bad[:10])

    fs = parse_fushi(FUSHI_PDF)
    lq = parse_luqu(LUQU_PDF)
    print('复试行:', len(fs), ' 拟录取行:', len(lq))

    f_cnt = collections.Counter()
    seen = set()
    for college, code, major, mode, cand in fs:
        k = (college, code, major, mode)
        if (k, cand) in seen:
            continue
        seen.add((k, cand))
        f_cnt[k] += 1

    a_cnt, tj_cnt, spec_cnt = collections.Counter(), collections.Counter(), collections.Counter()
    seen = set()
    for college, code, major, mode, cand, note in lq:
        k = (college, code, major, mode)
        if (k, cand) in seen:
            continue
        seen.add((k, cand))
        if cand[:5] != CODE:
            tj_cnt[k] += 1
        elif SPEC_RE.search(note or ''):
            spec_cnt[k] += 1
        else:
            a_cnt[k] += 1

    # ---- 键归一化: 同学院/专业在双端名单中的命名变体(截断/简称)合并 ----
    def canon(counters):
        groups = collections.defaultdict(set)
        for c in counters:
            for (college, code, major, mode) in c:
                groups[(code, mode)].add((college, major))
        keymap = {}
        for (code, mode), cm in groups.items():
            colleges = sorted({x[0] for x in cm})
            majors = sorted({x[1] for x in cm}, key=len)
            ok_c = all(a in b or b in a for i, a in enumerate(colleges) for b in colleges[i + 1:])
            ok_m = all(majors[i] in majors[i + 1] for i in range(len(majors) - 1))
            nc = max(colleges, key=len) if ok_c else None
            nm = majors[-1] if ok_m else None
            for college, major in cm:
                keymap[(college, code, major, mode)] = (
                    nc or college, code, nm or major, mode)
        out = []
        for c in counters:
            nc_ = collections.Counter()
            for k, v in c.items():
                nc_[keymap.get(k, k)] += v
            out.append(nc_)
        return out

    f_cnt, a_cnt, tj_cnt, spec_cnt = canon([f_cnt, a_cnt, tj_cnt, spec_cnt])

    problems = []
    agg = {}
    keys = set(f_cnt) | set(a_cnt) | set(tj_cnt) | set(spec_cnt)
    for k in sorted(keys):
        tf = f_cnt.get(k, 0)
        al = a_cnt.get(k, 0)          # 一志愿普通计划录取
        tj = tj_cnt.get(k, 0)
        sp = spec_cnt.get(k, 0)
        if tf == 0:
            if al or tj:
                problems.append(f'无复试端 {k} 一志愿录取{al} 调剂{tj}')
            continue
        if al == 0:
            problems.append(f'录取=0 {k} 复试{tf} 调剂{tj} 专项{sp}')
            continue
        if al > tf:
            problems.append(f'录取>复试 {k} 复试{tf}/录取{al} (该组不产出)')
            continue
        agg[k] = dict(fushi=tf, luqu=al + tj + sp, luqu_tiaoji=tj + sp,
                      luqu_unknown_id=0)

    tf_all = sum(a['fushi'] for a in agg.values())
    tl_all = sum(a['luqu'] for a in agg.values())
    ttj = sum(a['luqu_tiaoji'] for a in agg.values())
    print(f'产出组数 {len(agg)}; 复试合计 {tf_all} / 拟录取合计 {tl_all} (其中剔除调剂+专项 {ttj})')

    scope = ('复录比=一志愿复试人数(普通计划)÷统考一志愿录取。'
             '复试端=学校公示《2026年一志愿考生复试名单(普通计划)》(研究生院47216号页附件1);'
             '录取端=《2026年统招硕士研究生拟录取名单》(47326号页),考生编号前5位=10403记一志愿、'
             '其余记调剂剔除,备注含少干/士兵/退役/立功/单考等专项计划行亦剔除(专项复试名单在附件2-4,未计入复试端);'
             '推免名单不在本次公示内。')
    source_meta = dict(site='yjsy.ncu.edu.cn',
                       label='南昌大学2026年一志愿复试名单+统招拟录取名单(研究生院中央公示)',
                       article_url=PAGE_LQ,
                       title='南昌大学2026年统招硕士研究生拟录取名单公示/硕士研究生招生复试工作通知',
                       file='fushi_att1.pdf+luqu_all.pdf')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    print('migration:', path, n, 'rows')
    log_source(SCHOOL, [
        f'{PAGE_FS} | 复试工作通知 | 附件1=一志愿复试名单(普通计划){sum(f_cnt.values())}人',
        f'{PAGE_LQ} | 拟录取名单公示 | {len(lq)}行(一志愿{sum(a_cnt.values())}/调剂{sum(tj_cnt.values())}/专项{sum(spec_cnt.values())})'])
    out_json(SCHOOL, dict(rows_produced=n, fushi=tf_all, luqu=tl_all, tiaoji_spec=ttj,
                          problems=problems))
    print('PROBLEMS:', len(problems))
    for p in problems[:15]:
        print('  !', p)


if __name__ == '__main__':
    main()
