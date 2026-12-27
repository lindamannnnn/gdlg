# -*- coding: utf-8 -*-
"""山东科技大学：枚举各学院站点上的「一志愿复试结果公示」链接。"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

COLLEGES = {
    '能源与矿业工程学院': 'https://cms.sdust.edu.cn/',
    '测绘与空间信息学院': 'https://gc.sdust.edu.cn/',
    '地球科学与工程学院': 'https://cgse.sdust.edu.cn/',
    '土木工程与建筑学院': 'http://fcea.sdust.edu.cn/',
    '机械电子工程学院': 'https://cmee.sdust.edu.cn/',
    '计算机科学与工程学院': 'http://cise.sdust.edu.cn/',
    '经济管理学院': 'http://cem.sdust.edu.cn',
    '电气与自动化工程学院': 'http://xindian.sdust.edu.cn',
    '化学与生物工程学院': 'https://huagong.sdust.edu.cn/',
    '材料科学与工程学院': 'https://cmse.sdust.edu.cn/',
    '文法学院': 'https://wenfa.sdust.edu.cn/',
    '外国语学院': 'http://waiyu.sdust.edu.cn/',
    '电子信息工程学院': 'https://dxxy.sdust.edu.cn/',
    '艺术学院': 'https://art.sdust.edu.cn/',
    '数学与系统科学学院': 'https://sxy.sdust.edu.cn/',
    '交通学院': 'https://jt.sdust.edu.cn/',
    '资源学院': 'https://zyxy.sdust.edu.cn/',
    '储能技术学院': 'https://est.sdust.edu.cn/',
    '斯威本学院': 'https://jnxq.sdust.edu.cn/',
    '海洋科学与工程学院': 'https://ioe.sdust.edu.cn/',
}

KW = ('一志愿复试结果', '复试结果公示', '复试成绩公示')
LISTKW = ('通知公告', '学院通知', '通知', '公告', '研究生')

def get(url):
    try:
        return fetch(url, timeout=25, retries=1).decode('utf-8', 'ignore')
    except Exception as e:
        return None

def links_of(html, base):
    out = []
    for m in re.finditer(r'href="([^"#]+)"[^>]*>(.*?)</a>', html, re.S):
        u, t = m.group(1), re.sub(r'<[^>]+>|\s+', '', m.group(2))
        if u.startswith('/'):
            from urllib.parse import urlparse
            p = urlparse(base)
            u = f'{p.scheme}://{p.netloc}{u}'
        elif not u.startswith('http'):
            u = base.rstrip('/') + '/' + u if not u.startswith('info') else base + u
        out.append((u, t))
    return out

def main():
    found = {}
    for college, home in COLLEGES.items():
        hits = []
        h = get(home)
        if h:
            ls = links_of(h, home)
            for u, t in ls:
                if any(k in t for k in KW) and '2026' in t and '调剂' not in t:
                    hits.append((u, t))
            if not hits:
                # 深入通知公告列表页（最多翻 4 页）
                cols = [u for u, t in ls if any(k == t or k in t for k in LISTKW) and len(t) <= 8]
                seen = set()
                for cu in cols[:4]:
                    for pg in ['', '4', '3', '2', '1']:
                        pu = cu if not pg else re.sub(r'\.htm$', f'/{pg}.htm', cu)
                        if pu in seen:
                            continue
                        seen.add(pu)
                        h2 = get(pu)
                        if not h2:
                            continue
                        for u, t in links_of(h2, pu):
                            if any(k in t for k in KW) and '2026' in t and '调剂' not in t:
                                hits.append((u, t))
                        if hits:
                            break
                    if hits:
                        break
        found[college] = hits
        print(f'== {college} {home}')
        for u, t in hits:
            print('   ', u, '|', t[:60])
        if not hits:
            print('    (未找到)')
        time.sleep(0.5)

if __name__ == '__main__':
    main()
