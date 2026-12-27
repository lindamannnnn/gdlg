#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""福建农林大学(10389) 2026 复录比：学院级爬虫 v2（curl 版）。
修复：单引号 href、title 在 href 前、列名筛选（研究生/招生/通知/公告栏目优先）、分页 list2.htm。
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
    '乡村振兴学院': 'xczxxy', '国际学院': 'gjxy',
}

WANT = re.compile(r'(复试名单|复试成绩|复试结果|一志愿.{0,8}拟录取|硕士.{0,10}拟录取|拟录取名单)')
EXCL = re.compile(r'(调剂|推免|博士|细则|办法|方案|安排|加分|政审|体检|专项|少干|骨干|士兵|特色培养班|实验班|免试|保研|本科)')
COLWANT = re.compile(r'(研究生|招生|硕士|通知|公告)')
A_RE = re.compile(r"<a\b([^>]{0,400})>(.*?)</a>", re.S | re.I)
HREF_RE = re.compile(r"href=['\"]([^'\"]+)['\"]", re.I)
TITLE_RE = re.compile(r"title=['\"]([^'\"]+)['\"]", re.I)
TAG_RE = re.compile(r'<[^>]+>')


def curl(url, timeout=40):
    r = subprocess.run(['curl', '-skL', '--max-time', str(timeout), url], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def absurl(u, home):
    if u.startswith('//'):
        return 'https:' + u
    if u.startswith('http'):
        return u
    if u.startswith('/'):
        return home.rstrip('/') + u
    return home.rstrip('/') + '/' + u


def anchors(html):
    for m in A_RE.finditer(html):
        attrs, inner = m.group(1), TAG_RE.sub('', m.group(2)).strip()
        hm = HREF_RE.search(attrs)
        if not hm:
            continue
        tm = TITLE_RE.search(attrs)
        title = tm.group(1).strip() if tm else ''
        yield hm.group(1), title or inner, inner


def scan(html, home, cname, found):
    n = 0
    for u, t, inner in anchors(html):
        if not re.search(r'(page\.htm|info/\d+/\d+\.htm)', u):
            continue
        if WANT.search(t) and not EXCL.search(t):
            if '2026' in t or '硕士' in t:
                found[absurl(u, home)] = (cname, t)
                n += 1
    return n


def crawl():
    found = {}
    for cname, sub in CANDIDATES.items():
        home = f'https://{sub}.fafu.edu.cn'
        d = curl(home + '/')
        if not d or len(d) < 2000:
            print(f'{cname}({sub}) HOME_FAIL', flush=True)
            continue
        h = d.decode('utf-8', 'ignore')
        n0 = scan(h, home, cname, found)
        # 找栏目：研究生/招生/通知/公告 类 list 链接
        cols = []
        seen = set()
        for u, t, inner in anchors(h):
            if re.search(r'(/\d+/list\.htm|/list\.htm)', u) and COLWANT.search(t):
                au = absurl(u, home)
                base = re.sub(r'/list\.htm$', '', au)
                if base not in seen and sub + '.fafu.edu.cn' in au:
                    seen.add(base)
                    cols.append(au)
        nl = 0
        for cu in cols[:6]:
            base = re.sub(r'/list\.htm$', '', cu)
            for pg in ['', '2', '3']:
                lu = base + '/list' + pg + '.htm'
                d2 = curl(lu)
                if not d2 or len(d2) < 1500:
                    break
                lh = d2.decode('utf-8', 'ignore')
                # 栏目页过期判定：抓不到 2026 且翻页
                got = scan(lh, home, cname, found)
                nl += 1
                if pg == '' and '2026' not in lh:
                    break
        print(f'{cname}({sub}): home={n0} cols={len(cols)} pages={nl} found={sum(1 for v in found.values() if v[0]==cname)}', flush=True)
    with open(os.path.join(RAW, 'crawl_found.json'), 'w', encoding='utf-8') as f:
        json.dump(found, f, ensure_ascii=False, indent=1)
    print('TOTAL:', len(found), flush=True)


if __name__ == '__main__':
    crawl()
