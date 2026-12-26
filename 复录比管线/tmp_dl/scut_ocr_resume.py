# -*- coding: utf-8 -*-
"""scut_ocr.py 断点续跑：读取已有 jsonl 确定已完成页，从下一页 append。"""
import pymupdf, time, json, os
from rapidocr_onnxruntime import RapidOCR
from PIL import Image
import numpy as np

os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/..')
OUT = 'tmp_dl/scut_ocr.jsonl'
done = set()
if os.path.exists(OUT):
    with open(OUT, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line:
                done.add(json.loads(line)['page'])
doc = pymupdf.open('原始件/华南理工大学/luqu_2026.pdf')
start = 0
while start in done:
    start += 1
print(f'resume from page {start}, total {doc.page_count}', flush=True)
if start >= doc.page_count:
    print('already complete')
    raise SystemExit(0)
ocr = RapidOCR()
out = open(OUT, 'a', encoding='utf-8')
t0 = time.time()
for pno in range(start, doc.page_count):
    pix = doc[pno].get_pixmap(dpi=150)
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    res, el = ocr(np.array(im))
    items = [[round(float(b[0][0]),1), round(float(b[0][1]),1), t, float(c)] for b, t, c in (res or [])]
    out.write(json.dumps({'page': pno, 'items': items}, ensure_ascii=False) + '\n')
    out.flush()
    if pno % 10 == 0:
        print(f'page {pno} elapsed {time.time()-t0:.0f}s', flush=True)
print('DONE', time.time()-t0, flush=True)
