#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""内蒙古民族大学(10136) 2026 复录比：学院级爬虫。
研究生院校级公示(info/1083/1494)已撤页，仅存1个21行PDF(管理+临床医学)。
策略：遍历27个学院子站首页+通知公告列表，找2026级「一志愿」复试成绩及拟录取结果类文章，
排除「调剂」批次（保持一志愿口径一致），抓取页面表格与PDF/xlsx附件。
"""
import os, re, sys, json, time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import fetch, save_raw, log_source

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

ART_RE = re.compile(r'/info/\d+/\d+\.htm')
WANT = re.compile(r'(复试成绩|拟录取|复试结果|复试名单)')
EXCL = re.compile(r'(调剂|推免|博士|细则|办法|方案|工作安排|通知$|加分|政审|体检|递补说明)')
DATE2026 = re.compile(r'2026')


def get(url):
    return fetch(url, retries=1).decode('utf-8', 'ignore')


def crawl():
    found = {}   # url -> (college, title)
    for cname, home in COLLEGES.items():
        urls_seen = set()
        try:
            h = get(home)
        except Exception as e:
            print(f'{cname} home FAIL {e}')
            continue
        save_raw(SCHOOL, f'home_{cname}.html', h)
        # 首页文章链接 + 列表页链接
        list_links = set()
        for m in re.finditer(r'href="([^"]+)"[^>]*>([^<]{0,40})<', h):
            u, t = m.group(1), m.group(2).strip()
            if u.startswith('/'):
                u = home.rstrip('/') + u
            elif not u.startswith('http'):
                u = home.rstrip('/') + '/' + u
            if ART_RE.search(u) and WANT.search(t) and not EXCL.search(t):
                found[u] = (cname, t)
            if re.search(r'(tzgg|list|index|xxgg|qyxx|zsxx|yjszs|notices?)\.htm', u) and u not in urls_seen:
                list_links.add(u)
        for lu in list(list_links)[:8]:
            try:
                lh = get(lu)
            except Exception:
                continue
            urls_seen.add(lu)
            save_raw(SCHOOL, f'list_{cname}_{abs(hash(lu))%9999}.html', lh)
            for m in re.finditer(r'href="([^"]*(?:info/\d+/\d+\.htm))"[^>]*(?:title="([^"]*)")?[^>]*>([\s\S]{0,60}?)</a>', lh):
                u = m.group(1)
                t = (m.group(2) or re.sub(r'<[^>]+>', '', m.group(3))).strip()
                if u.startswith('/'):
                    u = home.rstrip('/') + u
                elif not u.startswith('http'):
                    u = lu.rsplit('/', 1)[0] + '/' + u
                if WANT.search(t) and not EXCL.search(t):
                    found[u] = (cname, t)
        print(f'{cname}: found={sum(1 for v in found.values() if v[0]==cname)}')
    with open(os.path.join(RAW, 'crawl_found.json'), 'w', encoding='utf-8') as f:
        json.dump({u: v for u, v in found.items()}, f, ensure_ascii=False, indent=1)
    print('TOTAL articles:', len(found))


if __name__ == '__main__':
    crawl()
