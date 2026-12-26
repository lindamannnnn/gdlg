# -*- coding: utf-8 -*-
import pymupdf, time, json, os, sys
from rapidocr_onnxruntime import RapidOCR
from PIL import Image
import numpy as np
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/..')
doc = pymupdf.open('原始件/华南理工大学/luqu_2026.pdf')
ocr = RapidOCR()
out = open('tmp_dl/scut_ocr.jsonl', 'w', encoding='utf-8')
t0 = time.time()
for pno in range(doc.page_count):
    pix = doc[pno].get_pixmap(dpi=150)
    im = Image.frombytes('RGB', (pix.width, pix.height), pix.samples)
    res, el = ocr(np.array(im))
    items = [[round(float(b[0][0]),1), round(float(b[0][1]),1), t, float(c)] for b, t, c in (res or [])]
    out.write(json.dumps({'page': pno, 'items': items}, ensure_ascii=False) + '\n')
    out.flush()
    if pno % 10 == 0:
        print(f'page {pno} elapsed {time.time()-t0:.0f}s', flush=True)
print('DONE', time.time()-t0)
