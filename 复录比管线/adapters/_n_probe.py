# -*- coding: utf-8 -*-
"""N组侦察：抓取关键公示页，列出附件链接。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

PAGES = {
    'ccnu_luqu': 'https://gs.ccnu.edu.cn/info/1028/6263.htm',
    'ahu_luqu': 'https://graschool.ahu.edu.cn/2026/0424/c9537a390363/page.htm',
    'tyut_luqu': 'https://www.gs.tyut.edu.cn/info/1261/15649.htm',
    'neau_luqu': 'https://yjs.neau.edu.cn/info/1146/4404.htm',
}
for k, u in PAGES.items():
    try:
        html = fetch(u).decode('utf-8', 'ignore')
    except Exception as e:
        print(k, 'FAIL', e)
        continue
    fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_probe_' + k + '.html')
    open(fn, 'w', encoding='utf-8').write(html)
    print('=' * 20, k, len(html))
    for m in re.findall(r'(?:href|src)="([^"]+)"', html):
        if re.search(r'(download|\.pdf|\.xls|__local|_upload)', m, re.I):
            print('  ', m[:160])
