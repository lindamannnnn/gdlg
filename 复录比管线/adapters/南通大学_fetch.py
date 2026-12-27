#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""南通大学：抓取 27 个学院的复试名单页 + 拟录取页及其附件，缓存到 原始件/南通大学/。
来源：研招网汇总页 c7623a287434(复试) / c7623a288559(拟录取)。"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '南通大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

# (学院, 复试页, 拟录取页)  来自 yjszs 汇总页
COLLEGES = [
    ('图书馆', 'https://lib.ntu.edu.cn/engine2/general/7759958/detail?t=A457825B4DE223AE0AE5C30D5CCB2BCFC6EAD37506AB26D29C000F9572C4DA759C3F7A2080',
     'https://lib.ntu.edu.cn/engine2/general/7759964/detail?t=A457825B4DE223AE0AE5C30D5CCB2BCFC6EAD37506AB26D29C000F9572C4DA759C3F7A2080A82CAC59D7'),
    ('文学院', 'https://wxy.ntu.edu.cn/2026/0319/c9452a287533/page.htm', 'https://wxy.ntu.edu.cn/2026/0402/c9452a288439/page.htm'),
    ('马克思主义学院', 'https://mkszyxy.ntu.edu.cn/2026/0320/c4202a287600/page.htm', 'https://mkszyxy.ntu.edu.cn/2026/0402/c4202a288507/page.htm'),
    ('教育科学学院', 'https://jky.ntu.edu.cn/2026/0320/c3787a287639/page.htm', 'https://jky.ntu.edu.cn/2026/0402/c3787a288540/page.htm'),
    ('外国语学院', 'https://sfl.ntu.edu.cn/2026/0320/c4445a287671/page.htm', 'https://sfl.ntu.edu.cn/2026/0402/c4445a288544/page.htm'),
    ('化学化工学院', 'https://hgxy.ntu.edu.cn/2026/0320/c5650a287666/page.htm', 'https://hgxy.ntu.edu.cn/2026/0402/c5650a288442/page.htm'),
    ('生命科学学院', 'https://smkxxy.ntu.edu.cn/2026/0320/c2324a287615/page.htm', 'https://smkxxy.ntu.edu.cn/2026/0402/c2324a288538/page.htm'),
    ('机械工程学院', 'https://sme.ntu.edu.cn/2026/0320/c1145a287604/page.htm', 'https://sme.ntu.edu.cn/2026/0331/c1145a288354/page.htm'),
    ('电气与自动化学院', 'https://dqxy.ntu.edu.cn/2026/0321/c1570a287731/page.htm', 'https://dqxy.ntu.edu.cn/2026/0402/c1570a288489/page.htm'),
    ('纺织服装学院', 'https://fzfz.ntu.edu.cn/2026/0323/c2225a287801/page.htm', 'https://fzfz.ntu.edu.cn/2026/0402/c2225a288519/page.htm'),
    ('公共卫生学院', 'https://gw.ntu.edu.cn/2026/0323/c784a287764/page.htm', 'https://gw.ntu.edu.cn/2026/0401/c784a288436/page.htm'),
    ('体育科学学院', 'https://tky.ntu.edu.cn/2026/0320/c3757a287711/page.htm', 'https://tky.ntu.edu.cn/2026/0402/c3757a288449/page.htm'),
    ('地理科学学院', 'https://geo.ntu.edu.cn/2026/0320/c5541a287703/page.htm', 'https://geo.ntu.edu.cn/2026/0402/c5541a288448/page.htm'),
    ('药学院', 'https://phar.ntu.edu.cn/2026/0320/c1541a287689/page.htm', 'https://phar.ntu.edu.cn/2026/0402/c1541a288465/page.htm'),
    ('神经再生重点实验室', 'https://nrl.ntu.edu.cn/2026/0319/c10861a287513/page.htm', 'https://nrl.ntu.edu.cn/2026/0327/c5014a288102/page.htm'),
    ('特种医学研究院', 'https://tzyx.ntu.edu.cn/2026/0323/c2277a287786/page.htm', 'https://webs.ntu.edu.cn/_s76/2026/0402/c2277a288502/page.psp'),
    ('信息科学技术学院', 'https://sist.ntu.edu.cn/2026/0320/c10578a287695/page.htm', 'https://sist.ntu.edu.cn/2026/0402/c5029a288477/page.htm'),
    ('医学院', 'https://yxyyjs.ntu.edu.cn/2026/0317/c6295a287432/page.htm', 'https://yxyyjs.ntu.edu.cn/2026/0401/c6295a288381/page.htm'),
    ('艺术学院', 'https://ysxy.ntu.edu.cn/2026/0319/c4770a287595/page.htm', 'https://ysxy.ntu.edu.cn/2026/0401/c4770a288419/page.htm'),
    ('交通与土木工程学院', 'https://webs.ntu.edu.cn/_s159/2026/0320/c5262a287707/page.psp', 'https://jttm.ntu.edu.cn/2026/0402/c5267a288461/page.htm'),
    ('商学院', 'https://sem.ntu.edu.cn/2026/0320/c906a287705/page.htm', 'https://sem.ntu.edu.cn/2026/0402/c906a288482/page.htm'),
    ('教师教育学院', 'https://jsjy.ntu.edu.cn/2026/0320/c6985a287687/page.htm', 'https://jsjy.ntu.edu.cn/2026/0401/c6985a288433/page.htm'),
    ('微电子学院', 'https://meic.ntu.edu.cn/2026/0320/c8831a287681/page.htm', 'https://meic.ntu.edu.cn/2026/0402/c8831a288522/page.htm'),
    ('历史文化学院', 'https://lfxy.ntu.edu.cn/2026/0320/c8679a287715/page.htm', 'https://lfxy.ntu.edu.cn/2026/0402/c8679a288536/page.htm'),
    ('数学与统计学院', 'https://sms.ntu.edu.cn/2026/0320/c3974a287636/page.htm', 'https://sms.ntu.edu.cn/2026/0328/c3974a288184/page.htm'),
    ('物理科学与技术学院', 'https://phys.ntu.edu.cn/2026/0320/c8522a287670/page.htm', 'https://phys.ntu.edu.cn/2026/0402/c8522a288462/page.htm'),
    ('护理与康复学院', 'https://ntdxhk.ntu.edu.cn/2026/0320/c9033a287635/page.htm', 'https://ntdxhk.ntu.edu.cn/2026/0402/c9033a288455/page.htm'),
    ('人工智能与计算机学院', 'https://ai.ntu.edu.cn/2026/0320/c9697a287712/page.htm', 'https://ai.ntu.edu.cn/2026/0402/c9697a288533/page.htm'),
    ('人工智能研究院', 'https://ai.ntu.edu.cn/2026/0322/c9697a287747/page.htm', 'https://ai.ntu.edu.cn/2026/0402/c9697a288533/page.htm'),
]

ATT_RE = re.compile(r'(?:href|src)="([^"]+\.(?:pdf|xlsx?|docx?)(?:\?[^"]*)?)"', re.I)


def abs_url(base, lk):
    if lk.startswith('http'):
        return lk
    if lk.startswith('/'):
        from urllib.parse import urlparse
        h = urlparse(base)
        return f'{h.scheme}://{h.netloc}{lk}'
    return base.rsplit('/', 1)[0] + '/' + lk


def main():
    manifest = {}
    for college, fu, lu in COLLEGES:
        entry = {'fushi': [], 'luqu': []}
        for kind, url in (('fushi', fu), ('luqu', lu)):
            try:
                data = fetch(url)
            except Exception as e:
                print('PAGE FAIL', college, kind, url[:90], e)
                entry[kind + '_error'] = str(e)
                continue
            fn_page = f'{college}_{kind}_page.html'
            save_raw(SCHOOL, fn_page, data)
            entry[kind].append(fn_page)
            html = data.decode('utf-8', 'ignore')
            added = 0
            for lk in ATT_RE.findall(html):
                u = abs_url(url, lk)
                if re.search(r'\.docx?($|\?)', u, re.I):
                    continue
                try:
                    d = fetch(u, referer=url)
                except Exception as e:
                    print('  ATT FAIL', u[:100], e)
                    continue
                if d[:4] == b'%PDF':
                    ext = '.pdf'
                elif d[:2] == b'PK':
                    ext = '.xlsx'
                elif d[:8].startswith(b'\xd0\xcf\x11\xe0'):
                    ext = '.xls'
                else:
                    continue
                fn = f'{college}_{kind}_{added}{ext}'
                save_raw(SCHOOL, fn, d)
                entry[kind].append(fn)
                added += 1
            print(college, kind, 'page+', added, 'attachments')
        manifest[college] = entry
    save_raw(SCHOOL, 'manifest.json', json.dumps(manifest, ensure_ascii=False, indent=1))
    print('manifest saved')


if __name__ == '__main__':
    main()
