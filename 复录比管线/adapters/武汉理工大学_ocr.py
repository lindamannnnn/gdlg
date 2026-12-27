#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""武汉理工大学 全校拟录取扫描PDF → OCR → 行级JSON。
120dpi 渲染 + rapidocr，编号锚点聚合行文本。输出 原始件/武汉理工大学/ocr_rows.json"""
import os, re, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf
from rapidocr_onnxruntime import RapidOCR

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '武汉理工大学')
PDF = os.path.join(RAW, '拟录取名单_P020260430.pdf')
OUT = os.path.join(RAW, 'ocr_rows.json')
TMP = os.path.join(RAW, '_ocr_tmp')
os.makedirs(TMP, exist_ok=True)

CAND = re.compile(r'^10497\d{10}$')

def main():
    ocr = RapidOCR(use_cls=False)
    doc = pymupdf.open(PDF)
    all_rows = []
    done_pages = set()
    if os.path.exists(OUT):
        all_rows = json.load(open(OUT, encoding='utf-8'))
        done_pages = {r['page'] for r in all_rows}
    for pno in range(doc.page_count):
        if pno in done_pages:
            continue
        t0 = time.time()
        pix = doc[pno].get_pixmap(dpi=120)
        fn = os.path.join(TMP, f'p{pno:03d}.png')
        pix.save(fn)
        res, _ = ocr(fn)
        os.remove(fn)
        if not res:
            print(f'p{pno}: EMPTY')
            continue
        boxes = [(b[0][0], b[0][1], t) for b, t, _ in res]
        # 编号锚点聚合：每个编号取 y±5 窗口内所有文本按 x 排序
        anchors = [(x, y, t) for x, y, t in boxes if CAND.match(t)]
        n = 0
        for ax, ay, cand in anchors:
            row = sorted([(x, t) for x, y, t in boxes if abs(y - ay) <= 5])
            txt = ' '.join(t for _, t in row)
            all_rows.append({'page': pno, 'y': ay, 'cand': cand, 'text': txt})
            n += 1
        print(f'p{pno}: {n} rows, {time.time()-t0:.0f}s', flush=True)
        if pno % 5 == 4:
            json.dump(all_rows, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(all_rows, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    print('TOTAL rows', len(all_rows))

if __name__ == '__main__':
    main()
