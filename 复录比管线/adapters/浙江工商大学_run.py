#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""浙江工商大学 2026 复录比推算 adapter（路线 c：一志愿复试名单 + 一志愿拟录取名单，MIG_NO=74）。

来源：研招网 yjszs.zjgsu.edu.cn 集中公示（公示期后文章页已下架，_upload 附件 PDF 仍可下载）：
  复试名单页   https://yjszs.zjgsu.edu.cn/2026/0328/c469a221003/page.htm  (26 个学院 PDF)
  拟录取名单页 https://yjszs.zjgsu.edu.cn/2026/0331/c469a221117/page.htm  (31 个 PDF)
  001 拟录取一批挂在 MBA 学院站 mbaxy.zjgsu.edu.cn。
名单格式统一：
  复试  = 准考证号/姓名/专业代码/专业名称/培养方式/各单科/总分/备注
  拟录取= 序号/准考证号/姓名/专业代码/专业名称/培养方式/初试/复试/总成绩/备注
一志愿名单考生编号均 10353 前缀 → 天然无调剂；推免另有名单不在此口径内。
未找到的附件（搜索引擎逐条枚举后仍缺）记入 problems，相关学院不出组。
"""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pipeline
from pipeline import fetch, save_raw, log_source, parse_pdf_tables, aggregate, verify, emit_migration, out_json

SCHOOL = '浙江工商大学'
CODE = '10353'
MIG_NO = 74

FS = 'https://yjszs.zjgsu.edu.cn/_upload/article/files/78/7a/f7c8247c43c9b458021e7e35e976'
LQ = 'https://yjszs.zjgsu.edu.cn/_upload/article/files/a3/2c/4870f2a245b4a012c0c127dbcd6c'
MB = 'https://mbaxy.zjgsu.edu.cn/_upload/article/files/f4/f1/5eae6e414b94a953cc9881a0ccf1'

# (college, kind, url, tag)
FILES = [
    # ---- 复试（78/7a 目录）----
    ('工商管理学院(MBA学院)', '复试', f'{FS}/a47c2feb-0b03-43c2-b778-54710c1933dd.pdf', 'f_001_1'),
    ('工商管理学院(MBA学院)', '复试', f'{FS}/bb3c89f8-9438-431d-bebb-57d05806278d.pdf', 'f_001_2'),
    ('经济学院', '复试', f'{FS}/2191976b-739c-4763-927a-12fb34d4e6c6.pdf', 'f_002'),
    ('金融学院(浙商资产管理学院)', '复试', f'{FS}/6b11fb0a-f730-4b17-a664-75440460640f.pdf', 'f_003'),
    ('统计与数据科学学院', '复试', f'{FS}/80f18b8f-7f0a-44a3-bd99-c5fc5b48d58b.pdf', 'f_004'),
    ('会计学院', '复试', f'{FS}/f95ddfcc-39b8-4680-ae3d-3ea86cb8a6b3.pdf', 'f_005_1'),
    ('会计学院', '复试', f'{FS}/c770180f-6914-416a-aabd-0d60f0156cce.pdf', 'f_005_2'),
    ('法学院(知识产权学院)', '复试', f'{FS}/ca9709b8-57fc-45a8-b528-b5a221c33c53.pdf', 'f_007_1'),
    ('法学院(知识产权学院)', '复试', f'{FS}/5501ce87-f909-43cf-b89a-7abc69134f93.pdf', 'f_007_2'),
    ('食品与生物工程学院', '复试', f'{FS}/eaea0dd1-9fce-4e3a-9636-3d6b146057de.pdf', 'f_008'),
    ('信息与电子工程学院', '复试', f'{FS}/289a0915-4339-4b21-9cff-dd49edde5798.pdf', 'f_009'),
    ('计算机科学与技术学院', '复试', f'{FS}/7a061230-9791-43eb-854e-3cf30a424bc2.pdf', 'f_010'),
    ('马克思主义学院', '复试', f'{FS}/431db255-fc7c-497d-a4d1-92dd21ac62b4.pdf', 'f_011'),
    ('公共管理学院', '复试', f'{FS}/f99dcaf1-6724-440f-a47e-4db5023e8a68.pdf', 'f_012_2'),
    ('外国语学院', '复试', f'{FS}/ab8d37d0-98d4-4094-aaa6-b7edd186b555.pdf', 'f_013_2'),
    ('东方语言与哲学学院', '复试', f'{FS}/22375f7b-4ccf-4bb9-ba3c-21205ac5d490.pdf', 'f_014_1'),
    ('东方语言与哲学学院', '复试', f'{FS}/f9651dc0-5438-40c8-9bcd-b5aab9b2e48f.pdf', 'f_014_2'),
    ('艺术设计学院', '复试', f'{FS}/98cb7bdd-24f8-4383-9494-0f7f58f4f85c.pdf', 'f_015'),
    ('环境科学与工程学院', '复试', f'{FS}/98230f27-95ec-464c-a7bd-47c53e0c6498.pdf', 'f_016'),
    ('人文学院', '复试', f'{FS}/30cb26c9-13e1-4584-9c44-5b14c8c5d66e.pdf', 'f_017'),
    ('管理工程与电子商务学院(跨境电商学院)', '复试', f'{FS}/4a9a71ef-58f5-4c98-af60-7bb1dac933f7.pdf', 'f_020'),
    # ---- 拟录取（a3/2c 目录；001 在 mbaxy 站）----
    ('工商管理学院(MBA学院)', '拟录取', f'{MB}/06eb9c7e-4d52-41c8-8588-12435f50c311.pdf', 'l_001_1'),
    ('经济学院', '拟录取', f'{LQ}/19f8d380-c35a-41e5-b0e8-95be0852e09e.pdf', 'l_002'),
    ('统计与数据科学学院', '拟录取', f'{LQ}/1066075d-f7b8-48f5-9f90-a62a0a14ce71.pdf', 'l_004'),
    ('会计学院', '拟录取', f'{LQ}/a45bc077-8a4a-4365-8254-38e03fc73b3a.pdf', 'l_005'),
    ('旅游与城乡规划学院', '拟录取', f'{LQ}/6f372da6-1034-4dbe-9928-7d984e0878d9.pdf', 'l_006'),
    ('法学院(知识产权学院)', '拟录取', f'{LQ}/3060eb5a-b43e-4536-bd04-531df2323b17.pdf', 'l_007_1'),
    ('法学院(知识产权学院)', '拟录取', f'{LQ}/452b2eb9-d521-4abd-9dff-32d52a5b07e0.pdf', 'l_007_2'),
    ('食品与生物工程学院', '拟录取', f'{LQ}/3c164243-5a9b-450f-9d37-bce6a54e6b4e.pdf', 'l_008'),
    ('食品与生物工程学院', '拟录取', f'{LQ}/7c31c180-8154-476e-b645-3beb51ac2582.pdf', 'l_008_b'),
    ('信息与电子工程学院', '拟录取', f'{LQ}/ff6c93e0-8edf-42a6-a715-4885b677bcb2.pdf', 'l_009'),
    ('计算机科学与技术学院', '拟录取', f'{LQ}/b83581f1-9c79-4866-ba58-abaf39d4e16f.pdf', 'l_010'),
    ('计算机科学与技术学院', '拟录取', f'{LQ}/86ebc054-0e56-414c-a99b-c08b595765e4.pdf', 'l_010_b'),
    ('马克思主义学院', '拟录取', f'{LQ}/4c341874-b42b-4b74-8359-4bd15993f2b7.pdf', 'l_011'),
    ('公共管理学院', '拟录取', f'{LQ}/8940ede3-811e-47d3-a428-f3cf919db2b0.pdf', 'l_012_1'),
    ('公共管理学院', '拟录取', f'{LQ}/bcb7b50d-6767-4196-b68b-aa9a9fa670a8.pdf', 'l_012_2'),
    ('公共管理学院', '拟录取', f'{LQ}/74366fbf-cb0e-4138-a9bc-7d677a7fbabe.pdf', 'l_012_b'),
    ('外国语学院', '拟录取', f'{LQ}/0a26598a-6250-413b-beea-3f1560d3a0ad.pdf', 'l_013_1'),
    ('东方语言与哲学学院', '拟录取', f'{LQ}/91211918-1da2-402e-98ed-6290a0617026.pdf', 'l_014_1'),
    ('东方语言与哲学学院', '拟录取', f'{LQ}/82c98734-823a-47ca-acb3-b9872053d924.pdf', 'l_014_2'),
    ('艺术设计学院', '拟录取', f'{LQ}/877b01fa-dbd9-4eb3-9db3-2344f0fe80e8.pdf', 'l_015'),
    ('环境科学与工程学院', '拟录取', f'{LQ}/d38d5afb-5c21-4018-8136-02a87b3bf899.pdf', 'l_016'),
    ('环境科学与工程学院', '拟录取', f'{LQ}/3e4afe2d-bc81-4b74-951e-bb08e72c4f61.pdf', 'l_016_b'),
    ('人文学院', '拟录取', f'{LQ}/a2f3d073-7da2-41b6-bb3b-9580273338ac.pdf', 'l_017_b'),
    ('管理工程与电子商务学院(跨境电商学院)', '拟录取', f'{LQ}/2531182f-489b-441f-89bc-93ddd006260e.pdf', 'l_020_1'),
    ('管理工程与电子商务学院(跨境电商学院)', '拟录取', f'{LQ}/6ee498f8-180f-4c29-a7c0-c6448ec07525.pdf', 'l_020_2'),
    ('未来传播学院', '拟录取', f'{LQ}/e99e7efd-0fd0-4d5f-95a1-321e365cc55d.pdf', 'l_023'),
]

MISSING = [
    '复试缺附件：旅游与城乡规划学院、公共管理学院(第一批)、外国语学院(第一批)、英贤慈善学院、未来传播学院',
    '拟录取缺附件：工商管理学院(MBA学院)(第二批+补充公示)、金融学院(浙商资产管理学院)、外国语学院(第二批)、人文学院(正式批,仅补充公示)、英贤慈善学院',
]

CAND = re.compile(r'^\d{14,15}$')


def parse_list_pdf_text(path, college, kind):
    """无框线 PDF 回退：get_text('words') 按 y 聚行、x 排序，
    定位准考证号列后依次取 姓名/专业代码/专业名称/培养方式。"""
    import pymupdf
    rows = []
    doc = pymupdf.open(path)
    for page in doc:
        words = page.get_text('words')
        lines = {}
        for x0, y0, x1, y1, w, *_ in words:
            key = round(y0 / 4)
            lines.setdefault(key, []).append((x0, w))
        for key in sorted(lines):
            ws = [w for _, w in sorted(lines[key])]
            ci = next((i for i, w in enumerate(ws) if CAND.match(w)), None)
            if ci is None:
                continue
            cand = ws[ci]
            rest = ws[ci + 1:]
            if len(rest) < 4:
                continue
            name = rest[0]
            code = rest[1] if re.match(r'^\d{5,6}$', rest[1]) else ''
            k = 2 if code else 1
            major_parts = []
            direction = ''
            for w in rest[k:]:
                if '全日制' in w:
                    direction = '非全日制' if '非' in w else '全日制'
                    break
                major_parts.append(w)
            major = ''.join(major_parts)
            if not name or name == '姓名':
                continue
            rows.append({
                'college': college, 'code': code, 'major': major,
                'direction': direction, 'cand': cand, 'name': name,
                'kind': kind, 'note': '',
            })
    return rows


def parse_list_pdf(path, college, kind):
    """统一解析两种名单表格 → 标准行（find_tables 失败时回退文本解析）。"""
    rows = []
    for pno, tab in parse_pdf_tables(path):
        # 找表头
        hdr_i, hdr = None, None
        for i, r in enumerate(tab[:5]):
            joined = ''.join(r)
            if '准考证号' in joined and '姓名' in joined:
                hdr_i, hdr = i, r
                break
        if hdr is None:
            continue
        col = {}
        for j, h in enumerate(hdr):
            h = (h or '').replace('\n', '')
            if '准考证号' in h or '考生编号' in h:
                col['cand'] = j
            elif h == '姓名':
                col['name'] = j
            elif '专业代码' in h:
                col['code'] = j
            elif '专业名称' in h:
                col['major'] = j
            elif '培养方式' in h:
                col['direction'] = j
            elif '备注' in h:
                col['note'] = j
        if 'cand' not in col or 'name' not in col:
            continue
        for r in tab[hdr_i + 1:]:
            def cell(k):
                j = col.get(k)
                return (r[j] or '').replace('\n', '').strip() if j is not None and j < len(r) else ''
            cand = cell('cand')
            name = cell('name')
            if not CAND.match(cand) or not name or name == '姓名':
                continue
            rows.append({
                'college': college,
                'code': cell('code'),
                'major': cell('major'),
                'direction': cell('direction'),
                'cand': cand, 'name': name,
                'kind': kind, 'note': cell('note'),
            })
    if not rows:
        rows = parse_list_pdf_text(path, college, kind)
    return rows


def main():
    all_rows, got, problems = [], [], []
    for college, kind, url, tag in FILES:
        fn = f'zjgsu_{tag}.pdf'
        raw_path = os.path.join(pipeline.RAW_DIR, SCHOOL, fn)
        if os.path.exists(raw_path) and os.path.getsize(raw_path) > 500:
            data = open(raw_path, 'rb').read()
        else:
            try:
                data = fetch(url)
            except Exception as e:
                problems.append(f'下载失败 {tag} {college}{kind}: {e}')
                print(f'  [下载失败] {tag} {e}')
                continue
            if not data.startswith(b'%PDF'):
                problems.append(f'非PDF {tag} {college}{kind} ({data[:20]!r})')
                print(f'  [非PDF] {tag}')
                continue
            save_raw(SCHOOL, fn, data)
        rs = parse_list_pdf(raw_path, college, kind)
        got.append((tag, college, kind, len(rs)))
        print(f'  {tag:10s} {college:22s} {kind}: {len(rs)}')
        if not rs:
            problems.append(f'解析0行 {tag} {college}{kind}')
        all_rows.extend(rs)

    problems.extend(MISSING)
    agg = aggregate(all_rows, CODE)
    # 红线：ratio>=1.0 —— 统考录取>复试的组不出，记 problems
    drop = []
    for k, a in agg.items():
        tk = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tk > a['fushi']:
            drop.append(k)
            problems.append(f'录取({tk})>复试({a["fushi"]}) 丢弃: {k[0]}/{k[1]}{k[2]}/{k[3]}（名单缺批次）')
    for k in drop:
        del agg[k]

    vp, rep = verify(agg, SCHOOL)
    problems.extend(vp)
    for ln in rep:
        print(ln)
    print(f'组数: {len(agg)}')
    for (college, code, major, direction), a in sorted(agg.items()):
        tk = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] and tk > 0:
            print(f'  {college:24s} {code:7s} {major:14s} {direction:4s} 复试{a["fushi"]:4d} 录{tk:4d} 比{a["fushi"]/tk:.2f}')

    source_meta = {
        'site': 'yjszs.zjgsu.edu.cn',
        'label': '2026年硕士研究生一志愿复试名单+一志愿拟录取名单（集中公示附件PDF，公示页已下架）',
        'article_url': 'https://yjszs.zjgsu.edu.cn/2026/0328/c469a221003/page.htm ; https://yjszs.zjgsu.edu.cn/2026/0331/c469a221117/page.htm',
        'title': '浙江工商大学2026年硕士研究生一志愿复试名单 / 一志愿拟录取名单',
        'file': f'{len(FILES)}个学院名单PDF(直链)',
    }
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO,
                             scope_extra='一志愿名单口径(不含调剂,推免另有名单)；部分学院名单批次缺失见problems')
    print('migration:', path, n, '行')
    log_source(SCHOOL, [
        '一志愿复试名单页(已下架): https://yjszs.zjgsu.edu.cn/2026/0328/c469a221003/page.htm',
        '一志愿拟录取名单页(已下架): https://yjszs.zjgsu.edu.cn/2026/0331/c469a221117/page.htm',
        f'附件直链 {len(FILES)} 个（_upload 目录，不下架）',
        '缺失附件: ' + '；'.join(MISSING),
    ])
    out_json(SCHOOL, {'problems': problems, 'got': got,
                      'groups': {str(k): {kk: (vv if not isinstance(vv, set) else len(vv)) for kk, vv in v.items() if kk != 'names'}
                                 for k, v in agg.items()}}, name='聚合.json')
    print('PROBLEMS:')
    for p in problems:
        print(' -', p)


if __name__ == '__main__':
    main()
