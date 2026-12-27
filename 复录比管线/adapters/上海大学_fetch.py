#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""上海大学 复试端名单抓取：各学院复试方案页 + 附件(含名单 PDF/zip/xlsx) + 专门名单页。"""
import os, re, sys, io, zipfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source

SCHOOL = '上海大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

# 学院 -> 复试方案页(通常附件含复试名单) 或 专门名单页
PAGES = {
    '理学院': ['https://scicol.shu.edu.cn/PDF1/20260326-61.pdf'],
    '文学院': ['https://cla.shu.edu.cn/info/1017/53158.htm'],
    '外国语学院': ['https://sfs.shu.edu.cn/info/1141/29977.htm'],
    '管理学院': ['https://ms.shu.edu.cn/info/1245/91545.htm'],
    '法学院': ['https://law.shu.edu.cn/info/1404/29043.htm'],
    '通信与信息工程学院': ['https://scie.shu.edu.cn/info/1065/46165.htm',
                         'https://scie.shu.edu.cn/info/1065/46315.htm'],
    '计算机工程与科学学院': ['https://cs.shu.edu.cn/info/1081/50371.htm'],
    '机电工程与自动化学院': ['https://auto.shu.edu.cn/info/1123/83822.htm'],
    '材料科学与工程学院': ['https://mat.shu.edu.cn/info/1019/26808.htm',
                         'https://mat.shu.edu.cn/info/1019/28298.htm'],
    '环境与化学工程学院': ['https://ece.shu.edu.cn/info/1147/87004.htm'],
    '生命科学学院': ['https://bio.shu.edu.cn/info/1145/74208.htm'],
    '上海美术学院': ['https://safa.shu.edu.cn/info/1147/18890.htm',
                   'https://safa.shu.edu.cn/__local/9/E6/D0/7B6F8AA8D63DC2907AAD09F63A7_CAC089E8_15098B.pdf'],
    '上海电影学院': ['https://sfa.shu.edu.cn/info/1212/43394.htm'],
    '悉尼工商学院': ['https://silc.shu.edu.cn/info/1035/98553.htm'],
    '中欧工程技术学院': ['https://utseus.shu.edu.cn/info/1010/5486.htm'],
    '社会学院': ['https://sociology.shu.edu.cn/info/1091/40568.htm'],
    '微电子学院': ['https://sme.shu.edu.cn/info/1030/6642.htm',
                 'https://sme.shu.edu.cn/info/1030/6722.htm'],
    '力学与工程科学学院': ['https://smes.shu.edu.cn/info/1015/10065.htm',
                        'https://smes.shu.edu.cn/__local/4/23/7F/89A52BE76C7B135A6B16251836D_1A09D696_2BF4C.pdf'],
    'MBA中心': ['https://mba.shu.edu.cn/info/1024/25901.htm'],
    '音乐学院': ['https://music.shu.edu.cn/info/1175/5209.htm'],
    '经济学院': ['https://soe.shu.edu.cn/info/1192/44354.htm'],
    '文化遗产与信息管理学院': ['https://schim.shu.edu.cn/info/1375/12593.htm'],
    '材料基因组工程研究院': ['https://mgi.shu.edu.cn/info/1062/7055.htm'],
    '国际教育学院': ['https://cie.shu.edu.cn/info/1014/5067.htm'],
    '新闻传播学院': ['https://sjc.shu.edu.cn/info/1005/6059.htm'],
    '体育学院': ['https://tiyu.shu.edu.cn/info/1141/7744.htm'],
    '马克思主义学院': ['https://mkszyxy.shu.edu.cn/info/1129/80044.htm'],
    '未来技术学院（人工智能研究院）': ['https://ai.shu.edu.cn/info/1087/3748.htm'],
    '医学院': ['https://medicine.shu.edu.cn/info/1054/16287.htm'],
}

def get(url):
    fn = re.sub(r'[^\w\-.]', '_', url.replace('https://', '').replace('http://', ''))[-110:]
    p = os.path.join(RAW, 'pages', fn)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    if os.path.exists(p):
        return open(p, 'rb').read(), fn
    d = fetch(url)
    open(p, 'wb').write(d)
    return d, fn

def main():
    attach_re = re.compile(r'href="([^"]+)"[^>]*>([^<]{0,120})', re.I)
    log = []
    for college, urls in PAGES.items():
        for u in urls:
            try:
                data, fn = get(u)
            except Exception as e:
                print('FAIL', college, u, e)
                log.append(f'FAIL {college} {u} {e}')
                continue
            if data[:4] == b'%PDF':
                save_raw(SCHOOL, f'fushi_{college}_{fn[-40:]}.pdf', data)
                print('pdf-direct', college, u)
                continue
            html = data.decode('utf-8', 'ignore')
            save_raw(SCHOOL, f'fushi_{college}_{fn[-60:]}.html', html)
            # 找附件链接
            n = 0
            for href, text in attach_re.findall(html):
                label = text + href
                if not re.search(r'名单|附件', label):
                    continue
                if not re.search(r'\.(pdf|xlsx?|zip)($|\?)', href, re.I) and 'download' not in href:
                    continue
                full = href
                if href.startswith('/'):
                    full = 'https://' + re.sub(r'^https?://([^/]+).*', r'\1', u) + href
                elif not href.startswith('http'):
                    full = u.rsplit('/', 1)[0] + '/' + href
                try:
                    d, fn2 = get(full)
                except Exception as e:
                    print('  attach FAIL', full, e)
                    log.append(f'ATTACH FAIL {college} {full} {e}')
                    continue
                ext = '.pdf' if d[:4] == b'%PDF' else ('.zip' if d[:2] == b'PK' and d[2:4] == b'\x03\x04' and b'zip' in full.encode() or full.lower().endswith('.zip') else '.bin')
                if d[:2] == b'PK':
                    ext = '.zip' if full.lower().endswith('.zip') else '.xlsx'
                tgt = f'fushi_{college}_{n:02d}{ext}'
                save_raw(SCHOOL, tgt, d)
                print('  attach', college, tgt, len(d), text[:40])
                n += 1
    log_source(SCHOOL, ['[fetch] 复试方案/名单页抓取'] + log)

if __name__ == '__main__':
    main()
