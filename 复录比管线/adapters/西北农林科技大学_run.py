# -*- coding: utf-8 -*-
"""西北农林科技大学 2026 复录比推算（迁移号 0161）
路线 a：学院级「复试成绩及拟录取情况汇总表/名单」双端 PDF。
解析：表头行=含「考生编号」的行（部分表有第二行子表头，从下一行起为数据）；
录取列=备注/复试结果：含「拟录取」且不含 不录取/递补/候补 → 拟录取；
放弃/自愿放弃 → 不计复试；调剂按考生编号前5位!=10712 自动识别。
跨页：动医专硕等 PDF 每页重复表头，天然安全。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import parse_pdf_tables, aggregate, emit_migration, out_json, log_source

SCHOOL, CODE, MIG = '西北农林科技大学', '10712', 161
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

FILES = [
    ('化学与药学院', '化学与药学院_00.pdf'),  # 药学学硕
    ('化学与药学院', '化学与药学院_01.pdf'),  # 药学专硕
    ('化学与药学院', '化学与药学院_02.pdf'),  # 制药工程
    ('化学与药学院', '化学与药学院_03.pdf'),  # 化学
    ('信息工程学院', '信息工程学院_00.pdf'),
    ('动物医学院', '动物医学院_00.pdf'),      # 学术学位
    ('动物医学院', '动物医学院_01.pdf'),      # 专业学位
    ('生命科学学院', '生命科学学院_调剂_00.pdf'),
    # 复试端有名单、录取端未获得（仅复试名单）→ 进入红线检查
    ('植物保护学院', '植物保护学院_复试名单_00.pdf'),
    ('植物保护学院', '植物保护学院_复试名单_01.pdf'),
]
FUSHI_ONLY = {'植物保护学院_复试名单_00.pdf', '植物保护学院_复试名单_01.pdf'}

CAND = re.compile(r'(1\d{14})')
CODE_RE = re.compile(r'(\d{6}|\d{5}Z\d)')


def clean(s):
    return re.sub(r'\s+', '', str(s) if s is not None else '')


def parse_file(college, path, fushi_only=False):
    rows = []
    tabs = parse_pdf_tables(path)
    for pno, t in tabs:
        hi = None
        for i, r in enumerate(t[:5]):
            if any('考生编号' in clean(c) or '准考证' in clean(c) for c in r):
                hi = i
                break
        if hi is None:
            continue
        header = [clean(c) for c in t[hi]]
        n = len(header)

        def find_col(keys, exclude=()):
            for j, h in enumerate(header):
                if any(k in h for k in keys) and not any(x in h for x in exclude):
                    return j
            return None

        c_cand = find_col(['考生编号', '准考证'])
        c_major = find_col(['拟录取专业名称', '报考专业', '复试专业'])
        c_code = find_col(['专业代码'])
        c_mode = find_col(['学习方式'])
        c_admit = find_col(['复试结果', '备注'])
        c_fs = find_col(['复试成绩', '复试总成绩'])
        data = t[hi + 1:]
        # 第二行子表头（笔试成绩/面试成绩/复试成绩）
        if data and not any(CAND.search(clean(c)) for c in data[0]):
            sub = [clean(c) for c in data[0]]
            for j, h in enumerate(sub):
                if h in ('复试成绩', '复试总成绩') and c_fs is None:
                    c_fs = j
            data = data[1:]
        cur_major = ''
        for r in data:
            cells = [clean(c) for c in r]
            if not any(cells):
                continue
            cand = None
            for c in cells:
                m = CAND.search(c)
                if m:
                    cand = m.group(1)
                    break
            if not cand:
                continue
            mv = cells[c_major] if c_major is not None and c_major < len(cells) else ''
            if mv:
                cur_major = mv
            major = cur_major
            code = cells[c_code] if c_code is not None and c_code < len(cells) else ''
            if code and not re.fullmatch(r'\d{6}|\d{5}Z\d', code):
                m2 = CODE_RE.search(code)
                code = m2.group(1) if m2 else ''
            if not code:
                m3 = CODE_RE.search(major or '')
                if m3:
                    code = m3.group(1)
            if code:
                major = re.sub(r'[（(]?' + re.escape(code) + r'[）)]?', '', major).strip()
                major = re.sub(r'\(\s*\)|（\s*）', '', major).strip()
            mode_v = cells[c_mode] if c_mode is not None and c_mode < len(cells) else ''
            direction = '非全日制' if '非全' in mode_v else ('全日制' if '全' in mode_v else '')
            admit_v = cells[c_admit] if c_admit is not None and c_admit < len(cells) else ''
            fs_v = cells[c_fs] if c_fs is not None and c_fs < len(cells) else ''
            giveup = any(k in admit_v for k in ('放弃', '缺考', '未参加'))
            is_yes = ('拟录取' in admit_v
                      and not any(k in admit_v for k in ('不录取', '不予录取', '递补', '候补')))
            if fushi_only:
                is_yes = False
            attended = not giveup and (bool(re.fullmatch(r'\d+(\.\d+)?', fs_v)) or is_yes
                                       or fushi_only)
            if attended:
                rows.append({'college': college, 'code': code, 'major': major,
                             'direction': direction, 'cand': cand, 'name': '',
                             'kind': '复试', 'note': ''})
            if is_yes:
                rows.append({'college': college, 'code': code, 'major': major,
                             'direction': direction, 'cand': cand, 'name': '',
                             'kind': '拟录取',
                             'note': 'tiaoji' if not cand.startswith(CODE) else ''})
    return rows


def main():
    all_rows, stats = [], {}
    for college, fn in FILES:
        path = os.path.join(RAW, fn)
        if not os.path.exists(path):
            stats[fn] = {'error': 'missing'}
            continue
        rows = parse_file(college, path, fn in FUSHI_ONLY)
        stats[fn] = {'rows': len(rows)}
        all_rows.extend(rows)
        print(fn, 'rows:', len(rows))
    agg = aggregate(all_rows, CODE)
    problems = []
    for key in sorted(agg.keys()):
        a = agg[key]
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if tongkao > a['fushi']:
            problems.append(f'{key}: 统考录取{tongkao}>复试{a["fushi"]}，复试端不全，组剔除')
            del agg[key]
        elif a['fushi'] == 0 or tongkao <= 0:
            problems.append(f'{key}: 复试{a["fushi"]}/统考录取{tongkao}，端缺失不产出')
            del agg[key]
    problems += [
        '植物保护学院: 仅获得复试名单(2专业)，拟录取结果公示未找到，不产出',
        '林学院: 仅一志愿/调剂拟录取名单(扫描件无录取标记对照)，复试端名单未获得，不产出',
        '机械与电子工程学院: 仅调剂拟录取名单(无复试端)，不产出',
        '资源环境学院: 公示附件PDF无法解析表格(疑似扫描件)，不产出',
        '食品科学与工程学院/风景园林艺术学院: 公示附件已从官网撤下(附件链接失效)，不产出',
        '农学院/园艺学院/动物科技学院/经济管理学院/人文社会发展学院/草业与草原学院/'
        '理学院/语言文化学院/葡萄酒学院/水土保持研究所: 2026双端名单未检索到可用公开件，不产出',
    ]
    for p in problems:
        print('PROBLEM:', p)
    source_meta = {
        'site': '西北农林科技大学各学院官网',
        'label': '西北农林科技大学2026年硕士研究生复试成绩及拟录取情况汇总表(学院级)',
        'article_url': 'https://hxyyxy.nwafu.edu.cn/yjsjy/yjszsB/a2d99f849a734cdb9e55ef004fb00fdb.htm',
        'title': '西北农林科技大学2026年硕士研究生复试成绩及拟录取情况公示',
        'file': '复录比管线/原始件/西北农林科技大学/',
    }
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG,
                             scope_extra='学院级双端汇总表(备注列标拟录取/不录取)；'
                                         '放弃/自愿放弃不计复试；拟递补/待递补按未录取计；'
                                         '校级拟录取总名单公示期已过附件撤下；'
                                         '农/园艺/动科/水建/经管/资环/林/食品等学院双端件未获得已剔除')
    out_json(SCHOOL, {'stats': stats, 'problems': problems,
                      'groups': {str(k): {kk: (vv if kk != 'names' else None) for kk, vv in v.items()}
                                 for k, v in agg.items()},
                      'mig': MIG, 'rows': n})
    tf = sum(v['fushi'] for v in agg.values())
    tl = sum(v['luqu'] for v in agg.values())
    ttj = sum(v['luqu_tiaoji'] for v in agg.values())
    print(f'{SCHOOL}: rows={n} 复试合计={tf} 拟录取合计={tl}(含调剂{ttj}) 统考={tl-ttj}')
    print('migration:', path)
    log_source(SCHOOL, [f'[run] -> {n} rows, mig {MIG:04d}'])


if __name__ == '__main__':
    main()
