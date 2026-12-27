# -*- coding: utf-8 -*-
"""青岛大学 学院级来源发现: 从 4464 汇总页的学院栏目出发,
翻各学院通知栏目前几页, 找 2026 硕士 复试名单/复试成绩/拟录取 相关文章。"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(BASE, '原始件', '青岛大学', 'page_4464_各学院复试方案.htm')

KW = re.compile(r'(复试.*(名单|成绩|结果|公示))|((拟录取|待录取).*(名单|公示))|(调剂.*复试)')
NEG = re.compile(r'博士|推免|2027|2025|2024|2023|方案|办法|须知|心理|缴费|加分|立功')


def col_pages(url):
    """栏目首页 + 常见分页 (VSB: col.htm, col/1.htm ...)。"""
    yield url
    base = url[:-4] if url.endswith('.htm') else url
    for i in range(1, 4):
        yield f'{base}/{i}.htm'


def main():
    html = open(PAGE, encoding='utf-8').read()
    links = re.findall(r'href="(https?://[^"]+)"[^>]*>点击查看', html)
    print('学院栏目数:', len(links))
    found = {}
    for cu in links:
        host = re.sub(r'https?://', '', cu).split('/')[0]
        hits = []
        for pu in col_pages(cu):
            try:
                h = fetch(pu, timeout=12, retries=0).decode('utf-8', 'ignore')
            except Exception:
                continue
            for m in re.finditer(r'<a[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', h, re.S):
                href, t = m.group(1), re.sub(r'<[^>]+>|\s+', '', m.group(2))
                if not t or len(t) < 8:
                    # 试 title 属性
                    tm = re.search(r'title=["\']([^"\']+)["\']', m.group(0))
                    t = tm.group(1) if tm else t
                if KW.search(t) and not NEG.search(t):
                    if href.startswith('/'):
                        href = f'https://{host}{href}'
                    elif not href.startswith('http'):
                        href = pu.rsplit('/', 1)[0] + '/' + href
                    hits.append((t[:60], href))
        if hits:
            found[cu] = hits
            print('==', cu)
            for t, u in hits:
                print('   ', t, '->', u[:100])
    out = os.path.join(BASE, '原始件', '青岛大学', 'discover.json')
    json.dump(found, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('saved', out, '学院命中数:', len(found))


if __name__ == '__main__':
    main()
