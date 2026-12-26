# -*- coding: utf-8 -*-
"""复旦全校拟录取名单 nilu_b.pdf：按 y 坐标重组表格行，避免少数民族长名拆行"""
import pymupdf, re, collections, json

doc = pymupdf.open('nilu_b.pdf')
CAND = re.compile(r'^\d{5}$')
NUMF = re.compile(r'^\d+(\.\d+)?$')
HEADER = {'考生编号后五位', '考生姓名', '拟录取院系', '初试总成绩复试成绩', '总成绩', '备注',
          '初试总成绩', '复试成绩'}

rows = []
for page in doc:
    words = page.get_text('words')  # x0,y0,x1,y1,word,block,line,word_no
    # 按 y0 聚类
    lines = {}
    for x0, y0, x1, y1, w, *_ in words:
        key = round(y0 / 3)
        lines.setdefault(key, []).append((x0, w))
    for key in sorted(lines):
        ws = sorted(lines[key])
        cells = [w for _, w in ws]
        text = ''.join(cells)
        if any(h in text for h in ('考生编号后', '拟录取院系', '名单公示')) and not CAND.match(cells[0]):
            continue
        if CAND.match(cells[0]):
            rows.append(cells)

parsed = []
for cells in rows:
    # cells: 编号 姓名 院系 初试 复试 总成绩 [备注...]
    tail = cells[1:]
    nums = [i for i, c in enumerate(tail) if NUMF.match(c)]
    # 成绩是连续三个数字
    grads = None
    for k in range(len(nums) - 2):
        a, b, c = nums[k], nums[k+1], nums[k+2]
        if a == b - 1 == c - 2:
            grads = (a, b, c)
            break
    if grads is None:
        print('FAIL', cells)
        continue
    a, b, c = grads
    name = ''.join(tail[:a])
    # 院系在姓名后、成绩前——但姓名与院系间无数字分界；假设院系是尾部连续中文字段
    # 结构: [姓名碎片..., 院系碎片..., 初试, 复试, 总成绩, 备注...]
    # 姓名含 * 号
    star = [i for i in range(a) if '*' in tail[i]]
    if star:
        name_end = star[-1] + 1
    else:
        name_end = 1
    name = ''.join(tail[:name_end])
    college = ''.join(tail[name_end:a])
    remark = ''.join(tail[c+1:])
    parsed.append([cells[0], name, college, tail[a], tail[b], tail[c], remark])

print('rows:', len(parsed))
colleges = collections.Counter(r[2] for r in parsed)
print('院系数:', len(colleges))
bad = {c: k for c, k in colleges.items() if k <= 2 and len(c) < 4}
print('可疑院系:', bad)
for c, k in colleges.most_common(70):
    print(c, k)
bz = collections.Counter(r[6] for r in parsed if r[6])
print('备注分布:', bz.most_common(20))
json.dump(parsed, open('nilu_rows.json', 'w', encoding='utf-8'), ensure_ascii=False)
