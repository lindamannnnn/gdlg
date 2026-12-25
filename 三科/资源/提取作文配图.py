# -*- coding: utf-8 -*-
"""从历年真题 PDF 中批量提取 Part B 大作文配图

定位逻辑（不依赖年份页眉，逐篇扫描更稳）：
1. 在指定页范围内找含 "Write an essay ... based on the following" 的文本块 → 即为 Directions 块
2. 该块下方（y0 > directions.y1）且面积最大的图像对象 = 作文配图
   （页脚公众号横幅在页面最下方、且宽高比极扁，用面积+宽高比过滤）
3. 找不到文本层时（2026 这种编码损坏的 PDF），退回「页面下半部最大图像」策略
"""
import os
import pymupdf

BASE = r'C:\Users\kass\Desktop\02.英语一历年真题'
OUT = r'G:\会计考研工作台交付包\考研工作台\三科\资源\作文配图'
os.makedirs(OUT, exist_ok=True)

# 每年：文件相对路径 + 起始页(0-based) + 结束页(不含)
SOURCES = [
    ('2010', r'普通版本\真题集（纯真题可直接打印）英语一\2005—2016年历年考研英语真题集.pdf', 48, 56),
    ('2011', r'普通版本\真题集（纯真题可直接打印）英语一\2005—2016年历年考研英语真题集.pdf', 40, 48),
    ('2012', r'普通版本\真题集（纯真题可直接打印）英语一\2005—2016年历年考研英语真题集.pdf', 32, 40),
    ('2013', r'普通版本\真题集（纯真题可直接打印）英语一\2005—2016年历年考研英语真题集.pdf', 24, 32),
    ('2014', r'普通版本\真题集（纯真题可直接打印）英语一\2005—2016年历年考研英语真题集.pdf', 17, 24),
    ('2015', r'普通版本\真题集（纯真题可直接打印）英语一\2005—2016年历年考研英语真题集.pdf', 9, 17),
    ('2016', r'普通版本\真题集（纯真题可直接打印）英语一\2005—2016年历年考研英语真题集.pdf', 0, 9),
    ('2017', r'普通版本\真题集（纯真题可直接打印）英语一\2017考研英语（一)真题.pdf', 0, 99),
    ('2018', r'普通版本\真题集（纯真题可直接打印）英语一\2018考研英语（一)真题.pdf', 0, 99),
    ('2019', r'普通版本\真题集（纯真题可直接打印）英语一\2019考研英语（一)真题.pdf', 0, 99),
    ('2020', r'普通版本\真题集（纯真题可直接打印）英语一\2020考研英语（一)真题.pdf', 0, 99),
    ('2021', r'普通版本\真题集（纯真题可直接打印）英语一\2021年考研英语（一）真题.pdf', 0, 99),
    ('2022', r'普通版本\真题集（纯真题可直接打印）英语一\2022考研英语一真题.pdf', 0, 99),
    ('2023', r'普通版本\真题集（纯真题可直接打印）英语一\2023年考研英语一真题.pdf', 0, 99),
    ('2024', r'普通版本\2024考研英语（一）真题.pdf', 0, 99),
    ('2025', r'2025考研英语一真题.pdf', 0, 99),
    ('2026', r'2026考研英语一真题及参考答案.pdf', 0, 99),
]

KEY_PAT = ('based on the following', 'based on the picture', 'based on the pictures',
           'based on the table', 'based on the charts', 'based on the chart',
           'based on the drawing')


def is_banner(rect, page_w):
    """页脚公众号横幅：很扁 + 贴页底"""
    w = rect.width
    h = rect.height
    if h <= 0:
        return True
    ratio = w / h
    bottom_zone = rect.y1 > page_page_h * 0.85 if False else rect.y1 > page_page_h * 0.85
    return ratio > 4.5 and bottom_zone


def find_figure(page, doc):
    """在页面里找作文配图，返回 (xref, rect) 或 (None, None)"""
    blocks = page.get_text('blocks')
    anchor_y = None
    anchor_x = None
    for b in blocks:
        txt = (b[4] or '').lower().replace('\n', ' ')
        if any(k in txt for k in KEY_PAT):
            anchor_y = b[1]      # 该块顶部
            anchor_x = b[0]
            break

    imgs = []
    for img in page.get_images(full=True):
        xref = img[0]
        try:
            rects = page.get_image_rects(xref)
        except Exception:
            continue
        for r in rects:
            if is_banner(r, page.rect.width):
                continue
            imgs.append((xref, r))

    if not imgs:
        return None, None

    if anchor_y is not None:
        cand = [(x, r) for x, r in imgs if r.y0 >= anchor_y - 5]
        if cand:
            # 取面积最大的（正文图通常最大，忽略零星小图标）
            cand.sort(key=lambda t: t[1].width * t[1].height, reverse=True)
            return cand[0]
    # 兜底：页面上下半部的最大图
    cand = [(x, r) for x, r in imgs if r.y0 > page.rect.height * 0.25]
    if cand:
        cand.sort(key=lambda t: t[1].width * t[1].height, reverse=True)
        return cand[0]
    return None, None


page_page_h = 842.0  # 由主循环更新

def run():
    global page_page_h
    report = []
    current_path = None
    doc = None
    for year, rel, p0, p1 in SOURCES:
        path = os.path.join(BASE, rel)
        if not os.path.exists(path):
            report.append((year, 'MISSING_FILE', ''))
            continue
        if path != current_path:
            if doc:
                doc.close()
            doc = pymupdf.open(path)
            current_path = path
        end = min(p1, doc.page_count)
        found = None
        for pi in range(p0, end):
            page = doc[pi]
            page_page_h = page.rect.height
            xref, rect = find_figure(page, doc)
            if xref:
                found = (pi, xref, rect)
                break
        if not found:
            report.append((year, 'NOT_FOUND', ''))
            continue
        pi, xref, rect = found
        info = doc.extract_image(xref)
        ext = info['ext']
        outfile = os.path.join(OUT, '%s.%s' % (year, ext))
        with open(outfile, 'wb') as f:
            f.write(info['image'])
        report.append((year, 'OK', 'p%d %dx%d %s' % (pi + 1, info['width'], info['height'], ext)))
    if doc:
        doc.close()
    print('%-6s %-12s %s' % ('年份', '状态', '详情'))
    for y, s, d in report:
        print('%-6s %-12s %s' % (y, s, d))


if __name__ == '__main__':
    run()
