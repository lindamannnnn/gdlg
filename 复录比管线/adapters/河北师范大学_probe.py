#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""河北师大 probe：抓各学院复试工作安排页，下载其中 PDF 附件并判断是否名单。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

PAGES = {
    '马克思主义学院': 'https://mayuan.hebtu.edu.cn/a/2026/03/28/C34FF44375B64FF9B44B368E93B5A6B3.html',
    '法政与公共管理学院': 'https://fzyggxy.hebtu.edu.cn/a/2026/03/29/2F3A0A3C1772461EA7248D346E55145B.html',
    '商学院': 'https://sxy.hebtu.edu.cn/a/2026/03/28/C96FFE6A0A7E439CB4EF39141F9F0D3F.html',
    '教育学院': 'https://jyxy.hebtu.edu.cn/a/2026/03/28/12DB9FB40FAC472E89874EEE322678BA.html',
    '职业技术学院中燃工学院': 'https://zjxy.hebtu.edu.cn/a/2026/03/29/B363C9A2D001464EB1BC9D86F8574D27.html',
    '体育学院': 'https://tyxy.hebtu.edu.cn/dynamic/content.jsp?id=61c09711b94a4837a4b760ecd047a5f6',
    '文学院': 'https://wxy.hebtu.edu.cn/a/2026/03/28/53B1B82FF3574DC1B7B7BD4E04B78E40.html',
    '外国语学院': 'https://wyxy.hebtu.edu.cn/a/2026/03/28/565BA285CA8B405FADB807374170E00B.html',
    '新闻传播学院': 'https://xwcbxy.hebtu.edu.cn/a/2026/03/28/3236734DB3BA4AA9B01975F93FEB01E0.html',
    '音乐学院': 'https://music.hebtu.edu.cn/a/2026/03/29/E14072A88C724407BF0DCD6149E529AD.html',
    '美术与设计学院': 'https://msxy.hebtu.edu.cn/a/2026/03/28/9C0ADEB3FEE045E5BE0ADBA6EB5E4BF5.html',
    '历史文化学院': 'https://lswhxy.hebtu.edu.cn/a/2026/03/28/FB0EAC4E7AD44D8CB7441EAA104FB12F.html',
    '数学科学学院': 'https://sxxy.hebtu.edu.cn/a/2026/03/28/E8AF922122664D99A6597A3A1115E771.html',
    '物理学院': 'https://phys.hebtu.edu.cn/a/2026/03/28/19ADAF79E7E741DFB2DDE71A48AA2242.html',
    '化学与材料科学学院': 'https://huaxue.hebtu.edu.cn/a/2026/03/28/D600ADD85EF84F6491DE6D1152678023.html',
    'zhxy': 'https://zhxy.hebtu.edu.cn/a/2026/03/28/344D9E7BA09E43C5928630FE4DE4A08E.html',
    '生命科学学院': 'https://cls.hebtu.edu.cn/a/2026/03/28/4D2225ACEEF04C22982335E5060A294C.html',
    '计算机与网络空间安全学院': 'https://it.hebtu.edu.cn/dynamic/content.jsp?id=e9b880ce25fb441794bbf5271080c28b',
    '旅游学院': 'https://lyxy.hebtu.edu.cn/a/2026/03/28/E56E5FD78F66482CB6AB53C1C031A4AB.html',
    'xbpjd': 'https://xbpjd.hebtu.edu.cn/a/2026/03/27/D227273D5E624C7E9975601A46DAC8C9.html',
    '教师教育学院': 'https://jsjyxy.hebtu.edu.cn/a/2026/03/28/BBB204FAC30D4805AF5A1F1CEBF1C6DE.html',
    '心理学院': 'https://psych.hebtu.edu.cn/a/2026/03/28/4E1EAE323569487AA47B3CD4DC25B5C1.html',
}

for cname, url in PAGES.items():
    try:
        h = fetch(url, retries=0).decode('utf-8', 'ignore')
    except Exception as e:
        print(f'{cname}: PAGE ERR {e}')
        continue
    title = re.search(r'<title>([^<]+)</title>', h)
    atts = re.findall(r'href="([^"]*(?:download\.jsp\?id=[a-f0-9]+|\.pdf|\.xlsx?)[^"]*)"[^>]*>([\s\S]*?)</a>', h, re.I)
    print(f'--- {cname} | {title.group(1).strip()[:40] if title else ""}')
    for u, t in atts:
        t = re.sub(r'<[^>]+>|\s+', ' ', t).strip()
        if u.startswith('/'):
            base = re.match(r'(https?://[^/]+)', url).group(1)
            u = base + u
        # 下载嗅探
        try:
            d = fetch(u, referer=url, retries=0)
            kind = 'PDF' if d[:4] == b'%PDF' else ('XLSX' if d[:2] == b'PK' else 'OTHER')
            fn = f'{cname}_复试安排附件_{abs(hash(u)) % 10000:04d}' + ('.pdf' if kind == 'PDF' else '.xlsx' if kind == 'XLSX' else '.bin')
            if kind in ('PDF', 'XLSX'):
                save_raw('河北师范大学', fn, d)
            import re as _re
            n15 = len(_re.findall(rb'1\d{14}', d)) if kind == 'PDF' else -1
            print(f'   {kind} {len(d)}B cand15={n15} {fn if kind in ("PDF","XLSX") else ""} | {t[:30]}')
        except Exception as e:
            print(f'   ATTACH ERR {e} | {t[:30]}')
