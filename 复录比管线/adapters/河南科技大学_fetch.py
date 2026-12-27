# -*- coding: utf-8 -*-
"""河南科技大学 2026 复试端学院附件下载（一次性探测脚本）。
各学院一志愿复试成绩公示页: 部分存活(download.jsp附件/iframePDF/内嵌表格),
部分 404 撤页(附件 __local 直链可能仍在, 商学院即如此)。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '河南科技大学'

# name, page_url(None=已知直链), direct_url
COLLEGES = [
    ('002材料', 'https://cl.haust.edu.cn/info/1204/19679.htm', None),
    ('003车辆', 'https://cd.haust.edu.cn/info/1052/26484.htm', None),
    ('004信息', 'https://dx.haust.edu.cn/info/1062/22454.htm',
     'https://dx.haust.edu.cn/__local/A/0D/4D/CA5A34DE1F19A7101C2379AE9F4_FB7C36F2_2CA49.pdf'),
    ('008数学', 'https://math.haust.edu.cn/info/2011/16053.htm',
     'https://math.haust.edu.cn/__local/D/82/A4/A7E64E7330E0AE1058CEC764C25_108903BF_16750.pdf'),
    ('009物理', 'https://wl.haust.edu.cn/info/1030/16978.htm', None),  # 内嵌表格
    ('017农学院', 'https://nx.haust.edu.cn/info/1096/27016.htm', None),
    ('020临床', 'https://www.hkdyfy.cn/info/3775/131558.htm', None),
    ('024土建', 'https://tmgc.haust.edu.cn/info/1081/39181.htm', None),
    ('026农装', 'https://ng.haust.edu.cn/info/1037/16987.htm', None),
    ('029商学', None,
     'https://sxy.haust.edu.cn/__local/D/27/F7/EFE8E47FA5688101D40A06C023D_4B313FC6_C8399.pdf'),
    ('030基医', 'https://yx.haust.edu.cn/info/1120/27381.htm', None),
    ('033护理', 'https://hl.haust.edu.cn/info/1003/7864.htm', None),
]

GONE = ['001机电', '007食品', '010人文', '011马克思', '012外国语', '018动科',
        '019园艺', '021艺术', '022医工', '023体育', '025化工', '028法学']


def main():
    for name, page, direct in COLLEGES:
        fn_html = f'{name}_page.html'
        raw_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                               '原始件', SCHOOL)
        if page and not os.path.exists(os.path.join(raw_dir, fn_html)):
            try:
                save_raw(SCHOOL, fn_html, fetch(page))
            except Exception as e:
                print(name, 'PAGE_FAIL', e)
                continue
        if direct is None and page:
            h = open(os.path.join(raw_dir, fn_html), encoding='utf-8', errors='ignore').read()
            dls = re.findall(r'href="([^"]*download\.jsp[^"]*)"', h)
            ifr = re.findall(r'showVsbpdfIframe\("([^"]+)"', h)
            pdfh = [m for m in re.findall(r'href="([^"]+\.pdf[^"]*)"', h, re.I)]
            if ifr:
                direct = ifr[0]
            elif dls:
                direct = dls[0]
            elif pdfh:
                direct = pdfh[0]
            else:
                # 内嵌表格?
                import pipeline
                tabs = pipeline.html_tables(h)
                big = [t for t in tabs if any('考生编号' in ''.join(r) for r in t[:3])]
                print(name, 'INLINE_TABLES', len(big), 'rows:', sum(len(t) for t in big))
                continue
            if direct.startswith('/'):
                from urllib.parse import urlparse
                p = urlparse(page)
                direct = f'{p.scheme}://{p.netloc}{direct}'
        fn = f'{name}_attach'
        # sniff existing
        existing = [f for f in os.listdir(raw_dir) if f.startswith(fn + '.')]
        if existing:
            print(name, 'cached', existing[0])
            continue
        try:
            data = fetch(direct, referer=page or direct)
        except Exception as e:
            print(name, 'ATTACH_FAIL', e, direct[:100])
            continue
        ext = '.pdf' if data[:4] == b'%PDF' else ('.xlsx' if data[:2] == b'PK' else
              ('.xls' if data[:8].startswith(b'\xd0\xcf\x11\xe0') else '.bin'))
        save_raw(SCHOOL, fn + ext, data)
        print(name, 'OK', ext, len(data), direct[:90])


if __name__ == '__main__':
    main()
