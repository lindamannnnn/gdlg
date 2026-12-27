#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""河北师大：解析各学院一志愿复试名单 PDF/xlsx → 统计各专业组复试人数。"""
import sys, os, re, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, parse_xlsx_rows

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '河北师范大学')

CAND = re.compile(r'(1\d{14})')
MODE = re.compile(r'^(全日制|非全日制)$')

FILES = {
    '马克思主义学院': '马克思主义学院_复试安排附件_3505.pdf',
    '法政与公共管理学院': '法政与公共管理学院_复试安排附件_2216.pdf',
    '教育学院': '教育学院_复试安排附件_6131.pdf',
    '职业技术学院、中燃工学院': '职业技术学院中燃工学院_复试安排附件_8595.pdf',
    '体育学院': '体育学院_复试安排附件_6126.pdf',
    '体育学院(专项)': '体育学院_复试安排附件_5163.pdf',
    '文学院': '文学院_复试安排附件_3182.pdf',
    '文学院(立功)': '文学院_复试安排附件_2105.pdf',
    '外国语学院': '外国语学院_复试安排附件_2829.pdf',
    '新闻传播学院': '新闻传播学院_复试安排附件_1487.pdf',
    '美术与设计学院': '美术与设计学院_复试安排附件_4389.pdf',
    '数学科学学院': '数学科学学院_复试安排附件_3312.pdf',
    '物理学院': '物理学院_复试安排附件_4348.pdf',
    '地理科学学院': 'zhxy_复试安排附件_1849.pdf',
    '家政学院': '旅游学院_复试安排附件_1602.pdf',
    '心理学系': '心理学院_复试安排附件_8604.pdf',
}

STOP = {'全日制', '非全日制', '学院名称', '复试专业名称', '研究方向', '学习方式',
        '考生编号', '姓名', '初试总分', '备注', '专业代码', '成绩'}

for college, fn in FILES.items():
    path = os.path.join(RAW, fn)
    toks = []
    for _, ln in pdf_text_lines(path):
        toks.extend([t for t in re.split(r'\s+', ln.strip()) if t])
    n = 0
    majors = {}
    for i, t in enumerate(toks):
        if not CAND.fullmatch(t):
            continue
        n += 1
        # 向前窗口找 学院/专业/学习方式
        win = toks[max(0, i - 6):i]
        mode = ''
        mode_i = -1
        for j in range(len(win) - 1, -1, -1):
            if MODE.match(win[j]):
                mode, mode_i = win[j], j
                break
        major = ''
        if mode_i >= 1:
            major = win[mode_i - 1]
        elif len(win) >= 1:
            major = win[-1]
        majors.setdefault((major, mode), 0)
        majors[(major, mode)] += 1
    print(f'{college} ({fn}): {n} 人')
    for (m, d), c in sorted(majors.items(), key=lambda x: -x[1])[:20]:
        print(f'    {m} | {d} | {c}')
