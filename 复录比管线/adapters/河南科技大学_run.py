# -*- coding: utf-8 -*-
"""河南科技大学 2026 复录比推算（东南模式，partial）
复试端: 各学院一志愿复试成绩公示 PDF(中央汇总页 yjsc.haust.edu.cn/info/1031/8132.htm 列 24 院,
  11 院可用, 12 院 404 撤页/内容清空记 problems); 行级 regex 解析(编号+专业代码+学习方式+备注缺考),
  不依赖表头, 免疫跨页续页。只计考生编号前5位=10464 的一志愿考生。
录取端: 全校统考拟录取名单 PDF(99页, yjsc info/1053/8412, __local 直链 PDF), 同样行级解析。
红线: 一志愿录取>复试 的组不产出记 problems。
"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, pdf_text_lines, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '河南科技大学'
CODE = '10464'
MIG_NO = 183
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

COLLEGE_FILES = {
    '002': ('002材料_attach.pdf', '材料科学与工程学院'),
    '004': ('004信息_attach.pdf', '信息工程学院'),
    '008': ('008数学_attach.pdf', '数学与统计学院'),
    '017': ('017农学院_attach.pdf', '农学院'),
    '020': ('020临床_attach.pdf', '临床医学院'),
    '024': ('024土建_attach.pdf', '土木建筑学院'),
    '026': ('026农装_attach.pdf', '农业装备工程学院'),
    '029': ('029商学_attach.pdf', '商学院'),
    '030': ('030基医_attach.pdf', '基础医学与法医学院'),
    '033': ('033护理_attach.pdf', '护理学院'),
}
GONE = ['001机电工程学院(404撤页)', '005土木工程学院(汇总页未列/404)', '007食品与生物工程学院(404)',
        '009物理工程学院(页面内容已清空)', '010人文学院(404)', '011马克思主义学院(404)',
        '012外国语学院(404)', '018动物科技学院(404)', '019园艺与植物保护学院(404)',
        '021艺术与设计学院(404)', '022医学技术与工程学院(404)', '023体育学院(502)',
        '025化学化工学院(404)', '028法学院(404)', '013经济学院(汇总页未列)', '014管理学院(汇总页未列)',
        '016车辆? ', '027软件学院(汇总页未列)', '031莫动理工学院(无链接)', '032?', '034?']

CAND_RE = re.compile(r'\b(\d{15})\b')
CODE6_RE = re.compile(r'\b(\d{6})\b')
SKIP_NOTE = ('缺考', '放弃', '未参加')


def parse_fushi_pdf(path):
    """→ list[(code6, mode, cand, note)] 行级解析, 不依赖表头。"""
    rows = []
    for pno, t in parse_pdf_tables(path):
        for r in t:
            joined = ' '.join(c for c in r if c)
            m = CAND_RE.search(joined)
            if not m:
                continue
            cand = m.group(1)
            code6 = ''
            for c in r:
                cm = CODE6_RE.search(c or '')
                if cm and cm.group(1) != cand[:6]:
                    code6 = cm.group(1)
                    break
            mode = '非全日制' if '非全' in joined else '全日制'
            rows.append((code6, mode, cand, joined))
    return rows


def main():
    # 1) 复试端
    fushi = collections.defaultdict(list)   # (学院码, 专业码, 学习方式) -> [cand]
    fskip = collections.Counter()
    problems = []
    per_college = {}
    # 003车辆与交通工程学院: 附件为扫描件(扫描全能王,无文字层), 已逐页人工读图计数
    # 080204车辆工程(学硕)全日制4人; 085502车辆工程全日制84行-1缺考(梁家豪)=83;
    # 085802动力工程全日制12行-1缺考(熊伊兵)=11
    SCAN_003 = {('080204', '全日制'): 4, ('085502', '全日制'): 83, ('085802', '全日制'): 11}
    for (code6, mode), n in SCAN_003.items():
        fushi[('003', code6, mode)].extend(f'scan_{code6}_{i}' for i in range(n))
    per_college['车辆与交通工程学院'] = dict(rows=100, yizhi=sum(SCAN_003.values()),
                                           absent=2, note='扫描件人工读图计数')
    print(f'  车辆与交通工程学院(扫描件人工计数): {sum(SCAN_003.values())}')
    for ccode, (fn, cname) in COLLEGE_FILES.items():
        path = os.path.join(RAW, fn)
        rows = parse_fushi_pdf(path)
        n_1v = n_tj = n_skip = 0
        for code6, mode, cand, joined in rows:
            if any(k in joined for k in SKIP_NOTE):
                n_skip += 1
                continue
            if cand[:5] != CODE:
                n_tj += 1   # 混入的调剂考生(不计)
                continue
            fushi[(ccode, code6, mode)].append(cand)
            n_1v += 1
        per_college[cname] = dict(rows=len(rows), yizhi=n_1v, tiaoji_mixed=n_tj, absent=n_skip)
        print(f'  {cname}: 行{len(rows)} 一志愿复试{n_1v} 混调剂{n_tj} 缺考剔除{n_skip}')
        if n_tj > n_1v:
            problems.append(f'{cname} 复试表混入大量非本校编号({n_tj}), 疑似调剂表, 已按编号过滤')
    tf = sum(len(v) for v in fushi.values())
    print('复试端一志愿合计:', tf, '组数:', len(fushi))

    # 2) 录取端
    admit = collections.defaultdict(lambda: {'1v': 0, 'tj': 0})
    cnames = {}
    zy_names = {}
    path = os.path.join(RAW, '统考拟录取名单_8412.pdf')
    n_admit_rows = 0
    for pno, t in parse_pdf_tables(path):
        for r in t:
            joined = ' '.join(c for c in r if c)
            m = CAND_RE.search(joined)
            if not m:
                continue
            cand = m.group(1)
            cells = [c.strip() for c in r]
            ccode = cells[0] if cells and re.fullmatch(r'\d{3}', cells[0]) else ''
            cname = cells[1] if len(cells) > 1 else ''
            code6 = cells[2] if len(cells) > 2 and re.fullmatch(r'\d{6}', cells[2]) else ''
            zyname = cells[3] if len(cells) > 3 else ''
            mode = cells[4] if len(cells) > 4 and '全' in cells[4] else ('非全日制' if '非全' in joined else '全日制')
            if not ccode or not code6:
                continue
            n_admit_rows += 1
            key = (ccode, code6, '非全日制' if '非全' in mode else '全日制')
            if cand[:5] == CODE:
                admit[key]['1v'] += 1
            else:
                admit[key]['tj'] += 1
            cnames[ccode] = cname
            zy_names[(ccode, code6)] = zyname
    t1v = sum(v['1v'] for v in admit.values())
    ttj = sum(v['tj'] for v in admit.values())
    print(f'录取端: 行{n_admit_rows} 一志愿{t1v} 调剂{ttj}')

    # 文字流交叉验证(跨页丢页检查)
    cands_txt = set()
    for _, ln in pdf_text_lines(path):
        for mm in CAND_RE.finditer(ln):
            cands_txt.add(mm.group(1))
    print(f'录取端文字流唯一编号: {len(cands_txt)} (表格行 {n_admit_rows})')
    if abs(len(cands_txt) - n_admit_rows) > 5:
        problems.append(f'录取端文字流{len(cands_txt)}与表格{n_admit_rows}不一致, 需人工核查')

    # 3) 配对聚合
    agg = {}
    n_red = 0
    for (ccode, code6, mode), cands in sorted(fushi.items()):
        tf_k = len(set(cands))
        a = admit.get((ccode, code6, mode), {'1v': 0, 'tj': 0})
        cname = cnames.get(ccode, dict((v[1], v[1]) for v in COLLEGE_FILES.values()).get(ccode, ''))
        # 学院名以 COLLEGE_FILES 为准
        cname = dict((k, v[1]) for k, v in COLLEGE_FILES.items()).get(ccode, cname)
        zyname = zy_names.get((ccode, code6), '')
        if a['1v'] > tf_k:
            problems.append(f'红线:录取>复试 {cname} {code6} {zyname} {mode} 复试{tf_k}/一志愿录取{a["1v"]}, 该组不产出')
            n_red += 1
            continue
        if a['1v'] <= 0:
            continue
        agg[(cname, code6, zyname, mode)] = dict(
            fushi=tf_k, luqu=a['1v'] + a['tj'], luqu_tiaoji=a['tj'], luqu_unknown_id=0)
    print(f'产出组数 {len(agg)}, 红线剔除 {n_red}')
    # 录取端有但复试端缺失(学院 404)
    miss = collections.Counter()
    for (ccode, code6, mode), a in admit.items():
        if a['1v'] > 0 and (ccode, code6, mode) not in fushi:
            miss[ccode] += a['1v']
    for ccode, n in sorted(miss.items()):
        problems.append(f'复试端缺失: {cnames.get(ccode, ccode)}({ccode}) 一志愿录取{n}人未产出(学院公示页404/未列)')

    scope = (f'复试端=各学院一志愿复试成绩公示PDF(中央汇总页8132列24院,11院可用;'
             f'12院404撤页或清空未产出:机电/食品/人文/马克思/外国语/物理/动科/园艺/艺术/医工/体育/化工/法学等),'
             f'行级regex解析不依赖表头,只计考生编号前5位=10464;'
             f'录取端=全校统考拟录取名单PDF(99页,8412),一志愿{t1v}/调剂{ttj};'
             f'配对键(学院码,专业码,学习方式);红线剔除{n_red}组。partial覆盖。')
    source_meta = dict(site='河南科技大学研究生院及各学院官网',
                       label='河南科技大学2026年硕士研究生一志愿复试成绩汇总+统考拟录取名单',
                       article_url='https://yjsc.haust.edu.cn/info/1053/8412.htm',
                       title='河南科技大学2026年硕士研究生统考拟录取名单公示/一志愿复试成绩汇总',
                       file='复录比管线/原始件/河南科技大学/')
    path_, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    print('migration:', path_, n, 'rows')
    problems2, report = verify(agg, SCHOOL)
    for ln in report:
        print(ln)
    out_json(SCHOOL, dict(stats={'复试': tf, '一志愿录取_配对范围': sum(a['luqu'] - a['luqu_tiaoji'] for a in agg.values()),
                                 '全校一志愿录取': t1v, '全校调剂录取': ttj,
                                 'groups': len(agg), 'red_dropped': n_red,
                                 'per_college': per_college},
                          problems=problems + problems2))
    log_source(SCHOOL, [
        'https://yjsc.haust.edu.cn/info/1031/8132.htm | 一志愿复试成绩汇总页(24院链接)',
        'https://yjsc.haust.edu.cn/info/1053/8412.htm | 统考拟录取名单公示(PDF 99页)',
        f'11院复试PDF可用; 404撤页学院未产出; mig {MIG_NO:04d} rows {n}'])


if __name__ == '__main__':
    main()
