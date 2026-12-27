#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内蒙古农业大学（10129）2026 复录比推算适配器 → 迁移 0252。

可用双端来源（其余学院附件均被 VSB download.jsp 验证码拦截或页面为图片/仅单端）：
1) 能源与交通工程学院《2026年硕士研究生一志愿复试成绩公示》PDF（含是否录取列，双端）
2) 外国语学院《2026年硕士研究生复试名单公示》页 3 张图片附件
   （复试名单5人 / 复试成绩4人 / 拟录取4人，人工识图转录，双端）
剔除：王斐（非全日制，名单在列但无复试成绩，按放弃复试不计入）。
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, aggregate, emit_migration, out_json,
                      log_source)

SCHOOL = '内蒙古农业大学'
CODE = '10129'
MIG_NO = 252
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)


def rows_nyjtxy():
    """能源交通一志愿复试成绩 PDF：含是否录取列，一行双端。"""
    out = []
    for _, t in parse_pdf_tables(os.path.join(RAW, '能源交通_一志愿复试成绩.pdf')):
        head = [str(c).replace('\n', '') for c in t[0]]
        if '考生编号' not in head or '是否录取' not in head:
            continue
        i_code, i_major, i_mode = head.index('专业代码'), head.index('专业名称'), head.index('学习方式')
        i_cand, i_name, i_admit = head.index('考生编号'), head.index('姓名'), head.index('是否录取')
        for r in t[1:]:
            cand = (r[i_cand] or '').strip()
            if not cand:
                continue
            base = dict(college='能源与交通工程学院', code=r[i_code].strip(),
                        major=r[i_major].strip(), direction=r[i_mode].strip(),
                        cand=cand, name=(r[i_name] or '').strip())
            out.append(dict(base, kind='复试'))
            if '是' in (r[i_admit] or ''):
                out.append(dict(base, kind='录取'))
    return out


def rows_wy():
    """外国语学院图片附件人工转录（原始件 wy_*.jpg，3 图：名单/成绩/拟录取）。"""
    # (姓名, 考生编号, 学习方式, 是否参加复试[有成绩], 是否拟录取)
    data = [
        ('刘蕊',   '101296213003414', '全日制',   True, True),
        ('牟文琪', '101296213003411', '全日制',   True, True),
        ('杜欣颖', '101296213003412', '全日制',   True, True),
        ('郭瑞',   '101296213003420', '非全日制', True, True),
        ('王斐',   '101296213003417', '非全日制', False, False),  # 名单在列无成绩→放弃
    ]
    out = []
    for name, cand, mode, attended, admitted in data:
        base = dict(college='外国语学院', code='055101', major='英语笔译',
                    direction=mode, cand=cand, name=name)
        if attended:
            out.append(dict(base, kind='复试'))
        if admitted:
            out.append(dict(base, kind='录取'))
    return out


def main():
    all_rows = rows_nyjtxy() + rows_wy()
    agg = aggregate(all_rows, CODE)
    problems = []
    for key, a in sorted(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if tongkao > a['fushi']:
            problems.append(f'{key}: 统考录取{tongkao}>复试{a["fushi"]} → 剔除')
            del agg[key]
    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    ttj = sum(a['luqu_tiaoji'] for a in agg.values())
    print(f'合计: 复试{tf} 拟录取{tl}(调剂{ttj}) 组数{len(agg)}')
    scope_extra = ('仅能源与交通工程学院(一志愿复试成绩公示PDF双端)与外国语学院(图片附件人工转录双端)'
                   '共2个学院可得→重度partial；校级拟录取PDF仅通知壳(名单在死附件)；'
                   '农学院/理学院/园艺与植保/经管等仅单端或附件被VSB验证码拦截；'
                   '人文/马克思学院双端附件download.jsp验证码拦截(3829字节错误页)；'
                   '外国语非全王斐名单在列无复试成绩按放弃复试剔除；调剂按考生编号前5位识别')
    source_meta = dict(
        site='imau.edu.cn各学院网站',
        label='内蒙古农业大学2026年硕士复试成绩/拟录取公示(能源交通+外国语双端)',
        article_url='https://nyjtxy.imau.edu.cn/__local/D/BC/27/1DF86A1AA96A47FA3706FB4A4B3_9212DD3E_157B6.pdf',
        title='能源与交通工程学院2026年硕士研究生一志愿复试成绩公示;外国语学院2026年硕士研究生复试名单公示',
        file=f'复录比管线/原始件/{SCHOOL}/')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO,
                             scope_extra=scope_extra)
    print('migration:', path, n, 'rows')
    out_json(SCHOOL, dict(problems=problems,
                          total=dict(fushi=tf, luqu=tl, tiaoji=ttj, groups=len(agg)), rows=n))
    log_source(SCHOOL, ['[custom] 能源交通一志愿复试成绩PDF双端;外国语图片附件双端→partial',
                        'https://nyjtxy.imau.edu.cn/__local/D/BC/27/1DF86A1AA96A47FA3706FB4A4B3_9212DD3E_157B6.pdf',
                        'https://wy.imau.edu.cn/info/1051/21412.htm'])
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
