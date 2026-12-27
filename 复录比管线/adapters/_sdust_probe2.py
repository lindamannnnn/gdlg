# -*- coding: utf-8 -*-
"""SDUST 第二轮探测：首页→含「通知/公告」栏目页(翻3页)，抓 title 或内文含 复试结果 的链接。"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch
from urllib.parse import urlparse, urljoin

COLLEGES = {
    '地球科学与工程学院': 'https://cgse.sdust.edu.cn/',
    '土木工程与建筑学院': 'http://fcea.sdust.edu.cn/',
    '机械电子工程学院': 'https://cmee.sdust.edu.cn/',
    '电气与自动化工程学院': 'http://xindian.sdust.edu.cn',
    '化学与生物工程学院': 'https://huagong.sdust.edu.cn/',
    '材料科学与工程学院': 'https://cmse.sdust.edu.cn/',
    '文法学院': 'https://wenfa.sdust.edu.cn/',
    '外国语学院': 'http://waiyu.sdust.edu.cn/',
    '电子信息工程学院': 'https://dxxy.sdust.edu.cn/',
    '数学与系统科学学院': 'https://sxy.sdust.edu.cn/',
    '交通学院': 'https://jt.sdust.edu.cn/',
    '资源学院': 'https://zyxy.sdust.edu.cn/',
    '储能技术学院': 'https://est.sdust.edu.cn/',
    '经济管理学院': 'http://cem.sdust.edu.cn',
}

def get(url):
    try:
        return fetch(url, timeout=20, retries=1).decode('utf-8', 'ignore')
    except Exception:
        return None

def links_of(html, base):
    out = []
    for m in re.finditer(r'<a\b[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', html, re.S | re.I):
        u, inner = m.group(1), m.group(2)
        t = re.sub(r'<[^>]+>|\s+', '', inner)
        tm = re.search(r'title="([^"]+)"', m.group(0))
        title = tm.group(1) if tm else ''
        out.append((urljoin(base, u), t, title))
    return out

def main():
    for college, home in COLLEGES.items():
        hits, seen = [], set()
        h = get(home)
        if h:
            cand_pages = [home]
            for u, t, title in links_of(h, home):
                label = t or title
                if re.fullmatch(r'(通知公告|学院通知|通知|公告|研究生教育|研究生招生|招生就业|通知通告|最新公告|新闻通知|院务公告|信息公告)', label or ''):
                    cand_pages.append(u)
            for pu in cand_pages[:5]:
                variants = [pu]
                m = re.match(r'(.+)/([^/]+)\.htm$', pu)
                if m:
                    for pg in ('2', '3'):
                        variants.append(f'{m.group(1)}/{pg}.htm')
                for vu in variants[:3]:
                    if vu in seen:
                        continue
                    seen.add(vu)
                    h2 = h if vu == home else get(vu)
                    if not h2:
                        continue
                    for u, t, title in links_of(h2, vu):
                        label = (title or t)
                        if ('复试结果' in label or '复试成绩' in label) and '2026' in label and '调剂' not in label and '博士' not in label:
                            hits.append((u, label[:70]))
                if hits:
                    break
        print(f'== {college}')
        for u, t in hits:
            print('   ', u, '|', t)
        if not hits:
            print('    (未找到)')
        time.sleep(0.3)

if __name__ == '__main__':
    main()
