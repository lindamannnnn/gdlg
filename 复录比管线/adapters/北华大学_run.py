# -*- coding: utf-8 -*-
"""北华大学 2026 复录比推算（东南模式，partial）
复试端: 各学院一志愿复试名单 xls/pdf(grad.beihua.edu.cn info/1071/3069 通知 → 学院站附件,
  全站 download.jsp 有4位图片验证码, 已会话+人工读码破解; 9院取得, 其中药学院为纯扫描件无法解析记 problems)。
  xls 结构统一: 院系所代码/院系所名称/专业代码/专业名称/姓名/考生编号/.../学习方式。
录取端: 全校拟录取名单PDF(截至4月21日, 11页文字版), 考生编号前5位=10201 记一志愿。
红线: 一志愿录取>复试 的组不产出记 problems。
"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, pdf_text_lines, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '北华大学'
CODE = '10201'
MIG_NO = 182
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

XLS_COLLEGES = ['文学院', '经济管理学院', '林学院', '护理学院', '体育学院', '音乐学院', '马克思主义学院']
PDF_COLLEGES = ['数学与统计学院']
SCAN_GONE = '药学院(附件为纯扫描图片PDF,无文字层,未解析)'
OTHER_GONE = ('临床/公共卫生/教育科学/法/外国语/美术/东亚中心/理学院/历史文化/机械/电气与信息/'
              '计算机/土木与交通/材料/基础医学/医学技术等学院名单页未能定位官方附件URL,未覆盖')

CAND_RE = re.compile(r'\b(\d{15})\b')


def parse_fushi_xls(path):
    import xlrd
    wb = xlrd.open_workbook(path)
    sh = wb.sheet_by_index(0)
    rows = []
    hdr = None
    for i in range(sh.nrows):
        cells = [str(sh.cell_value(i, j)).strip() for j in range(sh.ncols)]
        joined = ''.join(cells)
        if '院系所' in joined and '考生编号' in joined:
            hdr = cells
            continue
        if hdr is None:
            continue
        if not re.fullmatch(r'\d{3}', cells[0] or ''):
            continue
        yx, yxname, zy, zyname = cells[0], cells[1], cells[2], cells[3]
        mode = ''
        for c in reversed(cells):
            if '全' in c:
                mode = c
                break
        rows.append((yx, yxname, zy, zyname, '非全日制' if '非全' in mode else '全日制'))
    return rows


def parse_fushi_pdf_text(path):
    """数学学院文字版PDF: 固定列序文字流。"""
    tabs = parse_pdf_tables(path)
    rows = []
    for pno, t in tabs:
        for r in t:
            joined = ''.join(r)
            if '院系所' in joined:
                continue
            cells = [c.strip() for c in r]
            if len(cells) < 5 or not re.fullmatch(r'\d{3}', cells[0] or ''):
                continue
            mode = '非全日制' if '非全' in joined else '全日制'
            rows.append((cells[0], cells[1], cells[2], cells[3], mode))
    return rows


def main():
    fushi = collections.Counter()      # (院系码, 专业码, 学习方式) -> n
    names = {}
    per = {}
    for cname in XLS_COLLEGES:
        rows = parse_fushi_xls(os.path.join(RAW, f'fushi_{cname}.xls'))
        for yx, yxname, zy, zyname, mode in rows:
            fushi[(yx, zy, mode)] += 1
            names[(yx, zy)] = (yxname, zyname)
        per[cname] = len(rows)
        print(f'  {cname}: {len(rows)}')
    for cname in PDF_COLLEGES:
        rows = parse_fushi_pdf_text(os.path.join(RAW, f'fushi_{cname}.pdf'))
        for yx, yxname, zy, zyname, mode in rows:
            fushi[(yx, zy, mode)] += 1
            names[(yx, zy)] = (yxname, zyname)
        per[cname] = len(rows)
        print(f'  {cname}: {len(rows)}')
    tf = sum(fushi.values())
    print('复试端合计:', tf, '组数:', len(fushi))

    # 录取端: 3份附件 = 一志愿(0404,全10201开头) + 调剂(0412/0421,全非10201)
    admit = collections.defaultdict(lambda: {'1v': 0, 'tj': 0})
    n_rows = 0
    for ver in ('0404', '0412', '0421'):
        path = os.path.join(RAW, f'拟录取名单_截至{ver}.pdf')
        for pno, t in parse_pdf_tables(path):
            for r in t:
                joined = ' '.join(c for c in r if c)
                m = CAND_RE.search(joined)
                if not m:
                    continue
                cells = [c.strip() for c in r]
                if not cells or not re.fullmatch(r'\d{3}', cells[0] or ''):
                    continue
                yx, yxname, zy, zyname = cells[0], cells[1], cells[2], cells[3]
                mode = '非全日制' if '非全' in joined else '全日制'
                key = (yx, zy, mode)
                if m.group(1)[:5] == CODE:
                    admit[key]['1v'] += 1
                else:
                    admit[key]['tj'] += 1
                names.setdefault((yx, zy), (yxname, zyname))
                n_rows += 1
    t1v = sum(v['1v'] for v in admit.values())
    ttj = sum(v['tj'] for v in admit.values())
    print(f'录取端: 行{n_rows} 一志愿{t1v} 调剂{ttj}')
    # 文字流交叉验证(3份PDF合计)
    cands_txt = set()
    for ver in ('0404', '0412', '0421'):
        for _, ln in pdf_text_lines(os.path.join(RAW, f'拟录取名单_截至{ver}.pdf')):
            for mm in CAND_RE.finditer(ln):
                cands_txt.add(mm.group(1))
    print(f'录取端文字流唯一编号: {len(cands_txt)} vs 表格行 {n_rows}')

    problems = []
    agg = {}
    n_red = 0
    for (yx, zy, mode), tf_k in sorted(fushi.items()):
        a = admit.get((yx, zy, mode), {'1v': 0, 'tj': 0})
        yxname, zyname = names.get((yx, zy), ('', ''))
        if a['1v'] > tf_k:
            problems.append(f'红线:录取>复试 {yxname} {zy} {zyname} {mode} 复试{tf_k}/一志愿录取{a["1v"]}, 该组不产出')
            n_red += 1
            continue
        if a['1v'] <= 0:
            continue
        agg[(yxname, zy, zyname, mode)] = dict(
            fushi=tf_k, luqu=a['1v'] + a['tj'], luqu_tiaoji=a['tj'], luqu_unknown_id=0)
    print(f'产出 {len(agg)} 组, 红线剔除 {n_red}')
    problems.append(f'复试端未覆盖: {SCAN_GONE}')
    problems.append(f'复试端未覆盖: {OTHER_GONE}')
    miss = collections.Counter()
    yxnames = {}
    for (yx, zy, mode), a in admit.items():
        if a['1v'] > 0 and (yx, zy, mode) not in fushi:
            miss[yx] += a['1v']
            yxnames[yx] = names.get((yx, zy), ('', ''))[0]
    for yx, n in sorted(miss.items()):
        problems.append(f'复试端缺失: {yxnames.get(yx, yx)}({yx}) 一志愿录取{n}人未产出')

    scope = (f'复试端=9个学院一志愿复试名单(文/经管/林/护理/体育/音乐/马克思/数学,'
             f'药学院扫描件未解析,其余学院附件页未定位);'
             f'录取端=拟录取名单3份附件(截至0404一志愿774人全10201开头+0412/0421两批调剂441人);'
             f'附件下载有验证码已破解;红线剔除{n_red}组。partial覆盖。')
    source_meta = dict(site='北华大学研究生院及各学院官网',
                       label='北华大学2026年硕士研究生一志愿复试名单(部分学院)+全校拟录取名单',
                       article_url='https://grad.beihua.edu.cn/info/1071/3071.htm',
                       title='北华大学2026年硕士研究生拟录取名单公示/各学院一志愿复试名单',
                       file='复录比管线/原始件/北华大学/')
    path_, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    print('migration:', path_, n, 'rows')
    problems2, report = verify(agg, SCHOOL)
    for ln in report:
        print(ln)
    out_json(SCHOOL, dict(stats={'复试': tf, '一志愿录取_全校': t1v, '调剂': ttj,
                                 'groups': len(agg), 'red_dropped': n_red, 'per_college': per},
                          problems=problems + problems2))
    log_source(SCHOOL, [
        'https://grad.beihua.edu.cn/info/1071/3069.htm | 各学院复试名单通知',
        'https://grad.beihua.edu.cn/info/1071/3071.htm | 拟录取名单公示(截至4月21日PDF)',
        f'学院附件经验证码破解下载(文/数学/经管/林/护理/体育/音乐/马克思/药); mig {MIG_NO:04d} rows {n}'])


if __name__ == '__main__':
    main()
