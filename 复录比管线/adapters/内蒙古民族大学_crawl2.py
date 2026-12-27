#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内蒙古民族大学(10136) 2026 复录比：学院级爬虫 v2。
对每个学院子站：抓所有列表栏目（含分页N=1..8），按标题关键词+日期(2026年3-5月)筛选文章。
"""
import os, re, sys, json

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import fetch

SCHOOL = '内蒙古民族大学'
RAW = os.path.join(BASE, '原始件', SCHOOL)

COLLEGES = {
    '经济学院': 'https://jingji.imun.edu.cn/', '法学院': 'https://law.imun.edu.cn/',
    '马克思主义学院': 'https://mks.imun.edu.cn', '教育科学学院': 'https://jiaoyu.imun.edu.cn/',
    '体育学院': 'https://tiyu.imun.edu.cn', '文学与新闻传播学院': 'https://wenchuan.imun.edu.cn',
    '蒙古学学院': 'https://mgl.imun.edu.cn/', '外国语学院': 'https://waiyu.imun.edu.cn/',
    '历史与旅游文化学院': 'https://lsly.imun.edu.cn/', '数学科学学院': 'https://math.imun.edu.cn',
    '物理与电子信息学院': 'https://physics.imun.edu.cn/', '化学与材料学院': 'https://chem.imun.edu.cn',
    '计算机科学与技术学院': 'https://ct.imun.edu.cn', '工学院': 'https://gxy.imun.edu.cn/',
    '护理学院': 'https://huli.imun.edu.cn/', '公共卫生学院': 'https://sph.imun.edu.cn/',
    '农学院': 'https://nongxue.imun.edu.cn/', '动物科技学院': 'https://dk.imun.edu.cn',
    '临床医学院': 'https://med.imun.edu.cn/', '管理学院': 'https://glxy.imun.edu.cn',
    '生命科学与食品学院': 'https://life.imun.edu.cn', '音乐学院': 'https://yy.imun.edu.cn',
    '基础医学院': 'https://jichuyixue.imun.edu.cn/', '美术与设计学院': 'https://art.imun.edu.cn/',
    '蒙医药学院': 'https://myy.imun.edu.cn/', '草业学院': 'https://grass.imun.edu.cn/',
}

WANT = re.compile(r'(复试成绩|拟录取|复试名单|复试结果)')
EXCL = re.compile(r'(推免|博士|实施细则|工作办法|复试录取工作方案|加分|政审|体检|诚信|承诺书|缴费|安排表|日程)')


def get(url):
    try:
        return fetch(url, retries=1, timeout=25).decode('utf-8', 'ignore')
    except Exception:
        return None


def norm(u, base):
    if u.startswith('http'):
        return u
    if u.startswith('/'):
        m = re.match(r'(https?://[^/]+)', base)
        return m.group(1) + u
    return base.rstrip('/') + '/../' + u if u.startswith('..') else base.rstrip('/') + '/' + u


def crawl():
    found = {}
    for cname, home in COLLEGES.items():
        h = get(home)
        if not h:
            print(f'{cname} FAIL')
            continue
        # 收集栏目列表链接
        cols = set()
        for m in re.finditer(r'href="([^"]+\.htm)"', h):
            u = norm(m.group(1), home)
            if home.strip('/').split('//')[1] in u and not re.search(r'/info/\d+/', u):
                cols.add(u)
        arts = {}
        for cu in list(cols)[:14]:
            # 栏目首页 + 分页
            pages = [cu]
            base_nm = cu.rsplit('/', 1)
            for n in range(1, 9):
                pages.append(base_nm[0] + f'/{base_nm[1][:-4]}/{n}.htm')
            seen_titles = 0
            for pi, pu in enumerate(pages):
                lh = get(pu)
                if not lh:
                    if pi > 0:
                        break
                    continue
                items = re.findall(r'href="([^"]*info/\d+/\d+\.htm)"[^>]*>([\s\S]{0,80}?)</a>', lh)
                stop = False
                for u, t in items:
                    t = re.sub(r'<[^>]+>', '', t).strip()
                    if WANT.search(t) and not EXCL.search(t):
                        u2 = norm(u, pu)
                        arts[u2] = t
                # 若本页最旧日期早于2026-02则停（粗判）
                dates = re.findall(r'20\d{2}[-/年]\d{1,2}[-/月]\d{1,2}', lh)
                if dates:
                    old = min(dates)
                    if old[:4] < '2026' or (old[:4] == '2026' and int(re.search(r'[-/年](\d{1,2})', old).group(1)) < 2):
                        stop = True
                if stop:
                    break
        for u, t in arts.items():
            found[u] = (cname, t)
        print(f'{cname}: cols={len(cols)} arts={len(arts)}')
    with open(os.path.join(RAW, 'crawl_found2.json'), 'w', encoding='utf-8') as f:
        json.dump(found, f, ensure_ascii=False, indent=1)
    print('TOTAL:', len(found))


if __name__ == '__main__':
    crawl()
