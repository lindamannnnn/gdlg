#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析华东师大2026官方报录PDF(扫描文字版,OCR噪声) -> baolu.json
行锚点=学科区(x 150-250)含中文学科名的行带; 数字列 x>390(实考/录取/比值/国家线/学校线),
数字允许在锚点带±8pt内; '金日制'→全日制; 院系代码粘连OCR噪声只用院系名。"""
import fitz, re, json

doc = fitz.open('baolu_2026.pdf')
rows = []
for p in doc:
    ws = p.get_text('words')
    bands = {}
    for w in ws:
        bands.setdefault(round(w[1] / 3), []).append(w)
    ks = sorted(bands)
    # 锚点: 学科名(x 190-290, 纯中文>=2字)
    anchors = []
    for k in ks:
        line = sorted(bands[k], key=lambda w: w[0])
        name = ''.join(w[4] for w in line if 190 <= w[0] < 292)
        name = re.sub(r'[^一-鿿（）()·]', '', name)
        if len(name) >= 2 and '华东师范' not in name:
            anchors.append((k, line, name))
    for k, line, name in anchors:
        y = k * 3
        # 收集 y±8 内的数字词(x>385)
        nums = []
        for kk in range(k - 3, k + 4):
            for w in bands.get(kk, []):
                if w[0] > 385:
                    t = w[4].replace('I', '1').replace('l', '1').replace('O', '0').replace('o', '0').replace('。', '0')
                    nums.append((round(w[0]), t))
        nums.sort()
        # 院系(x<150)、代码(x 145-192)、学位类型(x 285-345)、学习方式(x 340-390)
        def zone(x0, x1, rng=range(k - 1, k + 2)):
            return ''.join(w[4] for kk in rng for w in bands.get(kk, []) if x0 <= w[0] < x1)
        college = re.sub(r'[^一-鿿（）()〈〉]', '', zone(40, 150))
        code_raw = zone(145, 192)
        code = re.sub(r'\D', '', code_raw)
        dtype = zone(285, 340)
        dtype = '学术学位' if '学术' in dtype else ('专业学位' if '专业' in dtype else dtype)
        form = zone(340, 388)
        form = '非全日制' if '非' in form else ('全日制' if ('全' in form or '金' in form) else form)
        rows.append({'college': college, 'code': code, 'major': name, 'dtype': dtype,
                     'form': form, 'nums': nums, 'page': p.number})

def num_at(nums, x0, x1):
    s = ''.join(t for x, t in nums if x0 <= x < x1)
    s = re.sub(r'[^\d.]', '', s)
    return s

out = []
bad = []
for r in rows:
    shikao = num_at(r['nums'], 388, 428)
    luqu = num_at(r['nums'], 428, 465)
    if not re.fullmatch(r'\d{1,4}', shikao) or not re.fullmatch(r'\d{1,4}', luqu):
        bad.append(r); continue
    r['shikao'] = int(shikao); r['luqu'] = int(luqu)
    del r['nums']
    out.append(r)

json.dump(out, open('baolu.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('rows:', len(out), 'bad:', len(bad))
for r in out:
    if len(r['code']) != 6:
        print('BADCODE:', r)
for r in bad:
    print('BADNUM:', r['college'], r['code'], r['major'], r['nums'])
print('实考合计:', sum(r['shikao'] for r in out), '录取合计:', sum(r['luqu'] for r in out))
