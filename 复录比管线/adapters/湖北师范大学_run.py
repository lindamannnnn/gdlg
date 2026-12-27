#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""湖北师范大学(10513) 2026 复录比：校级 一志愿复试资格名单 + 一志愿拟录取(一/二) + 调剂拟录取，文字流锚点解析。
行结构: [姓名, cand, 学院, 专业, 分数..., 学习方式] — cand 为锚，i-1=姓名, i+1=学院, i+2=专业。无专业代码/方向。
迁移号硬编码 0323。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, aggregate, verify, emit_migration, out_json

SCHOOL, CODE, MIG = '湖北师范大学', '10513', 323
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)

def parse(path, kind):
    lines = pdf_text_lines(path)
    rows, bad, wrong_year = [], [], []
    for i, (p, ln) in enumerate(lines):
        m = re.search(r'(\d{15})', ln)
        if not m:
            continue
        cand = m.group(1)
        if cand[5] != '6':
            wrong_year.append(cand); continue
        name = lines[i-1][1] if i >= 1 else ''
        college = lines[i+1][1] if i+1 < len(lines) else ''
        off = 2
        while college.count('（') > college.count('）') and i+off < len(lines):
            college += lines[i+off][1]          # 学院名跨行断裂合并
            off += 1
        major = lines[i+off][1] if i+off < len(lines) else ''
        if not re.fullmatch(r'[一-鿿·]{2,4}', name):
            bad.append((cand, f'name={name}')); continue
        if not college or re.search(r'\d', college) or len(college) < 2:
            bad.append((cand, f'college={college}')); continue
        if re.fullmatch(r'[\d.]+', major):
            bad.append((cand, f'major={major}')); continue
        rows.append(dict(kind=kind, cand=cand, name=name, college=college,
                         code='', major=major, direction=''))
    return rows, bad, wrong_year

def main():
    fushi, bad_f, wy1 = parse(os.path.join(RAW, '一志愿复试资格名单.pdf'), '复试')
    lq1, bad_l1, wy2 = parse(os.path.join(RAW, '一志愿拟录取名单.pdf'), '录取')
    lq2, bad_l2, wy3 = parse(os.path.join(RAW, '一志愿拟录取名单_二.pdf'), '录取')
    tj, bad_t, wy4 = parse(os.path.join(RAW, '调剂拟录取名单.pdf'), '录取')
    print(f'复试 {len(fushi)} bad={len(bad_f)}; 一志愿拟录取 {len(lq1)}+{len(lq2)} bad={len(bad_l1)+len(bad_l2)}; 调剂 {len(tj)} bad={len(bad_t)}')
    for tag, b in [('fushi', bad_f), ('lq1', bad_l1), ('lq2', bad_l2), ('tj', bad_t)]:
        if b[:5]: print(tag, 'bad样本:', b[:5])
    wy = wy1 + wy2 + wy3 + wy4
    if wy: print('届次不符(弃用):', wy)
    rows = fushi + lq1 + lq2 + tj
    agg = aggregate(rows, CODE)
    problems, rep = verify(agg, SCHOOL)
    print(rep[0])
    dropped = {}
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tongkao > 0 and a['fushi'] < tongkao:
            dropped[k] = dict(fushi=a['fushi'], luqu=a['luqu'], tiaoji=a['luqu_tiaoji'])
            del agg[k]
            problems.append(f'复录比<1 剔除: {k} 复试{dropped[k]["fushi"]}/统考录取{tongkao}')
    print(f'ratio<1 剔除 {len(dropped)} 组')
    meta = dict(site='湖北师范大学研究生院/信息公开网', label='2026硕士一志愿复试资格名单+一志愿/调剂拟录取名单公示',
                article_url='https://xxgk.hbnu.edu.cn/2026/0429/c3405a193791/page.htm;https://xxgk.hbnu.edu.cn/2026/0429/c3406a193792/page.htm;https://xxgk.hbnu.edu.cn/2026/0429/c3406a193794/page.htm',
                title='湖北师范大学2026年硕士研究生复试资格(一志愿)/拟录取名单公示',
                file='原始件/湖北师范大学/一志愿复试资格名单.pdf;原始件/湖北师范大学/一志愿拟录取名单.pdf;原始件/湖北师范大学/一志愿拟录取名单_二.pdf;原始件/湖北师范大学/调剂拟录取名单.pdf')
    path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG,
                             scope_extra='名单无专业代码与方向列，按(学院,专业)聚合；复试端=一志愿复试资格名单；录取端=一志愿拟录取(含二批补录3人)+调剂拟录取(按考生编号前5位剔除)')
    print('emit:', path, n, '行')
    out_json(SCHOOL, {'rep': rep, 'problems': problems,
                      'dropped': {str(k): v for k, v in dropped.items()},
                      'parse': {'fushi': len(fushi), 'lq1': len(lq1), 'lq2': len(lq2), 'tiaoji': len(tj),
                                'bad': {'fushi': bad_f[:50], 'lq1': bad_l1[:50], 'lq2': bad_l2[:50], 'tj': bad_t[:50]}},
                      'agg': {str(k): {kk: vv for kk, vv in v.items() if kk != 'names'}
                              for k, v in agg.items()}})

if __name__ == '__main__':
    main()
