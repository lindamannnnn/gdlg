# -*- coding: utf-8 -*-
"""对OCR整行丢失的8名一志愿录取考生, 高dpi重OCR定位页补核
用法: python adapters/_bhu_ocr_pages.py
输出: 原始件/渤海大学/ocr_recover.json  {考生编号: bool}
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fitz
from rapidocr_onnxruntime import RapidOCR

RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', '渤海大学')
PDF = os.path.join(RAW, '一志愿复试成绩.pdf')
MISS = {
    '101676000001193': '冯思宇', '101676000000863': '刘玉莹',
    '101676000001202': '刘晴',   '101676000000730': '韩润泽',
    '101676000000794': '张佳雨', '101676000001220': '闫默涵',
    '101676000001221': '杨爽',   '101676000002862': '于佳旭',
}

rows = json.load(open(os.path.join(RAW, 'ocr_rows.json'), encoding='utf-8'))
rows = sorted(rows, key=lambda r: r['cand'])
cands = [r['cand'] for r in rows]

def locate_page(cand):
    # 编号有序: 取小于cand的最大编号所在页, 及其后页, 两页都搜
    import bisect
    i = bisect.bisect_left(cands, cand)
    pages = set()
    for j in (i - 1, i):
        if 0 <= j < len(rows):
            pages.add(rows[j]['page'])
    return sorted(pages)

pages_needed = {}
for cand in MISS:
    for p in locate_page(cand):
        pages_needed.setdefault(p, []).append(cand)
print('需重OCR页:', sorted(pages_needed))

ocr = RapidOCR()
doc = fitz.open(PDF)
found = {}
for p, targets in sorted(pages_needed.items()):
    page = doc[p]
    pix = page.get_pixmap(matrix=fitz.Matrix(300 / 72, 300 / 72))
    img_path = os.path.join(RAW, f'_re_p{p}.png')
    pix.save(img_path)
    res, _ = ocr(img_path)
    text = '\n'.join(x[1] for x in (res or []))
    for cand in targets:
        name = MISS[cand]
        hit = cand in text.replace(' ', '') or name in text.replace(' ', '')
        if hit:
            found[cand] = True
            print(f'page {p}: FOUND {cand} {name}')
        else:
            print(f'page {p}: miss {cand} {name}')
    os.remove(img_path)
for cand in MISS:
    found.setdefault(cand, False)
json.dump(found, open(os.path.join(RAW, 'ocr_recover.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print('recover:', found)
