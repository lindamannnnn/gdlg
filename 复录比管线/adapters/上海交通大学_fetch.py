# -*- coding: utf-8 -*-
"""上海交通大学 2026 复录比推算 · 抓取+结构检查（迁移号 0160）
各学院自发布「复试结果公示」页（双端单表：考生编号+复试成绩+是否拟录取/备注）。
集中公示系统 ga.sjtu.edu.cn 已切到 2027 且需登录，弃用。
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source, parse_any

SCHOOL = '上海交通大学'

SOURCES = [
    {'url': 'https://www.physics.sjtu.edu.cn/yjszs/6008.html', 'college': '物理与天文学院'},
    {'url': 'https://en.smse.sjtu.edu.cn/new/5315', 'college': '材料科学与工程学院'},
    {'url': 'https://soai.sjtu.edu.cn/cn/show/456', 'college': '人工智能学院'},
    {'url': 'https://www.sipa.sjtu.edu.cn/show/6669', 'college': '国际与公共事务学院'},
    {'url': 'https://acem.sjtu.edu.cn/notices/95278.html', 'college': '安泰经济与管理学院'},
    {'url': 'https://www.sugli.sjtu.edu.cn/notice/3085.html', 'college': '中美物流研究院'},
    {'url': 'https://designschool.sjtu.edu.cn/dynamic/notice/detail/69ccb7c8f1a8cf2388a01221', 'college': '设计学院'},
    {'url': 'https://www.aero.sjtu.edu.cn/post/3174', 'college': '航空航天学院'},
    {'url': 'https://www.aero.sjtu.edu.cn/post/3165', 'college': '航空航天学院', 'tag': '复试名单'},
    {'url': 'https://gift.sjtu.edu.cn/storage/gift/web/cn/article/2026/04/07815efad258e4b796abe7c6293c8a8a.pdf', 'college': '溥渊未来技术学院'},
    {'url': 'https://sfl.sjtu.edu.cn/storage/sfl/web/cn/article/2026/04/633387d811127f5c9b9933093e70c104.pdf', 'college': '外国语学院'},
    {'url': 'https://law.sjtu.edu.cn/resource/upload/202604/0403_193822_838.pdf', 'college': '凯原法学院'},
    {'url': 'https://shss.sjtu.edu.cn/Kindeditor/Upload/file/20260330/202603301630410554478.pdf', 'college': '人文学院'},
]

def main():
    report = {}
    for i, src in enumerate(SOURCES):
        url = src['url']
        ext = '.pdf' if url.lower().endswith('.pdf') else '.html'
        fn = f"{src['college']}{('_' + src['tag']) if src.get('tag') else ''}{ext}"
        local = os.path.join('原始件', SCHOOL, fn)
        if not os.path.exists(local):
            try:
                data = fetch(url)
                save_raw(SCHOOL, fn, data)
            except Exception as e:
                report[fn] = {'error': str(e)}
                print('FAIL', url, e)
                continue
        tables = parse_any(local)
        info = []
        for t in tables:
            head = [' / '.join(r)[:120] for r in t[:2]]
            info.append({'rows': len(t), 'head': head})
        report[fn] = {'tables': len(tables), 'info': info}
        print(fn, 'tables=', len(tables))
    log_source(SCHOOL, ['[fetch] ' + s['url'] + ' -> ' + s['college'] for s in SOURCES])
    json_path = os.path.join('输出', SCHOOL, '结构检查.json')
    os.makedirs(os.path.dirname(json_path), exist_ok=True)
    json.dump(report, open(json_path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('report ->', json_path)

if __name__ == '__main__':
    main()
