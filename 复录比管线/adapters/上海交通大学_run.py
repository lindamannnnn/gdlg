# -*- coding: utf-8 -*-
"""上海交通大学 2026 复录比推算（迁移号 0160）
路线 a/b：各学院自发布「复试结果公示」双端单表。
航空航天学院为路线 c：结果页(仅拟录取) + 复试通知页(复试名单) 配对。
解析要点：
- 单元格换行先去除空白再匹配 15 位考生编号（外国语 PDF 编号跨行断裂）。
- 备注型录取列（备注/公示备注）：空白或专项说明=拟录取，含 不录取/放弃/缺考/候补=不录取。
- 含「放弃/缺考」者不计复试。
- 凯原法学院 PDF 每页重复表头，跨页天然安全；其他 PDF 同文件内无表头时继承上一表列映射。
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (save_raw, fetch, log_source, parse_any, aggregate,
                      emit_migration, out_json)

SCHOOL, CODE, MIG = '上海交通大学', '10248', 160
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SOURCES = [
    {'url': 'https://www.physics.sjtu.edu.cn/yjszs/6008.html', 'college': '物理与天文学院', 'file': '物理与天文学院.html'},
    {'url': 'https://en.smse.sjtu.edu.cn/new/5315', 'college': '材料科学与工程学院', 'file': '材料科学与工程学院.html'},
    {'url': 'https://soai.sjtu.edu.cn/cn/show/456', 'college': '人工智能学院', 'file': '人工智能学院.html'},
    {'url': 'https://www.sipa.sjtu.edu.cn/show/6669', 'college': '国际与公共事务学院', 'file': '国际与公共事务学院.html'},
    {'url': 'https://acem.sjtu.edu.cn/notices/95278.html', 'college': '安泰经济与管理学院', 'file': '安泰经济与管理学院.html'},
    {'url': 'https://www.sugli.sjtu.edu.cn/notice/3085.html', 'college': '中美物流研究院', 'file': '中美物流研究院.html'},
    {'url': 'https://designschool.sjtu.edu.cn/dynamic/notice/detail/69ccb7c8f1a8cf2388a01221', 'college': '设计学院', 'file': '设计学院.html'},
    {'url': 'https://www.aero.sjtu.edu.cn/post/3174', 'college': '航空航天学院', 'file': '航空航天学院.html', 'mode': 'admit_only'},
    {'url': 'https://www.aero.sjtu.edu.cn/post/3165', 'college': '航空航天学院', 'file': '航空航天学院_复试名单.html', 'mode': 'fushi_only'},
    {'url': 'https://gift.sjtu.edu.cn/storage/gift/web/cn/article/2026/04/07815efad258e4b796abe7c6293c8a8a.pdf', 'college': '溥渊未来技术学院', 'file': '溥渊未来技术学院.pdf'},
    {'url': 'https://sfl.sjtu.edu.cn/storage/sfl/web/cn/article/2026/04/633387d811127f5c9b9933093e70c104.pdf', 'college': '外国语学院', 'file': '外国语学院.pdf'},
    {'url': 'https://law.sjtu.edu.cn/resource/upload/202604/0403_193822_838.pdf', 'college': '凯原法学院', 'file': '凯原法学院.pdf'},
    {'url': 'https://shss.sjtu.edu.cn/Kindeditor/Upload/file/20260330/202603301630410554478.pdf', 'college': '人文学院', 'file': '人文学院.pdf'},
]

CAND = re.compile(r'(1\d{14})')
CODE_RE = re.compile(r'(\d{6}|\d{5}Z\d|\d{4}Z\d{2})')
REJ = ('不录取', '不予录取', '未录取', '淘汰', '候补')
GIVEUP = ('放弃', '缺考', '未参加')


def clean(s):
    return re.sub(r'\s+', '', s or '')


def find_col(header, keys, exclude=()):
    for j, h in enumerate(header):
        if any(k in h for k in keys) and not any(x in h for x in exclude):
            return j
    return None


def parse_table(table, college, mode, inherited=None):
    """→ (rows, used_col_map or None)。mode: dual/admit_only/fushi_only"""
    if not table:
        return [], inherited
    hi = None
    for i, row in enumerate(table[:6]):
        jn = ''.join(clean(c) for c in row)
        if ('考生编号' in jn or '准考证' in jn) and ('成绩' in jn or '录取' in jn or '姓名' in jn):
            hi = i
            break
    if hi is None:
        if inherited and any(CAND.search(clean(c)) for c in table[0]):
            col, data_rows = inherited, table
        else:
            return [], inherited
    else:
        header = [clean(c) for c in table[hi]]
        col = {
            'cand': find_col(header, ['考生编号', '准考证']),
            'name': find_col(header, ['考生姓名', '姓名']),
            'major': find_col(header, ['学科代码和名称', '复试专业代码和名称', '报考专业及代码',
                                       '拟录取专业', '报考专业']),
            'code': find_col(header, ['报考专业代码', '专业代码']),
            'mode': find_col(header, ['学习方式']),
            'fushi': find_col(header, ['复试成绩', '复试总分']),
            'admit': find_col(header, ['是否拟录取', '复试结果', '录取结果', '备注', '公示备注']),
        }
        if col['cand'] is None:
            return [], inherited
        data_rows = table[hi + 1:]
    rows = []
    cur_major = ''
    for r in data_rows:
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
        mtxt = cells[col['major']] if col['major'] is not None and col['major'] < len(cells) else ''
        if mtxt and not re.fullmatch(r'[/\-\s]*', mtxt):
            cur_major = mtxt
        code = cells[col['code']] if col.get('code') is not None and col['code'] < len(cells) else ''
        major = cur_major
        if code and not re.fullmatch(r'\d{5}[\dA-Z]|\d{6}|\d{4}Z\d{2}|\d{5}Z\d', code):
            cm2 = CODE_RE.search(code)  # 代码列实为「代码+名称」混合文本
            code = cm2.group(1) if cm2 else ''
        if not code:
            cm = CODE_RE.search(major or '')
            if cm:
                code = cm.group(1)
        if code:
            major = re.sub(r'[（(]?' + re.escape(code) + r'[）)]?', '', major).strip()
            major = re.sub(r'\(\s*\)|（\s*）', '', major).strip()  # 去掉空括号对
        mode_v = cells[col['mode']] if col['mode'] is not None and col['mode'] < len(cells) else ''
        direction = '非全日制' if '非全' in mode_v else ('全日制' if '全' in mode_v else '')
        admit_v = cells[col['admit']] if col['admit'] is not None and col['admit'] < len(cells) else ''
        fs_v = cells[col['fushi']] if col['fushi'] is not None and col['fushi'] < len(cells) else ''
        rejected = any(k in admit_v for k in REJ)
        giveup = any(k in admit_v for k in GIVEUP)
        if mode == 'admit_only':
            is_yes = True
        elif mode == 'fushi_only':
            is_yes = False
        elif col['admit'] is None:
            is_yes = True  # 无录取列的结果名单（全为拟录取）
        else:
            is_yes = (not rejected) and (not giveup)
            # 备注型空白=拟录取；显式「不录取/否」已被 rejected 捕获
        giveup_row = giveup or any(k in fs_v for k in GIVEUP)
        if mode == 'fushi_only':
            attended = not giveup_row          # 官方复试名单全员计复试
        elif mode == 'admit_only':
            attended = False                   # 结果页只供录取端，避免与名单页重复计复试
        else:
            attended = (bool(re.fullmatch(r'\d+(\.\d+)?', fs_v)) and not giveup_row) or is_yes
        if attended:
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand, 'name': '', 'kind': '复试', 'note': ''})
        if is_yes:
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand, 'name': '',
                         'kind': '拟录取',
                         'note': 'tiaoji' if not cand.startswith(CODE) else ''})
    return rows, col if hi is not None else inherited


def main():
    all_rows, stats = [], {}
    for src in SOURCES:
        local = os.path.join(BASE, '原始件', SCHOOL, src['file'])
        if not os.path.exists(local):
            try:
                save_raw(SCHOOL, src['file'], fetch(src['url']))
            except Exception as e:
                stats[src['file']] = {'error': str(e)}
                continue
        tables = parse_any(local)
        rows_all, inherited = [], None
        for t in tables:
            rows, inherited = parse_table(t, src['college'], src.get('mode', 'dual'), inherited)
            rows_all.extend(rows)
        stats[src['file']] = {'tables': len(tables), 'rows': len(rows_all)}
        all_rows.extend(rows_all)
        print(f"{src['file']}: tables={len(tables)} rows={len(rows_all)}")
    agg = aggregate(all_rows, CODE)
    # 红线：统考录取 > 复试 → 剔除该组
    problems = []
    for key in list(agg):
        a = agg[key]
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if tongkao > a['fushi']:
            problems.append(f'{key}: 统考录取{tongkao}>复试{a["fushi"]}，复试端不全，组剔除')
            del agg[key]
        elif a['fushi'] == 0 or tongkao <= 0:
            problems.append(f'{key}: 复试{a["fushi"]}/统考录取{tongkao}，端缺失不产出')
            del agg[key]
    # 航空 admit>fushi 诊断
    for p in problems:
        print('PROBLEM:', p)
    source_meta = {
        'site': '上海交通大学各学院官网',
        'label': '上海交通大学2026年硕士研究生招生复试结果公示(学院级名单)',
        'article_url': SOURCES[0]['url'],
        'title': '上海交通大学2026年硕士研究生复试结果公示',
        'file': '复录比管线/原始件/上海交通大学/',
    }
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG,
                             scope_extra='学院级双端单表(航空航天学院为结果页+复试名单配对)；'
                                         '备注型录取列空白按拟录取计；放弃/缺考不计复试；'
                                         '校级集中公示系统ga.sjtu.edu.cn已切换到2027无法回溯,'
                                         '电子信息类大院(计算机/电气/自动化与感知/集成电路等)结果仅发布于该系统,未覆盖')
    out_json(SCHOOL, {'stats': stats, 'problems': problems,
                      'groups': {str(k): {kk: (vv if kk != 'names' else None) for kk, vv in v.items()}
                                 for k, v in agg.items()},
                      'mig': MIG, 'rows': n})
    tf = sum(v['fushi'] for v in agg.values())
    tl = sum(v['luqu'] for v in agg.values())
    print(f'{SCHOOL}: rows={n} 复试合计={tf} 拟录取合计={tl}')
    print('migration:', path)
    log_source(SCHOOL, [f'[run] {len(SOURCES)} sources -> {n} rows, mig {MIG:04d}'])


if __name__ == '__main__':
    main()
