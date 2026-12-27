# -*- coding: utf-8 -*-
"""南师大 复试名单/拟录取 附件发现爬虫（playwright 绕过 WAF）"""
import json, re, time, sys
from playwright.sync_api import sync_playwright

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'

# 已知复试名单页（搜索发现）
KNOWN_FS = {
    '文学院': 'https://wxy.njnu.edu.cn/info/1105/16006.htm',
    '化学与材料科学学院': 'https://hky.njnu.edu.cn/info/1100/15890.htm',
    '教育科学学院': 'https://jky.njnu.edu.cn/info/1601/31471.htm',
    '海洋科学与工程学院': 'https://hy.njnu.edu.cn/info/1049/12033.htm',
    '法学院': 'https://law.njnu.edu.cn/info/1032/6975.htm',
    '食品与制药工程学院': 'https://spxy.njnu.edu.cn/info/1033/10042.htm',
    '美术学院': 'https://msxy.njnu.edu.cn/info/1049/7912.htm',
    '体育科学学院': 'https://tky.njnu.edu.cn/info/1096/11393.htm',
    '历史文博学院': 'https://lswb.njnu.edu.cn/info/1026/84002.htm',
    '音乐学院': 'https://music.njnu.edu.cn/info/1022/5847.htm',
}
LUQU_ALL = 'https://yjszs.njnu.edu.cn/info/1017/17432.htm'

# 学院子域候选（主页→找含 复试名单 的2026链接；再深入列表页）
SUBS = ['math', 'physics', 'wuli', 'wl', 'computer', 'cec', 'sxy', 'spa', 'marxism', 'marx',
        'psy', 'xl', 'geo', 'dky', 'dlkx', 'smkx', 'life', 'hjxy', 'env', 'xwcm', 'xwcb',
        'dq', 'zdhx', 'jsjy', 'gjy', 'energy', 'wy', 'jky2', 'qhpy', 'jinling', 'jln',
        'in', 'sci', 'auto', 'ee', 'cailiao', 'nxyj', 'skxy', 'sfxy']


def links(pg):
    return pg.eval_on_selector_all(
        'a', 'els=>els.map(e=>[e.href,(e.textContent||"").trim()]).filter(x=>x[1])')


def main():
    found = dict(KNOWN_FS)
    found_luqu = {}
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True)
        ctx = b.new_context(user_agent=UA)
        pg = ctx.new_page()
        # 先摸学院目录页
        for u in ['https://www.njnu.edu.cn/jgsz/yxsz.htm', 'https://www.njnu.edu.cn/jgsz.htm',
                  'https://www.njnu.edu.cn/']:
            try:
                pg.goto(u, timeout=40000)
                time.sleep(2)
                ls = links(pg)
                subs = sorted({re.search(r'https?://([a-z0-9]+)\.njnu\.edu\.cn', h).group(1)
                               for h, t in ls if re.search(r'https?://[a-z0-9]+\.njnu\.edu\.cn', h)})
                if subs:
                    print('目录页子域:', subs)
                    for s in subs:
                        if s not in SUBS:
                            SUBS.append(s)
                    break
            except Exception as e:
                print('目录页失败', u, e)
        # 逐学院主页扫描
        for s in SUBS:
            base = f'https://{s}.njnu.edu.cn/'
            try:
                pg.goto(base, timeout=30000)
                time.sleep(2)
                ls = links(pg)
            except Exception:
                continue
            home_hits = [(h, t) for h, t in ls
                         if re.search(r'复试名单|拟录取名单', t) and '2026' in t and '2027' not in t]
            cand_lists = [h for h, t in ls
                          if re.search(r'通知|公告|研究生|招生', t) and re.search(r'list|index|/\d+\.htm|\.htm$', h)]
            for h, t in home_hits:
                if '复试名单' in t and '硕士' in t:
                    found.setdefault(s, h)
                if '拟录取' in t and '硕士' in t:
                    found_luqu.setdefault(s, h)
            if any(k in str(found.get(s, '')) for k in ['info/']) and s in found:
                continue
            # 进列表页找
            for lu in cand_lists[:4]:
                try:
                    pg.goto(lu if lu.startswith('http') else base.rstrip('/') + '/' + lu.lstrip('/'),
                            timeout=25000)
                    time.sleep(1.5)
                    for h, t in links(pg):
                        if '复试名单' in t and '2026' in t and '调剂' not in t and '2027' not in t:
                            if s not in found:
                                found[s] = h
                        if '拟录取名单' in t and '2026' in t and '2027' not in t:
                            found_luqu.setdefault(s, h)
                except Exception:
                    continue
        # 附件提取: 访问所有复试名单页
        out = {}
        for name, url in list(found.items()):
            try:
                pg.goto(url, timeout=40000)
                time.sleep(3)
                atts = [(h, t) for h, t in links(pg)
                        if re.search(r'download\.jsp|_local|\.pdf|\.xlsx?', h, re.I)
                        and not re.search(r'jpg|jpeg|png|gif', h, re.I)
                        and not re.search(r'审查|承诺|政审|证明|群', t)]
                out[url] = {'college': name, 'attachments': atts}
                print('FS', name, len(atts))
            except Exception as e:
                print('FS页失败', name, e)
        # 全校拟录取页附件
        try:
            pg.goto(LUQU_ALL, timeout=40000)
            time.sleep(4)
            atts = [(h, t) for h, t in links(pg)
                    if re.search(r'download\.jsp|_local|\.pdf', h, re.I)]
            out[LUQU_ALL] = {'college': '__全校拟录取__', 'attachments': atts}
            print('LUQU_ALL', len(atts))
        except Exception as e:
            print('拟录取页失败', e)
        json.dump({'fushi_pages': found, 'luqu_pages': found_luqu, 'attachments': out},
                  open('tmp_dl/njnu_links.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        b.close()


if __name__ == '__main__':
    main()
