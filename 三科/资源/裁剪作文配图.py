# -*- coding: utf-8 -*-
"""精确裁剪扫描版 PDF 中的作文配图（含去噪、白底净化、避开广告水印）

对每个年份指定「页号 + 裁剪框（按页面比例 0-1）」，从高分辨率渲染页裁出图片，
再做图像净化：提亮背景、去掉扫描噪点与纸张灰底，只保留线稿。
"""
import os
import pymupdf
from PIL import Image, ImageOps, ImageFilter
import numpy as np

BASE = r'C:\Users\kass\Desktop\02.英语一历年真题'
OUT = r'G:\会计考研工作台交付包\考研工作台\三科\资源\作文配图'
os.makedirs(OUT, exist_ok=True)

# (年份, PDF相对路径, 页索引, 左, 上, 右, 下)  比例坐标 0-1
JOBS = [
    ('2022', r'普通版本\真题集（纯真题可直接打印）英语一\2022考研英语一真题.pdf', 15, 0.20, 0.03, 0.85, 0.34),
    ('2024', r'普通版本\2024考研英语（一）真题.pdf', 14, 0.02, 0.328, 0.93, 0.69),
    ('2025', r'2025考研英语一真题.pdf', 20, 0.08, 0.34, 0.92, 0.60),
]


def clean(img, white_thresh=195, black_thresh=120):
    """扫描件净化：三段式拉伸，背景推白、线条保黑，去噪点"""
    g = img.convert('L')
    a = np.array(g).astype(np.int16)
    # 背景估计：大窗口中值
    bg = Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.MedianFilter(15))
    bga = np.array(bg).astype(np.int16)
    # 用背景做归一化，消除阴影和纸张灰
    out = a.astype(np.float32) / np.maximum(bga.astype(np.float32), 1) * 235.0
    out = np.clip(out, 0, 255)
    # 三段落映射：>=white_thresh 推纯白，<=black_thresh 推纯黑
    res = np.where(out >= white_thresh, 255, np.where(out <= black_thresh, 0, out))
    return Image.fromarray(res.astype(np.uint8))


def autocrop_white(img, pad=6):
    """裁掉四周纯白边"""
    a = np.array(img.convert('L'))
    mask = a < 245
    if not mask.any():
        return img
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    y0, y1 = rows[0], rows[-1]
    x0, x1 = cols[0], cols[-1]
    y0 = max(0, y0 - pad); x0 = max(0, x0 - pad)
    y1 = min(a.shape[0] - 1, y1 + pad); x1 = min(a.shape[1] - 1, x1 + pad)
    return img.crop((x0, y0, x1 + 1, y1 + 1))


def run():
    dpi = 300
    for year, rel, pi, l, t, r, b in JOBS:
        path = os.path.join(BASE, rel)
        doc = pymupdf.open(path)
        page = doc[pi]
        rect = page.rect
        clip = pymupdf.Rect(rect.x0 + l * rect.width, rect.y0 + t * rect.height,
                            rect.x0 + r * rect.width, rect.y0 + b * rect.height)
        pix = page.get_pixmap(dpi=dpi, clip=clip)
        tmp = os.path.join(OUT, '_raw_%s.png' % year)
        pix.save(tmp)
        img = Image.open(tmp)
        img = clean(img)
        img = autocrop_white(img)
        final = os.path.join(OUT, '%s.png' % year)
        img.save(final)
        os.remove(tmp)
        doc.close()
        print('%s -> %s  %dx%d' % (year, os.path.basename(final), img.width, img.height))


if __name__ == '__main__':
    run()
