#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""福建农林大学(10389) 2026 复录比：学院级爬虫（curl 版，fafu 全站对 Python TLS 握手失败）。
遍历学院子站首页+列表页，收集 2026「复试名单/复试成绩/一志愿拟录取」文章及附件。
"""
import os, re, sys, json, subprocess

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '福建农林大学')

CANDIDATES = {
    '农学院': 'nxy', '植物保护学院': 'zbxy', '园艺学院': 'yyxy', '林学院': 'lxy',
    '动物科学学院': 'dkxy', '蜂学与生物医药学院': 'fxy', '食品科学学院': 'spxy',
    '材料工程学院': 'clxy', '交通与土木工程学院': 'jtxy', '机电工程学院': 'jdxy',
    '计算机与信息学院': 'jsjxy', '经济与管理学院': 'jgxy', '公共管理与法学院': 'ggxy',
    '马克思主义学院': 'mksxy', '外国语学院': 'wgyxy', '生命科学学院': 'skxy',
    '资源与环境学院': 'zyhjxy', '风景园林与艺术学院': 'ysylxy', '海洋学院': 'hyxy',
    '安溪茶学院': 'axcxy', '国际菌草学院': 'gjjcxy', '海峡联合研究院': 'hxlhyjy',
    '乡村振兴学院': 'xczxxy', '戴尔豪西大学联合学院': 'dexy', '国际学院': 'gjxy',
}

WANT = re.compile(r'(复试名单|复试成绩|复试结果|一志愿.{0,6}拟录取|拟录取名单)')
EXCL = re.compile(r'(调剂|推免|博士|细则|办法|方案|安排|加分|政审|体检|公示期|专项|少干|骨干|士兵)')


def curl(url, out=None, timeout=40):
    cmd = ['curl', '-skL', '--max-time', str(timeout), url]
    if out:
        cmd += ['-o', out]
        r = subprocess.run(cmd, capture_output=True)
        return out if r.returncode == 0 else None
    r = subprocess.run(cmd, capture_output=True)
    return r.stdout if r.returncode == 0 else None


def crawl():
    found = {}
    for cname, sub in CANDIDATES.items():
        home = f'https://{sub}.fafu.edu.cn/'
        d = curl(home)
        if not d or len(d) < 2000:
            print(f'{cname}({sub}) FAIL')
            continue
        h = d.decode('utf-8', 'ignore')
        save = os.path.join(RAW, f'crawl_home_{sub}.html')
        open(save, 'w', encoding='utf-8').write(h)
        list_links = set()
        n0 = 0
        for m in re.finditer(r'href="([^"]+)"[^>]*>([^<]{0,50})<', h):
            u, t = m.group(1), m.group(2).strip()
            if u.startswith('/'):
                u = home.rstrip('/') + u
            elif not u.startswith('http'):
                u = home.rstrip('/') + '/' + u
            if re.search(r'(list\.htm|/\d{4,5}/?$)', u) and sub + '.fafu.edu.cn' in u:
                list_links.add(u)
            if re.search(r'page\.htm', u) and WANT.search(t) and not EXCL.search(t) and '2026' in t:
                found[u] = (cname, t); n0 += 1
        # 列表页（限6个）
        for lu in list(list_links)[:6]:
            d2 = curl(lu)
            if not d2:
                continue
            lh = d2.decode('utf-8', 'ignore')
            open(os.path.join(RAW, f'crawl_list_{sub}_{abs(hash(lu))%99999}.html'), 'w', encoding='utf-8').write(lh)
            for m in re.finditer(r'<a[^>]+href="([^"]*page\.htm)"[^>]*\stitle=[\'"]([^\'"]+)[\'"]', lh):
                u, t = m.group(1), m.group(2).strip()
                if u.startswith('/'):
                    u = home.rstrip('/') + u
                if WANT.search(t) and not EXCL.search(t) and '2026' in t:
                    found[u] = (cname, t)
        print(f'{cname}({sub}): lists={len(list_links)} articles={sum(1 for v in found.values() if v[0]==cname)}')
    with open(os.path.join(RAW, 'crawl_found.json'), 'w', encoding='utf-8') as f:
        json.dump(found, f, ensure_ascii=False, indent=1)
    print('TOTAL:', len(found))


if __name__ == '__main__':
    crawl()
