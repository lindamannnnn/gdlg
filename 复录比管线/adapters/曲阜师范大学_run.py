#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""曲阜师范大学(10446) 2026 复录比：校级 一志愿复试资格名单.pdf + 拟录取名单.pdf，文字流锚点解析。
拟录取行结构: [学院代码3d,学院名,专业代码6d,专业名(+方向代码2d可合并),方向代码2d?,方向名+学习形式,cand,姓名,3科成绩,备注?]
复试行结构:   [学院代码3d,学院名,学习形式,专业代码6d,专业名,研究方向,cand+姓名合并,排名...]
迁移号硬编码 0322。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, aggregate, verify, emit_migration, out_json

SCHOOL, CODE, MIG = '曲阜师范大学', '10446', 322
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)

HDR_LUQU = {'录取学院（所）代码录取学院（所）名称录取专业代码录取专业名称',
            '录取研究方向代码录取研究方向名称录取学习形式考生编号',
            '姓名', '初试总成绩复试总成绩总成绩', '备注'}
XINGSHI = ('非全日制', '全日制')

def strip_xingshi(s):
    for x in XINGSHI:
        if s.endswith(x):
            return s[:-len(x)]
    return s

def parse_luqu(path):
    lines = [(p, l) for p, l in pdf_text_lines(path) if l not in HDR_LUQU]
    rows, bad = [], []
    for i, (p, ln) in enumerate(lines):
        if not re.fullmatch(r'\d{15}', ln):
            continue
        try:
            # 锚点：cand 前 5 行内找 6 位专业代码（可能与学院名/专业名合并）
            j, college_pre, head_extra = None, '', None
            for back in range(2, 7):
                t = lines[i-back][1]
                if re.fullmatch(r'\d{6}', t):
                    j = i - back; code6 = t; break
                m = re.match(r'^(\d{6})(\D.*)$', t)          # 代码在行首+专业名
                if m:
                    j = i - back; code6 = m.group(1); head_extra = m.group(2); break
                m = re.match(r'^(\D.*?)(\d{6})$', t)          # 学院名+代码在行尾
                if m:
                    j = i - back; code6 = m.group(2); college_pre = m.group(1); break
            assert j is not None, 'no code6 anchor'
            fields = [l for _, l in lines[j+1:i]]            # code6 与 cand 之间
            if head_extra:
                fields.insert(0, head_extra)
            assert 1 <= len(fields) <= 5, f'fields={fields}'
            if fields[-1] in XINGSHI:
                direction = fields[-2] if len(fields) >= 2 else ''
                rest = fields[:-2]
            else:
                direction = strip_xingshi(fields[-1])
                rest = fields[:-1]
            if len(rest) == 2:                                # 专业名+方向代码各占一行
                major = rest[0]
            elif len(rest) == 1:                              # 方向代码并入专业名行尾
                m = re.match(r'^(.*?)(\d{2})$', rest[0])
                major = m.group(1) if m else rest[0]
            else:
                major = rest[0] if rest else ''
            if college_pre:
                college = college_pre
                assert re.fullmatch(r'\d{3}', lines[j-1][1]), f'ccode={lines[j-1][1]}'
            else:
                college = lines[j-1][1]
                ccode = lines[j-2][1]
                if not re.fullmatch(r'\d{3}', ccode):
                    m = re.match(r'^(\d{3})(.*)$', ccode)     # 学院代码并入学院名行首
                    assert m, f'ccode={ccode}'
                    college = m.group(2) or college
            name = re.sub(r'[\d.]+$', '', lines[i+1][1])
            rows.append(dict(kind='录取', cand=ln, name=name, college=college,
                             code=code6, major=major, direction=direction))
        except (IndexError, AssertionError) as e:
            bad.append((ln, str(e)))
    return rows, bad

HDR_FUSHI_PAT = re.compile(r'(考生编号|专业排名|研究方向排名|初试总成绩|附加分|^序号$|^备注$|^学院$|^专业$|^研究方向$|^学习形式$|^姓名$)')

def parse_fushi(path):
    lines = [(p, l) for p, l in pdf_text_lines(path)
             if not HDR_FUSHI_PAT.search(l) or re.search(r'\d{15}', l)]
    rows, bad = [], []
    for i, (p, ln) in enumerate(lines):
        m = re.match(r'^(.*?)(\d{15})\s*(.*)$', ln)
        if not m:
            continue
        lead, cand, name = m.group(1), m.group(2), m.group(3)
        try:
            # 锚点：cand 前 3 行内找 6 位专业代码
            j = None
            for back in (2, 3, 4):
                if re.fullmatch(r'\d{6}', lines[i-back][1]):
                    j = i - back; break
            assert j is not None, f'no code6 anchor near {lines[i-3][1]}'
            code6 = lines[j][1]
            below = [l for _, l in lines[j+1:i]]     # 专业名[,研究方向]
            if len(below) == 2:
                major, direction = below
            else:
                t = below[0]
                if t.endswith('不区分研究方向'):
                    major, direction = t[:-7], '不区分研究方向'
                else:
                    major, direction = t, ''
            if lead:                               # 研究方向并入考生编号行
                direction = lead
            c_line = lines[j-1][1]
            if c_line in XINGSHI:                    # 形式独占一行
                college = lines[j-2][1]
                assert re.fullmatch(r'\d{3}', lines[j-3][1]), f'ccode={lines[j-3][1]}'
            else:                                    # 学院名+形式合并
                xs = next((x for x in XINGSHI if c_line.endswith(x)), None)
                assert xs, f'xingshi={c_line}'
                college = c_line[:-len(xs)]
                assert re.fullmatch(r'\d{3}', lines[j-2][1]), f'ccode={lines[j-2][1]}'
            rows.append(dict(kind='复试', cand=cand, name=name, college=college,
                             code=code6, major=major, direction=direction))
        except (IndexError, AssertionError) as e:
            bad.append((cand, str(e)))
    return rows, bad

def main():
    luqu, bad1 = parse_luqu(os.path.join(RAW, '拟录取名单.pdf'))
    fushi, bad2 = parse_fushi(os.path.join(RAW, '一志愿复试资格名单.pdf'))
    print(f'拟录取解析 {len(luqu)} 行 bad={len(bad1)}; 复试解析 {len(fushi)} 行 bad={len(bad2)}')
    if bad1[:5]: print('bad_luqu样本:', bad1[:5])
    if bad2[:5]: print('bad_fushi样本:', bad2[:5])
    rows = fushi + luqu
    agg = aggregate(rows, CODE)
    problems, rep = verify(agg, SCHOOL)
    print(rep[0])
    # ratio>=1.0 过滤
    dropped = {}
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tongkao > 0 and a['fushi'] < tongkao:
            dropped[k] = dict(fushi=a['fushi'], luqu=a['luqu'], tiaoji=a['luqu_tiaoji'])
            del agg[k]
            problems.append(f'复录比<1 剔除: {k} 复试{dropped[k]["fushi"]}/统考录取{tongkao}')
    print(f'ratio<1 剔除 {len(dropped)} 组')
    meta = dict(site='曲阜师范大学研究生处', label='2026硕士一志愿复试资格名单+拟录取名单公示',
                article_url='https://yjs.qfnu.edu.cn/info/1044/5168.htm;https://yjs.qfnu.edu.cn/info/1044/5141.htm',
                title='曲阜师范大学2026年硕士研究生拟录取名单公示/一志愿复试资格名单',
                file='原始件/曲阜师范大学/拟录取名单.pdf;原始件/曲阜师范大学/一志愿复试资格名单.pdf')
    path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG,
                             scope_extra='复试端=一志愿复试资格名单；录取端=拟录取名单(含调剂，按考生编号前5位剔除)')
    print('emit:', path, n, '行')
    out_json(SCHOOL, {'rep': rep, 'problems': problems,
                      'dropped': {str(k): v for k, v in dropped.items()},
                      'parse': {'luqu': len(luqu), 'fushi': len(fushi),
                                'bad_luqu': bad1[:50], 'bad_fushi': bad2[:50]},
                      'agg': {str(k): {kk: (sorted(vv) if isinstance(vv, set) else vv)
                                       for kk, vv in v.items() if kk != 'names'}
                              for k, v in agg.items()}})

if __name__ == '__main__':
    main()
