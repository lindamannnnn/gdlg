#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""贵州师范大学 拟录取第一批(JPG贴页) → 下载 + rapidocr → 行级JSON。
输出 原始件/贵州师范大学/luqu_ocr_rows.json  [{img,y,cand,text}]"""
import os, re, sys, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '贵州师范大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
IMG_DIR = os.path.join(RAW, 'luqu_imgs')
os.makedirs(IMG_DIR, exist_ok=True)
OUT = os.path.join(RAW, 'luqu_ocr_rows.json')
HOST = 'https://yjsc.gznu.edu.cn'
CAND = re.compile(r'^\d{15}$')

def download():
    imgs = json.load(open(os.path.join(RAW, '_luqu_imgs.json'), encoding='utf-8'))
    ok = 0
    for i, u in enumerate(imgs):
        fn = os.path.join(IMG_DIR, f'{i:03d}.jpg')
        if os.path.exists(fn):
            ok += 1
            continue
        try:
            d = fetch(HOST + u, referer='https://yjsc.gznu.edu.cn/info/1553/97986.htm')
            open(fn, 'wb').write(d)
            ok += 1
            print('dl', i, len(d), flush=True)
        except Exception as e:
            print('dl FAIL', i, e, flush=True)
    print('downloaded', ok, '/', len(imgs), flush=True)
    return ok

def ocr_all():
    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR(use_cls=False)
    rows = []
    done = set()
    if os.path.exists(OUT):
        rows = json.load(open(OUT, encoding='utf-8'))
        done = {r['img'] for r in rows}
    files = sorted(f for f in os.listdir(IMG_DIR) if f.endswith('.jpg'))
    for fn in files:
        if fn in done:
            continue
        t0 = time.time()
        res, _ = ocr(os.path.join(IMG_DIR, fn))
        if not res:
            print(fn, 'EMPTY', flush=True)
            continue
        boxes = [(b[0][0], b[0][1], t) for b, t, _ in res]
        anchors = [(x, y, t) for x, y, t in boxes if CAND.match(re.sub(r'\D', '', t) if not t.isdigit() else t)]
        n = 0
        for ax, ay, cand in anchors:
            cand = re.sub(r'\D', '', cand)
            if len(cand) != 15:
                continue
            row = sorted([(x, t) for x, y, t in boxes if abs(y - ay) <= 6])
            txt = ' '.join(t for _, t in row)
            rows.append({'img': fn, 'y': ay, 'cand': cand, 'text': txt})
            n += 1
        print(fn, n, 'rows', f'{time.time()-t0:.0f}s', flush=True)
        json.dump(rows, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(rows, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
    print('TOTAL', len(rows), flush=True)

if __name__ == '__main__':
    if download():
        ocr_all()
