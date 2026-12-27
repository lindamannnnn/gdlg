#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安徽师范大学 10370 复录比推算（迁移 0244）。
数据形态：各学院「复试结果（一志愿）」单表双端
  列: 序号/考生姓名/考生编号/初试总成绩/复试成绩(复试总成绩)/总成绩/
      拟录取专业代码/拟录取专业名称/拟录取研究方向名称/拟录取学习方式/备注
  变体: 计算机 PDF 多一列「录取意见」，无研究方向列。
备注语义:
  含'拟录取'          → 复试+录取 双端计
  放弃复试/未参加复试/未报到 → 未实际参加，不计
  其他(指标已满/名额已满/复试不合格/总成绩不合格/自愿放弃/空+有复试成绩) → 仅复试
非拟录取行专业列为空 → 表内按专业连续块排序，用前向填充继承上一个非空专业标签。
口径: 仅一志愿批次；调剂复试结果页(考生编号前缀≠10370)整页剔除。
红线: 逐组 统考录取>复试 → 丢弃记 problems。
"""
import os, sys, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fitz
from pipeline import html_tables, aggregate, verify, emit_migration, out_json

SCHOOL, CODE = '安徽师范大学', '10370'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)

# (文件, 学院, 来源URL)
FILES = [
    ('教育_一志愿_38428.html', '教育科学学院', 'https://edu.ahnu.edu.cn/info/1058/38428.htm'),
    ('体育_一志愿_59627.html', '体育学院', 'https://ty.ahnu.edu.cn/info/1125/59627.htm'),
    ('音乐_一志愿_23769.html', '音乐学院', 'https://music.ahnu.edu.cn/info/1063/23769.htm'),
    ('美术_一志愿_17368.html', '美术学院', 'https://msxy.ahnu.edu.cn/info/1009/17368.htm'),
    ('历史_一志愿_29970.html', '历史学院', 'https://history.ahnu.edu.cn/info/1063/29970.htm'),
    ('物电_一志愿_22317.html', '物理与电子信息学院', 'https://physics.ahnu.edu.cn/info/1094/22317.htm'),
    ('化学_一志愿_35296.html', '化学与材料科学学院', 'https://chem.ahnu.edu.cn/info/1061/35296.htm'),
    ('地理_一志愿_24550.html', '地理与旅游学院', 'https://geography.ahnu.edu.cn/info/1063/24550.htm'),
    ('图书馆_一志愿_195174.html', '图书馆', 'https://lib1.ahnu.edu.cn/info/2476/195174.htm'),
    ('生态_一志愿.pdf', '生态与环境学院', 'https://envirsci.ahnu.edu.cn/__local/B/25/F7/909FFC961AEA5BB343C92092F3A_1D49BA89_D477.pdf'),
    ('经管_一志愿结果.pdf', '经济管理学院', 'https://jgxy.ahnu.edu.cn/__local/0/50/C0/06D33B7D7E0F2F599DFA706A0D4_9F22DA0F_22AF6.pdf'),
    ('法学_2.pdf', '法学院', 'https://law.ahnu.edu.cn/__local/F/83/AC/185ABF9B10EA433CEBDB695A71D_986998B4_19F71.pdf'),
    ('马院_2.pdf', '马克思主义学院', 'https://marx.ahnu.edu.cn/__local/A/92/E3/765C82B2DFD87E66D08A933238C_2C23B0DC_18880.pdf'),
    ('数学_1.pdf', '数学与统计学院', 'https://math.ahnu.edu.cn/__local/B/0B/D0/F8138F4359EEAB17C0DF6D5B5F7_555880D0_19323.pdf'),
    ('计算机_一志愿_结果.pdf', '计算机与信息学院', 'https://ci.ahnu.edu.cn/info/1139/17536.htm'),
]

SKIP_NOTES = ('放弃复试', '未参加复试', '未报到')


def norm(s):
    return re.sub(r'\s+', '', (s or ''))


def find_col(header, *keys):
    for i, h in enumerate(header):
        hh = norm(h)
        if any(k in hh for k in keys):
            return i
    return None


def parse_table(tbl, college, stats):
    """tbl: list[list[str]]。返回标准行。表内专业标签前向填充。"""
    # 定位表头行
    hi = None
    for i, r in enumerate(tbl[:5]):
        cells = [norm(c) for c in r]
        if '考生编号' in cells and any('复试' in c and '成绩' in c for c in cells):
            hi = i
            break
    if hi is None:
        return []
    header = tbl[hi]
    c_name = find_col(header, '姓名')
    c_cand = find_col(header, '考生编号')
    c_fs = find_col(header, '复试成绩', '复试总成绩')
    c_code = find_col(header, '专业代码')
    c_major = find_col(header, '专业名称')
    if c_major is None:  # 计算机表头为「拟录取专业」精确列
        for i, h in enumerate(header):
            if norm(h) == '拟录取专业':
                c_major = i
                break
    c_dir = find_col(header, '研究方向')
    c_note = find_col(header, '录取意见')
    c_note2 = find_col(header, '备注', '是否拟录取')
    rows = []
    cur = ('', '', '')  # (code, major, direction) 前向填充
    for r in tbl[hi + 1:]:
        if not r or len(r) < 5:
            continue
        cells = [(c or '').strip() for c in r]
        if norm(cells[0]) in ('序号', '') and c_cand is not None and norm(cells[c_cand]) in ('考生编号', ''):
            continue  # 跨页重复表头
        name = cells[c_name] if c_name is not None and c_name < len(cells) else ''
        cand = cells[c_cand] if c_cand is not None and c_cand < len(cells) else ''
        cand = re.sub(r'\s+', '', cand)
        if not name or '姓名' in name:
            continue
        fs = cells[c_fs] if c_fs is not None and c_fs < len(cells) else ''
        code = norm(cells[c_code]) if c_code is not None and c_code < len(cells) else ''
        major = norm(cells[c_major]) if c_major is not None and c_major < len(cells) else ''
        direction = norm(cells[c_dir]) if c_dir is not None and c_dir < len(cells) else ''
        note = norm(cells[c_note]) if c_note is not None and c_note < len(cells) else ''
        note2 = norm(cells[c_note2]) if c_note2 is not None and c_note2 < len(cells) else ''
        allnote = note + '|' + note2
        if code and code.isdigit() and len(code) == 5:
            code = code.zfill(6)
        if code:
            cur = (code, major, direction)
        gcode, gmajor, gdir = cur
        if '拟录取' in allnote:
            kind2 = True   # 双端
            fushi = True
        elif any(s in allnote for s in SKIP_NOTES):
            stats['skip_' + college] = stats.get('skip_' + college, 0) + 1
            continue
        else:
            kind2 = False
            fushi = bool(re.match(r'^\d+(\.\d+)?$', fs.strip())) or bool(allnote.strip('|'))
        if not fushi and not kind2:
            continue
        base = {'college': college, 'code': gcode, 'major': gmajor, 'direction': gdir,
                'cand': cand, 'name': name, 'note': allnote}
        if fushi:
            rows.append(dict(base, kind='复试'))
        if kind2:
            rows.append(dict(base, kind='拟录取'))
        if not gcode:
            stats['nolabel_' + college] = stats.get('nolabel_' + college, 0) + 1
    return rows


def get_tables(path):
    if path.endswith('.pdf'):
        doc = fitz.open(path)
        out = []
        for page in doc:
            for t in page.find_tables().tables:
                out.append(t.extract())
        return out
    return html_tables(open(path, encoding='utf-8', errors='ignore').read())


def main():
    rows, stats, per_file = [], {}, []
    for fname, college, url in FILES:
        path = os.path.join(RAW, fname)
        tables = get_tables(path)
        # 选含'考生编号'表头的最大表（HTML 页面可能多个 table）
        cands = []
        for t in tables:
            for r in t[:5]:
                if any('考生编号' in norm(c) for c in r):
                    cands.append(t)
                    break
        if not cands:
            per_file.append((fname, college, 'NO_TABLE'))
            continue
        if fname.endswith('.pdf'):
            # PDF: 单表跨页，续页表无表头 → 全部合并后一次性解析
            big = []
            for t in tables:
                big.extend(t)
            got = parse_table(big, college, stats)
        else:
            got = parse_table(max(cands, key=len), college, stats)
        fs = sum(1 for g in got if g['kind'] == '复试')
        lq = sum(1 for g in got if g['kind'] == '拟录取')
        per_file.append((fname, college, f'复试{fs}/拟录取{lq}'))
        rows.extend(got)

    for pf in per_file:
        print(pf)
    agg = aggregate(rows, CODE)
    problems = ['外国语学院: 一志愿复试结果页正文为空(疑似撤稿),未产出',
                '文学院: 仅找到一志愿复试名单(无复试结果),未产出',
                '生命科学学院: 复试结果页已撤(2026-04发布,现不可达),未产出',
                '新闻与传播学院: 复试结果页已撤(2026-03/04发布,现不可达),未产出',
                '合肥高等研究院: 仅调剂批次,未产出']
    for k, v in stats.items():
        if k.startswith('nolabel_'):
            problems.append(f'{k[8:]}: {v}行无专业标签(表首未录取行),计入空组')
    dropped = []
    for key in list(agg.keys()):
        a = agg[key]
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if tongkao > a['fushi']:
            problems.append(f'{key}: 统考录取{tongkao}>复试{a["fushi"]},丢弃')
            dropped.append(key)
            del agg[key]
        if key[1] == '' and a['fushi'] == a['luqu'] and a['fushi'] > 0:
            pass  # 空专业组保留但记录
    pr, rep = verify(agg, SCHOOL)
    problems.extend(pr)
    for ln in rep:
        print(ln)

    meta = {'site': '安徽师范大学各学院官网', 'label': '2026年硕士研究生招生复试结果(一志愿)汇总',
            'article_url': 'https://yz.ahnu.edu.cn/info/1003/9026.htm',
            'title': '安徽师范大学2026年硕士研究生招生复试与录取工作信息汇总及各学院复试结果(一志愿)',
            'file': '原始件/安徽师范大学/各学院复试结果(一志愿)页面及PDF'}
    path, n = emit_migration(SCHOOL, CODE, agg, meta, 244,
                             scope_extra='仅一志愿批次(学院复试结果表单表双端);调剂批次结果页整页剔除;'
                                         '非拟录取行专业标签按表内连续块前向填充;'
                                         '外语/文/生科/新传学院结果页缺失未产出')
    print('migration:', path, 'rows:', n)
    out_json(SCHOOL, {'problems': problems, 'dropped': [list(map(str, d)) for d in dropped],
                      'per_file': per_file, 'stats': stats,
                      'fushi_total': sum(1 for r in rows if r['kind'] == '复试'),
                      'luqu_total': sum(1 for r in rows if r['kind'] == '拟录取'),
                      'groups': {str(k): {kk: vv for kk, vv in a.items() if kk != 'names'}
                                 for k, a in agg.items()}}, name='聚合.json')
    for k, a in sorted(agg.items(), key=lambda kv: -kv[1]['fushi'])[:10]:
        print(' 热门', k[0], k[1], k[2], k[3][:10], '复试', a['fushi'], '统考录取', a['luqu'] - a['luqu_tiaoji'])


if __name__ == '__main__':
    main()
