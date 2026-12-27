#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""哈尔滨师范大学(10231) 2026 复录比：校级 一志愿复试名单(复试工作通知附件2) + 拟录取总名单，文字流锚点解析。
拟录取行: [序号, 姓名?, 'cand 身份证后6位'(或姓名并入此行), 学院, 专业, 初试, 复试, 总成绩, 学习方式, 备注]
复试行:   [学院, 专业名, 专业代码6d, 姓名, cand, 5科分数, 学习方式, 备注?]
迁移号硬编码 0324。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, aggregate, verify, emit_migration, out_json

SCHOOL, CODE, MIG = '哈尔滨师范大学', '10231', 324
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)

def parse_luqu(path, known_colleges=()):
    lines = pdf_text_lines(path)
    # 第一遍：收集记录与干净学院名
    recs, wrong_year = [], []
    clean = set(known_colleges)
    for i, (p, ln) in enumerate(lines):
        m = re.search(r'([\u4e00-\u9fff·]{0,20})(\d{15})\s*[0-9A-Z]{6}', ln)
        if not m:
            continue
        lead, cand = m.group(1), m.group(2)
        if cand[5] != '6':
            wrong_year.append(cand); continue
        name = lead
        if not name and i >= 1 and not re.fullmatch(r'\d+', lines[i-1][1]):
            name = lines[i-1][1]
        college = lines[i+1][1] if i+1 < len(lines) else ''
        major = lines[i+2][1] if i+2 < len(lines) else ''
        if college and not re.search(r'\d', college) and major and not re.fullmatch(r'[\d.]+', major):
            clean.add(college)
        recs.append((cand, name, college, major))
    # 第二遍：学院+专业合并行按已知学院名最长前缀拆分
    rows, bad = [], []
    known = sorted(clean, key=len, reverse=True)
    for cand, name, college, major in recs:
        if (not college or re.search(r'\d', college)) or (not major or re.fullmatch(r'[\d.]+', major)):
            hit = next((c for c in known if college.startswith(c) and len(college) > len(c)), None)
            if hit:
                college, major = hit, college[len(hit):]
            else:   # 学院名末字被换行截断（如 …重点实验|室）
                hit = next((c for c in known if len(c) > 3 and college.startswith(c[:-1])
                            and len(college) >= len(c)), None)
                if hit:
                    college, major = hit, college[len(hit)-1:]
                else:
                    bad.append((cand, f'college={college} major={major}')); continue
        rows.append(dict(kind='录取', cand=cand, name=name, college=college,
                         code='', major=major, direction=''))
    return rows, bad, wrong_year

def parse_fushi(path):
    lines = pdf_text_lines(path)
    rows, bad, wrong_year = [], [], []
    for i, (p, ln) in enumerate(lines):
        if not re.fullmatch(r'\d{15}', ln):
            continue
        cand = ln
        if cand[5] != '6':
            wrong_year.append(cand); continue
        try:
            name = lines[i-1][1]
            code6 = lines[i-2][1]
            major = lines[i-3][1]
            college = lines[i-4][1]
            if len(college) <= 2 and college.endswith(('室', '院', '部', '所')) and i >= 5:
                college = lines[i-5][1] + college        # 学院名跨行断裂合并
            assert re.fullmatch(r'[0-9A-Z]{6}', code6), f'code6={code6}'
            assert re.fullmatch(r'[\u4e00-\u9fff·]{2,4}', name), f'name={name}'
            assert not re.search(r'\d', college), f'college={college}'
            assert not re.fullmatch(r'[\d.]+', major), f'major={major}'
            rows.append(dict(kind='复试', cand=cand, name=name, college=college,
                             code=code6, major=major, direction=''))
        except (IndexError, AssertionError) as e:
            bad.append((cand, str(e)))
    return rows, bad, wrong_year

def main():
    fushi, bad_f, wy1 = parse_fushi(os.path.join(RAW, '一志愿复试工作通知_02.pdf'))
    luqu, bad_l, wy2 = parse_luqu(os.path.join(RAW, '拟录取总名单_01.pdf'),
                                  known_colleges={r['college'] for r in fushi})
    for r in fushi:
        r['code'] = ''          # 录取端名单无专业代码列，两端统一按(学院,专业)聚合
    print(f'复试 {len(fushi)} bad={len(bad_f)}; 拟录取 {len(luqu)} bad={len(bad_l)}')
    if bad_f[:8]: print('bad_fushi样本:', bad_f[:8])
    if bad_l[:8]: print('bad_luqu样本:', bad_l[:8])
    wy = wy1 + wy2
    if wy: print('届次不符(弃用):', wy[:10])
    rows = fushi + luqu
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
    meta = dict(site='哈尔滨师范大学研究生学院', label='2026硕士一志愿复试名单+拟录取总名单公示',
                article_url='http://yjsxy.hrbnu.edu.cn/info/1045/26520.htm;http://yjsxy.hrbnu.edu.cn/info/1045/26930.htm',
                title='哈尔滨师范大学2026年硕士研究生一志愿复试名单/拟录取总名单公示',
                file='原始件/哈尔滨师范大学/一志愿复试工作通知_02.pdf;原始件/哈尔滨师范大学/拟录取总名单_01.pdf')
    path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG,
                             scope_extra='复试端=一志愿复试名单(附件2,1901人)；录取端=拟录取总名单(2075人,含调剂,按考生编号前5位剔除)；名单无研究方向列,按(学院,专业)聚合')
    print('emit:', path, n, '行')
    out_json(SCHOOL, {'rep': rep, 'problems': problems,
                      'dropped': {str(k): v for k, v in dropped.items()},
                      'parse': {'fushi': len(fushi), 'luqu': len(luqu),
                                'bad_fushi': bad_f[:50], 'bad_luqu': bad_l[:50], 'wrong_year': wy[:20]},
                      'agg': {str(k): {kk: vv for kk, vv in v.items() if kk != 'names'}
                              for k, v in agg.items()}})

if __name__ == '__main__':
    main()
