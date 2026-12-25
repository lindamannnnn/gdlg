# -*- coding: utf-8 -*-
"""
净化 2010-2019 年从 PDF 位图直接提取的大作文配图。

原图问题：
- 灰度/彩色扫描，整幅发灰，白底不是白
- 纸张背面透印（透出英文正文），与本题目无关，属于"跟考试图片无关的信息"
- 部分图边缘带扫描黑边
- 2014 为手机翻拍，带紫偏色 + 透视倾斜

处理链路：
1) 去色偏：按各通道直方图上限做白平衡（消除 2014 的紫偏色）
2) 背景估计：大窗口中值滤波得到纸张亮度分布
3) 背景归一化：按背景亮度拉伸，消除阴影/渐变/纸张灰
4) 三段阈值：高于 white_th 推纯白（顺带吃掉浅灰透印字），低于 black_th 推纯黑
5) 去黑边：裁掉边缘连续的纯黑边框
6) 收白边：只留少量留白

输出覆盖原文件（原文件先备份为 .raw.jpeg）
"""
import os
import shutil
import numpy as np
from PIL import Image, ImageFilter

DIR = os.path.dirname(os.path.abspath(__file__))
FIG = os.path.join(DIR, '作文配图')

# 逐年参数：(white_th 推白阈值, black_th 推黑阈值, 是否去黑边)
# 透印重的（2014 紫偏+透印）要把 white_th 抬高；线条细的（2013）不能抬太高
PARAMS = {
    '2010': (205, 100, True, 10),
    '2011': (210, 95,  True, 10),
    '2012': (222, 88,  True, 16),   # 纸张灰很重，线条细 → 白阈值高、黑阈值低
    '2013': (196, 128, True, 12),   # 本身接近纯黑白，轻处理
    '2014': (218, 105, True, 16),   # 透印重 + 紫偏色
    '2015': (208, 98,  True, 10),   # 偏暗
    '2016': (216, 96,  True, 10),   # 偏灰
    '2017': (214, 96,  True, 10),   # 偏灰
    '2018': (206, 100, True, 10),
    '2019': (202, 108, True, 10),
}


def fix_white_balance(im):
    """按各通道 99.5 分位做白平衡，消除整体色偏。"""
    arr = np.array(im.convert('RGB')).astype(np.float32)
    for c in range(3):
        ch = arr[:, :, c]
        hi = np.percentile(ch, 99.5)
        if hi > 1:
            arr[:, :, c] = np.clip(ch * (245.0 / hi), 0, 255)
    return Image.fromarray(arr.astype(np.uint8))


def clean(im, white_th=205, black_th=120):
    gray = np.array(im.convert('L')).astype(np.int16)
    # 背景估计：大窗口中值滤波
    bg = Image.fromarray(gray.astype(np.uint8)).filter(ImageFilter.MedianFilter(15))
    bga = np.array(bg).astype(np.float32)
    # 背景归一化：原来背景多少亮度，都拉到 235
    out = gray.astype(np.float32) / np.maximum(bga, 1.0) * 235.0
    out = np.clip(out, 0, 255)
    # 三段阈值
    res = np.where(out >= white_th, 255.0,
                   np.where(out <= black_th, 0.0, out))
    return Image.fromarray(res.astype(np.uint8))


def trim_black_border(im, max_ratio=0.06):
    """裁掉边缘连续的纯黑边框（扫描黑边）。"""
    a = np.array(im)
    h, w = a.shape
    lim_v = int(h * max_ratio)
    lim_h = int(w * max_ratio)

    def row_dark(i):
        return (a[i] < 40).mean() > 0.55

    def col_dark(j):
        return (a[:, j] < 40).mean() > 0.55

    top = 0
    while top < lim_v and row_dark(top):
        top += 1
    bot = h - 1
    while bot > h - 1 - lim_v and row_dark(bot):
        bot -= 1
    left = 0
    while left < lim_h and col_dark(left):
        left += 1
    right = w - 1
    while right > w - 1 - lim_h and col_dark(right):
        right -= 1
    if top or bot != h - 1 or left or right != w - 1:
        return im.crop((left, top, right + 1, bot + 1)), (top, bot, left, right)
    return im, None


def trim_tiny_specks(im, min_area=12):
    """去掉细碎的孤立污点（扫描灰点、边缘污渍），保留线条与文字。

    规则：连通域面积 < min_area 的黑色斑块直接涂白。
    """
    from collections import deque
    a = np.array(im)
    h, w = a.shape
    black = a < 128
    seen = np.zeros((h, w), dtype=bool)
    cleaned = a.copy()
    for i in range(h):
        for j in range(w):
            if not black[i, j] or seen[i, j]:
                continue
            # BFS 收集连通域
            q = deque([(i, j)])
            seen[i, j] = True
            pix = []
            while q:
                y, x = q.popleft()
                pix.append((y, x))
                for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    ny, nx = y + dy, x + dx
                    if 0 <= ny < h and 0 <= nx < w and black[ny, nx] and not seen[ny, nx]:
                        seen[ny, nx] = True
                        q.append((ny, nx))
                if len(pix) > min_area * 3:
                    break  # 足够大，不必精确统计
            if len(pix) < min_area:
                for (y, x) in pix:
                    cleaned[y, x] = 255
    return Image.fromarray(cleaned)


def autocrop_white(im, pad=8, th=250):
    a = np.array(im)
    mask = a < th
    if not mask.any():
        return im
    rows = np.where(mask.any(axis=1))[0]
    cols = np.where(mask.any(axis=0))[0]
    y0, y1 = rows[0], rows[-1]
    x0, x1 = cols[0], cols[-1]
    h, w = a.shape
    y0 = max(0, y0 - pad); x0 = max(0, x0 - pad)
    y1 = min(h - 1, y1 + pad); x1 = min(w - 1, x1 + pad)
    return im.crop((x0, y0, x1 + 1, y1 + 1))


def main():
    for y, (wt, bt, trimb, speck) in sorted(PARAMS.items()):
        src = os.path.join(FIG, f'{y}.jpeg')
        if not os.path.exists(src):
            # 可能已经处理过，用备份
            src = os.path.join(FIG, f'{y}.raw.jpeg')
            if not os.path.exists(src):
                print(f'{y}: SKIP (not found)')
                continue
        bak = os.path.join(FIG, f'{y}.raw.jpeg')
        if not os.path.exists(bak):
            shutil.copy2(src, bak)

        im = Image.open(bak)
        before = im.size
        im = fix_white_balance(im)
        im = clean(im, white_th=wt, black_th=bt)
        tr = None
        if trimb:
            im, tr = trim_black_border(im)
        im = trim_tiny_specks(im, min_area=speck)
        im = autocrop_white(im)
        # 灰度图存为 L 模式（体积小，打印也够）
        im = im.convert('L')
        im.save(os.path.join(FIG, f'{y}.jpeg'), quality=92)
        print(f'{y}: {before} -> {im.size}  trim={tr}')


if __name__ == '__main__':
    main()
