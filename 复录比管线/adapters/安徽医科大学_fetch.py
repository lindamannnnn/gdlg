#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安医大：从复试录取公开公示总页抓各培养单位 复试名单/拟录取 页面与附件。"""
import sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source, RAW_DIR

_orig_save = save_raw
def save_raw(school, filename, data):  # 先建子目录
    os.makedirs(os.path.join(RAW_DIR, school, os.path.dirname(filename) or '.'), exist_ok=True)
    return _orig_save(school, filename, data)

SCHOOL = '安徽医科大学'
BASE_H = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                           '原始件', SCHOOL, 'page_公示总页.html'), encoding='utf-8').read()

def unit_rows():
    m = re.search(r'培养单位代码.*', BASE_H, re.S)
    seg = m.group(0)
    rows = re.findall(r'<tr[\s\S]*?</tr>', seg)
    out = []
    for r in rows:
        cells = re.findall(r'<t[dh][\s\S]*?</t[dh]>', r)
        texts = [re.sub(r'<[^>]+>|\s+', '', c) for c in cells]
        links = re.findall(r'href="([^"]+)"', r)
        # 找形如 [序号, 代码, 名称, 电话] 的行
        idx = None
        for i, t in enumerate(texts):
            if re.fullmatch(r'\d{3}', t or ''):
                idx = i
                break
        if idx is None or not links:
            continue
        code = texts[idx]
        name = texts[idx + 1] if idx + 1 < len(texts) else ''
        out.append({'code': code, 'name': name, 'links': sorted(set(links))})
    return out

def is_list_page(u):
    return bool(re.search(r'(list|nav|channel|public\.php|kyjx|zs\.htm|showList|list_\d+)', u, re.I)) and not re.search(r'(articleInfo|page\.htm|info_|show\.php|ShowNews|/info/|col\d+/\d+|list/\d+/\d+)', u, re.I)

ART_KEY = re.compile(r'(2026|26年)')
ART_KEY2 = re.compile(r'复试名单|拟录取|复试结果|复试成绩|录取名单')

def norm_url(u, base):
    if u.startswith('//'):
        return 'https:' + u
    if u.startswith('/'):
        from urllib.parse import urlparse
        p = urlparse(base)
        return f'{p.scheme}://{p.netloc}{u}'
    if not u.startswith('http'):
        b = base.rsplit('/', 1)[0]
        while u.startswith('../'):
            u = u[3:]; b = b.rsplit('/', 1)[0]
        return b + '/' + u
    return u

def main():
    units = unit_rows()
    print('units:', len(units))
    manifest = []
    for un in units:
        code, name = un['code'], un['name']
        udir = f'{code}{name}'
        arts, lists = [], []
        for l in un['links']:
            (lists if is_list_page(l) else arts).append(l)
        # 抓 article 页
        for l in arts:
            fn = f'{udir}/art_{re.sub(r"[^0-9A-Za-z]", "_", l)[-60:]}.html'
            try:
                h = fetch(l, timeout=30, retries=1).decode('utf-8', 'ignore')
                save_raw(SCHOOL, fn, h)
                title = re.search(r'<title>(.*?)</title>', h, re.S)
                title = re.sub(r'\s+', '', title.group(1)) if title else ''
                manifest.append({'unit': udir, 'kind': 'article', 'url': l, 'file': fn, 'title': title})
                print(' ART', udir, title[:40])
            except Exception as e:
                print(' ARTFAIL', udir, l[:70], str(e)[:50])
        # 抓 list 页 → 找 2026 复试/拟录取文章
        for l in lists:
            try:
                h = fetch(l, timeout=30, retries=1).decode('utf-8', 'ignore')
            except Exception as e:
                print(' LISTFAIL', udir, l[:70], str(e)[:50])
                continue
            save_raw(SCHOOL, f'{udir}/list_{re.sub(r"[^0-9A-Za-z]", "_", l)[-50:]}.html', h)
            cnt = 0
            for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', h):
                u, t = m.group(1), re.sub(r'<[^>]+>|\s+', ' ', m.group(2)).strip()
                t = re.sub(r'\s+', '', t)
                if ART_KEY.search(t) and ART_KEY2.search(t) and ('拟录取' in t or '复试' in t):
                    if '实施细则' in t or '调剂细则' in t or '方案' in t or '办法' in t or '名单公示' in t and '拟录取' not in t and '复试' not in t:
                        pass
                    u2 = norm_url(u, l)
                    fn = f'{udir}/lst_{re.sub(r"[^0-9A-Za-z]", "_", u2)[-60:]}.html'
                    try:
                        h3 = fetch(u2, timeout=30, retries=1).decode('utf-8', 'ignore')
                        save_raw(SCHOOL, fn, h3)
                        manifest.append({'unit': udir, 'kind': 'list_article', 'url': u2, 'file': fn, 'title': t})
                        cnt += 1
                        print('  LART', udir, t[:46])
                    except Exception as e:
                        print('  LARTFAIL', udir, u2[:70], str(e)[:40])
            print(' LIST', udir, l[:60], '->', cnt, 'articles')
    out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '输出', SCHOOL)
    os.makedirs(out, exist_ok=True)
    json.dump({'units': units, 'manifest': manifest},
              open(os.path.join(out, 'fetch_manifest.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    log_source(SCHOOL, ['[fetch] 公示总页 https://yjsxy.ahmu.edu.cn/2026/0329/c7773a197877/page.htm',
                        f'units={len(units)} articles={len(manifest)}'])

if __name__ == '__main__':
    main()
