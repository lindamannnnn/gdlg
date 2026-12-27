# -*- coding: utf-8 -*-
"""南师大: Playwright 绕 WAF 下载复试名单附件 + 抓全校拟录取页"""
import json, os, re, sys
from playwright.sync_api import sync_playwright

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '南京师范大学')
os.makedirs(os.path.join(RAW, 'fushi'), exist_ok=True)

d = json.load(open(os.path.join(BASE, 'tmp_dl', 'njnu_links.json')))
QUANXIAO = 'https://yjszs.njnu.edu.cn/info/1017/17432.htm'

with sync_playwright() as pw:
    br = pw.chromium.launch(headless=True)
    ctx = br.new_context(user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36')
    page = ctx.new_page()

    # 1) 全校拟录取页
    try:
        page.goto(QUANXIAO, timeout=40000, wait_until='domcontentloaded')
        page.wait_for_timeout(2500)
        html = page.content()
        open(os.path.join(RAW, 'luqu_quanxiao.html'), 'w', encoding='utf-8').write(html)
        print('全校拟录取页 len', len(html))
        for m in re.finditer(r'href="([^"]+)"[^>]*>([^<]{0,60})', html):
            a, t = m.group(1), m.group(2).strip()
            if 'download' in a or '_local' in a or '.xls' in a.lower() or '.pdf' in a.lower():
                print('  ATT', a[:100], '|', t[:40])
    except Exception as e:
        print('全校页 ERR', repr(e)[:100])

    # 2) 各学院复试名单附件
    for page_url, info in d['attachments'].items():
        col = info['college']
        if col.startswith('__'):
            continue
        for au, t in info['attachments']:
            ext = '.xls' if '.xls' in t.lower() else '.pdf'
            fn = os.path.join(RAW, 'fushi', col + ext)
            if os.path.exists(fn):
                print(col, 'exists')
                continue
            try:
                resp = ctx.request.get(au, headers={'Referer': page_url}, timeout=60000)
                body = resp.body()
                if body[:4] != b'%PDF' and not body[:8].startswith(b'\xd0\xcf\x11\xe0') and body[:2] != b'PK':
                    # 会话可能未带 WAF cookie, 先访问页面再重试
                    page.goto(page_url, timeout=40000, wait_until='domcontentloaded')
                    page.wait_for_timeout(1500)
                    resp = ctx.request.get(au, headers={'Referer': page_url}, timeout=60000)
                    body = resp.body()
                open(fn, 'wb').write(body)
                print(col, len(body), body[:5])
            except Exception as e:
                print(col, 'ERR', repr(e)[:80])
    br.close()
print('DONE')
