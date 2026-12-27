#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""武汉理工大学 复试端：各学院复试成绩公示(一志愿) PDF 抓取。
类型: pdf=直链, page=页面找.pdf附件, list=列表页找'复试成绩公示(第一志愿)'链接。"""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source

SCHOOL = '武汉理工大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SRC = [
    ('材料科学与工程学院', 'pdf', 'http://smse.whut.edu.cn/yjspy/zsdt/202604/t20260401_1393201.shtml'),
    ('交通与物流工程学院', 'pdf', 'https://stle.whut.edu.cn/yjsjx/zsxx/202604/P020260401712657636801.pdf'),
    ('船海与能源动力工程学院', 'page', 'https://naoep.whut.edu.cn/xxgk/tzgg/202604/t20260401_1393194.shtml'),
    ('汽车工程学院', 'page', 'http://auto.whut.edu.cn/tzgg/xy/202607/t20260703_1410774.shtml'),
    ('机电工程学院', 'pdf', 'http://smee.whut.edu.cn/tzgg/yggg/202604/P020260401599552261512.pdf'),
    ('信息工程学院', 'pdf', 'http://wutinfo.whut.edu.cn/yjspy/zsxx/202604/P020260401729144810251.pdf'),
    ('计算机与人工智能学院', 'page', 'http://csai.whut.edu.cn/yjspy/zsdt/202604/t20260401_1393155.shtml'),
    ('资源与环境工程学院', 'pdf', 'http://sree.whut.edu.cn/yjsjy/zsxx/202604/P020260401418750863537.pdf'),
    ('土木工程与建筑学院', 'pdf', 'http://scea.whut.edu.cn/yjsjy/zsxx/202603/P020260401577925061880.pdf'),
    ('数学与统计学院', 'page', 'http://maths.whut.edu.cn/yjsjy/zsxx/202604/t20260401_1393086.shtml'),
    ('物理与力学学院', 'page', 'http://phymech.whut.edu.cn/rcpy/yjszs/ssyjszs/202603/t20260331_1392748.shtml'),
    ('外国语学院', 'pdf', 'http://sfl.whut.edu.cn/tzgg/202603/P020260331653345948257.pdf'),
    ('马克思主义学院', 'pdf', 'http://mkszyxy.whut.edu.cn/xytz/202604/P020260401462696746164.pdf'),
    ('管理学院', 'page', 'http://mba.whut.edu.cn/zsxx/zsjz/202606/t20260605_1402246.shtml'),
    ('安全科学与应急管理学院', 'page', 'http://sem.whut.edu.cn/tzgg/202603/t20260331_624297.shtml'),
    ('法学与人文社会学院', 'list', 'http://slsip.whut.edu.cn/yjsjy.htm'),
    ('体育学院', 'list', 'http://sports.whut.edu.cn/'),
    ('化学化工与生命科学学院', 'page', 'http://sccels.whut.edu.cn/tzgg/202604/t20260402_1393221.shtml'),
    ('航运学院', 'page', 'http://sn.whut.edu.cn/yjsjy/zsxx/202604/t20260401_1393209.shtml'),
    ('艺术与设计学院', 'page', 'http://a-d.whut.edu.cn/zs/yjszs/202603/t20260331_624301.shtml'),
    ('经济学院', 'list', 'http://econ.whut.edu.cn/yjsjy/xxkd.htm'),
    ('自动化学院', 'list', 'http://sa.whut.edu.cn/'),
    ('国家卓越工程师学院', 'list', 'http://wyy.whut.edu.cn/rcpy/zsxx.htm'),
    ('创业学院', 'list', 'http://sen.whut.edu.cn/tzgg.htm'),
]

def absurl(base, href):
    if href.startswith('http'):
        return href
    if href.startswith('/'):
        m = re.match(r'(https?://[^/]+)', base)
        return m.group(1) + href
    return base.rsplit('/', 1)[0] + '/' + href

def main():
    log = []
    for college, kind, url in SRC:
        try:
            if kind == 'pdf':
                d = fetch(url)
                if d[:4] != b'%PDF':
                    raise RuntimeError('not pdf')
                fn = f'fushi_{college}.pdf'
                save_raw(SCHOOL, fn, d)
                print('OK pdf', college, len(d))
                log.append(f'{url} | {college}复试成绩公示(一志愿)')
                continue
            h = fetch(url).decode('utf-8', 'ignore')
            save_raw(SCHOOL, f'page_{college}.html', h)
            cands = re.findall(r'href="([^"]+\.pdf[^"]*)"[^>]*>([^<]*)', h, re.I)
            cands += [(m, '') for m in re.findall(r'href="([^"]+P020[^"]*?\.pdf[^"]*)"', h, re.I)]
            # 列表页：找含'复试成绩公示'且不含'调剂/非全日制'的链接
            links = re.findall(r'href="([^"]+)"[^>]*>([^<]{4,120}?)</a>', h, re.I)
            picked = []
            if kind == 'list':
                for href, text in links:
                    t = re.sub(r'\s', '', text)
                    if '复试成绩公示' in t and '2026' in t and '调剂' not in t and '非全' not in t and '推免' not in t:
                        picked.append((absurl(url, href), t))
                # 去重保序
                seen = set(); picked = [p for p in picked if not (p[0] in seen or seen.add(p[0]))]
                if not picked:
                    print('LIST MISS', college, url)
                    log.append(f'LIST MISS {college} {url}')
                    continue
                sub_url = picked[0][0]
                h2 = fetch(sub_url).decode('utf-8', 'ignore')
                save_raw(SCHOOL, f'page_{college}_成绩.html', h2)
                cands = re.findall(r'href="([^"]+\.pdf[^"]*)"', h2, re.I)
            # page：取第一个 pdf 附件
            pdfs = []
            for c in cands:
                href = c[0] if isinstance(c, tuple) else c
                if '承诺' in href or '缴费' in href or '思想' in href:
                    continue
                pdfs.append(absurl(url, href))
            if not pdfs:
                print('NO ATTACH', college, url)
                log.append(f'NO ATTACH {college} {url}')
                continue
            d = fetch(pdfs[0])
            if d[:4] != b'%PDF':
                raise RuntimeError('attach not pdf')
            fn = f'fushi_{college}.pdf'
            save_raw(SCHOOL, fn, d)
            print('OK page', college, len(d), pdfs[0][-40:])
            log.append(f'{pdfs[0]} | {college}复试成绩公示(一志愿)')
        except Exception as e:
            print('FAIL', college, e)
            log.append(f'FAIL {college} {url} {e}')
    log_source(SCHOOL, ['[fetch] 复试成绩公示抓取'] + log)

if __name__ == '__main__':
    main()
