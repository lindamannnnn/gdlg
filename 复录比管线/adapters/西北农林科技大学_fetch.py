# -*- coding: utf-8 -*-
"""西北农林科技大学 2026 复录比推算 · 抓取+结构检查（迁移号 0161）
学院级「复试成绩及拟录取情况汇总表/名单」双端 PDF。
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source, parse_any

SCHOOL = '西北农林科技大学'

PAGES = [
    ('化学与药学院', 'https://hxyyxy.nwafu.edu.cn/yjsjy/yjszsB/a2d99f849a734cdb9e55ef004fb00fdb.htm'),
    ('信息工程学院', 'https://cie.nwafu.edu.cn/dtytz/tzgg/2b238d2f32554a1a804ea1fcffa9ad91.htm'),
    ('风景园林艺术学院', 'https://ylxy.nwafu.edu.cn/tzgg/aabce4b6847f47c2be01e8e826297e60.htm'),
    ('资源环境学院_一志愿', 'https://zhxy.nwafu.edu.cn/tzgg/c3f0fb09c92f48b0bc70973e54613fed.htm'),
    ('资源环境学院_调剂', 'https://zhxy.nwafu.edu.cn/tzgg/b47c159f39124bf98d940348a66463ef.htm'),
    ('生命科学学院_调剂', 'https://life.nwsuaf.edu.cn/yjsjy/zsjy/dfed36c7903f49229607a3f7bae76b23.htm'),
    ('食品科学与工程学院', 'https://food.nwafu.edu.cn/jyjx/yjsjy/yjszsyj/d9ff59cb96844907b3f03726513c2bfb.htm'),
    ('动物医学院', 'https://dyxy.nwafu.edu.cn/gsl/96b28cffcec943e881920e84cf2ac0db.htm'),
    ('植物保护学院_复试名单', 'https://ppc.nwafu.edu.cn/tzgg/d1dba6de05d34ec0b6c62aaed577154a.htm'),
]

PDFS = [
    ('林学院_一志愿', 'https://cf.nwafu.edu.cn/pub/lxy/docs/2026-03/70fe0c84f7d94fb2ae9050df847202db.pdf'),
    ('林学院_调剂', 'https://cf.nwsuaf.edu.cn/docs/2026-04/b4197b58215b4ea7afc889efb4a1b38b.pdf'),
    ('机械与电子工程学院_调剂', 'https://cmee.nwafu.edu.cn/docs/2026-04/7d0084f3b5f44c53b06ccfd96f05a536.pdf'),
]


def main():
    report = {}
    links_log = []
    for college, url in PAGES:
        try:
            html = fetch(url).decode('utf-8', 'ignore')
        except Exception as e:
            report[college] = {'error': str(e)}
            print('FAIL page', college, e)
            continue
        save_raw(SCHOOL, f'page_{college}.html', html)
        links = re.findall(r'(?:href|src)="([^"]+\.(?:pdf|xlsx?)(?:\?[^"]*)?)"', html, re.I)
        info = []
        for j, lk in enumerate(links):
            if lk.startswith('/'):
                lk = 'https://' + re.sub(r'^https?://', '', url).split('/')[0] + lk
            elif not lk.startswith('http'):
                lk = url.rsplit('/', 1)[0] + '/' + lk
            try:
                data = fetch(lk, referer=url)
            except Exception as e:
                info.append({'url': lk, 'error': str(e)})
                continue
            ext = '.pdf' if data[:4] == b'%PDF' else ('.xlsx' if data[:2] == b'PK' else None)
            if not ext:
                continue
            fn = f'{college}_{j:02d}{ext}'
            save_raw(SCHOOL, fn, data)
            links_log.append(f'{lk}\t{fn}')
            tables = parse_any(os.path.join('原始件', SCHOOL, fn))
            info.append({'file': fn, 'tables': len(tables),
                         'head': [[' / '.join(r)[:100] for r in t[:2]] for t in tables[:2]]})
        report[college] = info
        print(college, 'attachments:', len(info))
    for college, url in PDFS:
        try:
            data = fetch(url)
        except Exception as e:
            report[college] = {'error': str(e)}
            continue
        fn = f'{college}.pdf'
        save_raw(SCHOOL, fn, data)
        links_log.append(f'{url}\t{fn}')
        tables = parse_any(os.path.join('原始件', SCHOOL, fn))
        report[college] = [{'file': fn, 'tables': len(tables),
                            'head': [[' / '.join(r)[:100] for r in t[:2]] for t in tables[:2]]}]
        print(college, 'tables:', len(tables))
    log_source(SCHOOL, links_log)
    json_path = os.path.join('输出', SCHOOL, '结构检查.json')
    os.makedirs(os.path.dirname(json_path), exist_ok=True)
    json.dump(report, open(json_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('report ->', json_path)


if __name__ == '__main__':
    main()
