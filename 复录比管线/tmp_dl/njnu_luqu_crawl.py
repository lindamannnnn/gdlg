# -*- coding: utf-8 -*-
"""南师大: Playwright 扫学院列表页找2026硕士拟录取公示,提取附件"""
import json, os, re
from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '南京师范大学')

COLLEGES = {
    '文学院': ('wxy', ['https://wxy.njnu.edu.cn/xyyw/xytz.htm', 'https://wxy.njnu.edu.cn/xyyw/xytz/28.htm']),
    '化学与材料科学学院': ('hky', ['https://hky.njnu.edu.cn/index/tzgg.htm', 'https://hky.njnu.edu.cn/']),
    '教育科学学院': ('jky', ['https://jky.njnu.edu.cn/index/tzgg.htm', 'https://jky.njnu.edu.cn/']),
    '海洋科学与工程学院': ('hy', ['https://hy.njnu.edu.cn/index/tzgg.htm', 'https://hy.njnu.edu.cn/']),
    '法学院': ('law', ['https://law.njnu.edu.cn/yjsjy.htm']),
    '食品与制药工程学院': ('spxy', ['https://spxy.njnu.edu.cn/index/tzgg.htm', 'https://spxy.njnu.edu.cn/']),
    '美术学院': ('msxy', ['https://msxy.njnu.edu.cn/index/tzgg.htm', 'https://msxy.njnu.edu.cn/']),
    '体育科学学院': ('tky', ['https://tky.njnu.edu.cn/zsjy/sszs.htm']),
    '音乐学院': ('music', ['https://music.njnu.edu.cn/index/tzgg.htm', 'https://music.njnu.edu.cn/']),
    '外国语学院': ('wy', ['https://wy.njnu.edu.cn/index/tzgg.htm', 'https://wy.njnu.edu.cn/']),
}
KNOWN = {'外国语学院': 'https://wy.njnu.edu.cn/info/1061/13086.htm',
         '体育科学学院': 'https://tky.njnu.edu.cn/info/1096/11473.htm'}

result = {}
with sync_playwright() as pw:
    br = pw.chromium.launch(headless=True)
    ctx = br.new_context(user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36')
    page = ctx.new_page()

    def find_luqu_page(col, list_urls):
        """列表页找 拟录取+硕士 文章链接"""
        cands = []
        for lu in list_urls:
            try:
                page.goto(lu, timeout=30000, wait_until='domcontentloaded')
                page.wait_for_timeout(1200)
                for a in page.query_selector_all('a'):
                    t = (a.inner_text() or '').strip()
                    href = a.get_attribute('href') or ''
                    if ('拟录取' in t and '硕士' in t and '2026' in t
                            and '博士' not in t and '推免' not in t and '调剂' not in t):
                        full = page.evaluate('(e)=>e.href', a)
                        cands.append((full, t[:60]))
            except Exception as e:
                print(col, lu, 'ERR', repr(e)[:60])
        return cands

    def grab_attach(page_url):
        """文章页提取 download.jsp 附件(含'录取')"""
        try:
            page.goto(page_url, timeout=30000, wait_until='domcontentloaded')
            page.wait_for_timeout(1500)
            atts = []
            for a in page.query_selector_all('a'):
                href = a.get_attribute('href') or ''
                t = (a.inner_text() or '').strip()
                if 'download.jsp' in href or '__local' in href or '_local' in href:
                    full = page.evaluate('(e)=>e.href', a)
                    atts.append((full, t[:60]))
            return atts
        except Exception as e:
            print('  att ERR', repr(e)[:60])
            return []

    for col, (sub, lists) in COLLEGES.items():
        pages = [(KNOWN[col], 'known')] if col in KNOWN else find_luqu_page(col, lists)
        if not pages:
            print(col, 'NO 拟录取页')
            result[col] = None
            continue
        pu = pages[0][0]
        atts = grab_attach(pu)
        print(col, pu)
        for a, t in atts:
            print('   ATT', a[:90], '|', t)
        result[col] = dict(page=pu, attachments=atts)
    br.close()

json.dump(result, open(os.path.join(BASE, 'tmp_dl', 'njnu_luqu.json'), 'w'),
          ensure_ascii=False, indent=1)
print('DONE')
