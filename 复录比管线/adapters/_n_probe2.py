# -*- coding: utf-8 -*-
"""N组侦察2：抓 GXU 拟录取页、NEAU 复试名单页、AHU 拟录取页(带 referer)、CCNU 样例PDF。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件')

def get(u, referer=None):
    return fetch(u, referer=referer)

# 1. GXU 一志愿拟录取名单公示页
u = 'https://yjsc.gxu.edu.cn/info/1007/4435.htm'
try:
    h = get(u).decode('utf-8', 'ignore')
    open(os.path.join(RAW, '广西大学', 'page_4435.html'), 'w', encoding='utf-8') if os.path.isdir(os.path.join(RAW, '广西大学')) else None
    print('GXU 4435 ok', len(h))
    for m in re.findall(r'href="([^"]+)"', h):
        if 'download' in m or '.pdf' in m or '.xls' in m:
            print('  GXU att:', m[:160])
except Exception as e:
    print('GXU FAIL', e)

# 2. NEAU 一志愿复试名单页
u = 'https://graduate.neau.edu.cn/info/1146/4399.htm'
try:
    h = get(u).decode('utf-8', 'ignore')
    print('NEAU 4399 ok', len(h))
    for m in re.findall(r'(?:href|src)="([^"]+)"', h):
        if 'download' in m or '.pdf' in m or '.xls' in m or '__local' in m and not m.endswith('.jpg'):
            print('  NEAU att:', m[:160])
except Exception as e:
    print('NEAU FAIL', e)

# 3. AHU 拟录取名单页(带 referer)
u = 'https://graschool.ahu.edu.cn/2026/0424/c9537a390363/page.htm'
try:
    h = get(u, referer='https://graschool.ahu.edu.cn/').decode('utf-8', 'ignore')
    print('AHU ok', len(h))
    for m in re.findall(r'(?:href|src)="([^"]+)"', h):
        if 'download' in m or '.pdf' in m or '.xls' in m or '_upload' in m:
            print('  AHU att:', m[:160])
except Exception as e:
    print('AHU FAIL', e)

# 4. CCNU 样例：下载第一个学院拟录取PDF看格式
u = 'https://gs.ccnu.edu.cn/system/_content/download.jsp?urltype=news.DownloadAttachUrl&owner=1925099496&wbfileid=E7F99A8EF37BCCA0C9F6C4E60D20DDB6'
try:
    d = get(u)
    print('CCNU sample', len(d), d[:8])
    p = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_ccnu_sample.pdf')
    open(p, 'wb').write(d)
except Exception as e:
    print('CCNU FAIL', e)

# 5. NEAU 拟录取名单 PDF
u = 'https://graduate.neau.edu.cn/__local/E/5A/FE/4C0FA1DE414F72D83B956AE05EA_D132A94A_224D75.pdf'
try:
    d = get(u)
    print('NEAU luqu pdf', len(d), d[:8])
    open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '_neau_luqu.pdf'), 'wb').write(d)
except Exception as e:
    print('NEAU luqu FAIL', e)

# 6. TYUT 一志愿复试名单 PDF + 一志愿拟录取 PDF
for tag, u in [
    ('tyut_fushi', 'https://www.gs.tyut.edu.cn/__local/C/1F/02/A7456CBCCB39C9EC699BC115586_B9FF546E_F5291.pdf'),
    ('tyut_luqu', 'https://www.gs.tyut.edu.cn/__local/3/91/82/57C0EDCA2879AD0D5B22C8623B8_581A69CE_CD34D.pdf'),
]:
    try:
        d = get(u)
        print(tag, len(d), d[:8])
        open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '_' + tag + '.pdf'), 'wb').write(d)
    except Exception as e:
        print(tag, 'FAIL', e)
