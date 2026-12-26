#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""华南理工大学 2026 复录比推算（路线 c：学院复试名单 + 校级拟录取扫描件 OCR）。

复试端：各学院 2026-03 复试名单公示页/直链 PDF/XLSX（考号后5位，来源一志愿公示直接信任）。
录取端：校级《2026年拟录取硕士研究生名单公示(按考生编号排序,不含应届推免)》113页扫描件，
        RapidOCR 离线识别（tmp_dl/scut_ocr.jsonl），考号前5位=10561 为一志愿统考录取，
        备注含少干/士兵剔除。
"""
import os, re, sys, time, json
from urllib.parse import urljoin

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import (fetch, save_raw, log_source, parse_any, verify,
                      emit_migration, out_json)

SCHOOL = '华南理工大学'
CODE = '10561'
MIG_NO = 64
RAW = os.path.join(BASE, '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)
problems, source_lines = [], []

SPECIAL = re.compile(r'少干|少数民族骨干|士兵|退役|单独考试|单考|立功|强军|推免')
DROP_ATT = re.compile(r'方案|须知|流程|双选|试卷|交通|指南|调剂|港澳台|推免|单考|递补办法|承诺书|监督')

# (college_label, url, kind)  kind: page=抓取附件, file=直接名单文件
SOURCES = [
    ('机械与汽车工程学院', 'https://www2.scut.edu.cn/smae/2026/0320/c20808a620718/page.htm', 'page'),
    ('机械与汽车工程学院', 'https://www2.scut.edu.cn/smae/2026/0323/c20808a621007/page.htm', 'page'),
    ('建筑学院', 'https://www2.scut.edu.cn/architecture/2025/0324/c35411a581926/page.htm', 'page'),
    ('土木与交通学院', 'https://www2.scut.edu.cn/jtxy/2026/0316/c35311a620148/page.htm', 'page'),
    ('电子与信息学院', 'https://www2.scut.edu.cn/ee/2026/0316/c35986a620118/page.htm', 'page'),
    ('电力学院', 'https://www2.scut.edu.cn/ep/2026/0318/c5226a620515/page.htm', 'page'),
    ('自动化科学与工程学院', 'https://www2.scut.edu.cn/automation/2026/0318/c36610a620539/page.htm', 'page'),
    ('材料科学与工程学院', 'https://www2.scut.edu.cn/materials/2026/0319/c22972a620657/page.htm', 'page'),
    ('化学与化工学院', 'https://www2.scut.edu.cn/ce/2026/0319/c40628a620626/page.htm', 'page'),
    ('食品科学与工程学院', 'https://www2.scut.edu.cn/sp/2026/0316/c40086a620152/page.htm', 'page'),
    ('轻工科学与工程学院', 'https://www2.scut.edu.cn/qgkxygc/2026/0318/c13083a620530/page.htm', 'page'),
    ('数学学院', 'https://www2.scut.edu.cn/math/2026/0317/c14433a620483/page.htm', 'page'),
    ('物理与光电学院', 'https://www2.scut.edu.cn/physics/2026/0316/c14001a620123/page.htm', 'page'),
    ('马克思主义学院', 'https://www2.scut.edu.cn/politics/2026/0318/c23348a620587/page.htm', 'page'),
    ('工商管理学院', 'https://cnsba.scut.edu.cn/2026/0315/c24701a620084/page.htm', 'page'),
    ('工商管理学院', 'https://mba.cnsba.scut.edu.cn/_upload/article/files/9b/26/f59fca8942adb7fd171ca9001bb7/dc00ce8f-3d2b-47d1-9fd8-e1ab2a276ff1.pdf', 'file'),
    ('工商管理学院', 'https://mba.cnsba.scut.edu.cn/_upload/article/files/9b/26/f59fca8942adb7fd171ca9001bb7/05d6ea62-a321-46da-88ea-8a8fbb053716.pdf', 'file'),
    ('工商管理学院', 'https://mem.cnsba.scut.edu.cn/_upload/article/files/34/32/9cec5d7e46d6b1d25a1866f573a0/a7b8d1dc-a238-4100-8f2c-fa3df7246431.pdf', 'file'),
    ('工商管理学院', 'https://mpacc.cnsba.scut.edu.cn/_upload/article/files/0f/81/20888b4546d5ba31c2bd5e43c7c6/28e6ccb9-4266-4daa-9517-820e88015ec4.pdf', 'file'),
    ('工商管理学院', 'https://emba.cnsba.scut.edu.cn/_upload/article/files/93/6d/903e68054d6da14a7f26d559d5a8/493960d6-3a40-4bc8-89db-ee1c184e51f6.pdf', 'file'),
    ('经济与金融学院', 'https://www2.scut.edu.cn/economy/2026/0315/c24162a620092/page.htm', 'page'),
    ('公共管理学院', 'https://www2.scut.edu.cn/spa/2026/0314/c37319a620074/page.htm', 'page'),
    ('公共管理学院', 'https://www2.scut.edu.cn/spa/2026/0315/c37319a620086/page.htm', 'page'),
    ('外国语学院', 'https://www2.scut.edu.cn/sfl/2026/0318/c35377a620544/page.htm', 'page'),
    ('法学院', 'https://www2.scut.edu.cn/law/2026/0316/c18171a620192/page.htm', 'page'),
    ('新闻与传播学院', 'https://www2.scut.edu.cn/communication/2026/0316/c34222a620230/page.htm', 'page'),
    ('计算机科学与工程学院', 'https://www2.scut.edu.cn/cs/2026/0316/c45223a620243/page.htm', 'page'),
    ('软件学院', 'https://www2.scut.edu.cn/sse/2026/0319/c16798a620600/page.htm', 'page'),
    ('环境与能源学院', 'https://www2.scut.edu.cn/cese/2026/0315/c27875a620091/page.htm', 'page'),
    ('生物科学与工程学院', 'https://www2.scut.edu.cn/biology/2026/0320/c40432a620711/page.htm', 'page'),
    ('生物医学科学与工程学院', 'https://www2.scut.edu.cn/bmse/2026/0318/c23176a620567/page.htm', 'page'),
    ('医学院', 'https://www2.scut.edu.cn/med/2026/0319/c8794a620631/page.htm', 'page'),
    ('旅游管理系', 'https://www2.scut.edu.cn/tourism/2026/0314/c31420a620078/page.htm', 'page'),
    ('电子商务系', 'https://www2.scut.edu.cn/e_business/2026/0314/c34085a620077/page.htm', 'page'),
    ('体育学院', 'https://www2.scut.edu.cn/spe/2026/0318/c17143a620549/page.htm', 'page'),
    ('前沿软物质学院', 'https://www2.scut.edu.cn/SESM/2026/0319/c32994a620663/page.htm', 'page'),
    ('社会工作研究中心', 'https://www2.scut.edu.cn/msw/2026/0315/c16448a620083/page.htm', 'page'),
    ('海洋科学与工程学院', 'https://www2.scut.edu.cn/_upload/article/files/97/cd/3eb0302644d9852dc0553c562aa6/562cabf0-3609-431e-9045-5cf1cb103029.pdf', 'file'),
    ('微电子学院', 'https://www2.scut.edu.cn/_upload/article/files/28/07/2559065f45498877f711833fd4f7/4cda5252-b763-49ed-b583-8183961bba96.pdf', 'file'),
    ('艺术学院', 'https://www2.scut.edu.cn/_upload/article/files/15/91/7a215e054e4897b3ff670fb1e39b/b676685e-7531-453a-bd30-9d5715688dbf.pdf', 'file'),
    ('设计学院', 'https://www2.scut.edu.cn/_upload/article/files/4a/a1/acdb32ef4d3c88873a0e1c3ce613/d408bb99-64d5-439a-9395-aee7b7fff820.pdf', 'file'),
    ('未来技术学院', 'https://www2.scut.edu.cn/_upload/article/files/e3/3d/4e48cd2c4fa8ae3b5c502a179dd2/d96cfab3-013b-4a03-b9d7-60c88eaff676.xlsx', 'file'),
]

ATT_RE = re.compile(r'href="([^"]*(?:/_upload/article/files/[^"]+\.(?:pdf|xlsx|xls|docx?))[^"]*)"', re.I)


def cache_path(url, ext):
    fn = re.sub(r'[^\w]+', '_', url)[-100:] + ext
    return os.path.join(RAW, fn)


def get(url, ext='.html'):
    p = cache_path(url, ext)
    if os.path.exists(p) and os.path.getsize(p) > 0:
        with open(p, 'rb') as f:
            return f.read()
    try:
        data = fetch(url)
        with open(p, 'wb') as f:
            f.write(data)
        time.sleep(0.3)
        return data
    except Exception as e:
        problems.append(f'FETCH_FAIL {url} {e}')
        return None


def parse_fushi_file(path, college):
    """复试名单文件 → {(code, major, mode): set(cand)}，剔特殊计划。"""
    out = {}
    tables = parse_any(path)
    last_hdr = None  # 跨页续页继承表头
    for t in tables:
        hdr, start = None, 0
        for i, r in enumerate(t[:12]):
            cells = [re.sub(r'\s+', '', str(c or '')) for c in r]
            j = ''.join(cells)
            if '编号' in j and ('专业' in j or '姓名' in j):
                hdr, start = cells, i
                break
        if hdr is None:
            if last_hdr is None or not t:
                continue
            hdr, start = last_hdr, -1  # start+1=0 从首行读
        else:
            last_hdr = hdr

        def col(*keys):
            for k in keys:
                for i, h in enumerate(hdr):
                    if k in h:
                        return i
            return -1
        ci_cand = col('考生编号', '准考证', '编号')
        ci_mode = col('学习方式')
        ci_note = col('备注')
        # 专业列：表头含“专业”但不含“方向/院系”，且数据能匹配 6 位代码
        ci_major = -1
        for i, h in enumerate(hdr):
            if '专业' in h and '方向' not in h and '院系' not in h:
                ci_major = i
                break
        n_skip_special = 0
        for r in t[start + 1:]:
            cells = [re.sub(r'\s+', '', str(c or '')) for c in r]
            if not any(cells):
                continue
            joined = ' '.join(cells)
            if '考生编号' in joined or '合计' in joined:
                continue
            cand = cells[ci_cand] if 0 <= ci_cand < len(cells) else ''
            if not re.match(r'^\*?\d{4,5}$', cand):
                continue
            note = cells[ci_note] if 0 <= ci_note < len(cells) else ''
            if SPECIAL.search(note + joined.replace(cand, '', 1)) and SPECIAL.search(note):
                n_skip_special += 1
                continue
            if SPECIAL.search(note):
                n_skip_special += 1
                continue
            code, major = '', ''
            if 0 <= ci_major < len(cells):
                m = re.match(r'^(\d{6}[A-Z]?\d?)[|｜]?(.*)$', cells[ci_major])
                if m:
                    code, major = m.group(1), m.group(2)
            if not code:
                # 全行找 6 位专业代码
                for c in cells:
                    m = re.match(r'^(\d{6})[|｜](.+)$', c)
                    if m:
                        code, major = m.group(1), m.group(2)
                        break
            if not code:
                continue
            mode = cells[ci_mode] if 0 <= ci_mode < len(cells) else ''
            direction = '非全日制' if '非全' in mode else ('全日制' if '全' in mode else '')
            key = (code[:6], major, direction)
            out.setdefault(key, set()).add(cand)
        if n_skip_special:
            source_lines.append(f'{college} {os.path.basename(path)[-30:]} 剔特殊计划{n_skip_special}行')
    return out


def crawl_fushi():
    """复试端聚合：{(college, code, major, mode): count}"""
    agg = {}
    for college, url, kind in SOURCES:
        files = []
        if kind == 'page':
            data = get(url)
            if not data:
                continue
            html = data.decode('utf-8', 'ignore')
            for m in ATT_RE.finditer(html):
                att = urljoin(url, m.group(1).replace('&amp;', '&'))
                name = att.split('/')[-1]
                if DROP_ATT.search(name):
                    continue
                if att not in files:
                    files.append(att)
            if not files:
                problems.append(f'NO_ATT {college} {url}')
        else:
            files = [url]
        n_col = 0
        for att in files:
            ext = '.xlsx' if att.lower().endswith('xlsx') else ('.xls' if att.lower().endswith('.xls') else '.pdf')
            d = get(att, ext)
            if not d:
                continue
            p = cache_path(att, ext)
            if not os.path.exists(p):
                with open(p, 'wb') as f:
                    f.write(d)
            try:
                res = parse_fushi_file(p, college)
            except Exception as e:
                problems.append(f'PARSE_FAIL {college} {att[-60:]} {e}')
                continue
            for (code, major, mode), cands in res.items():
                k = (college, code, major, mode)
                agg.setdefault(k, set()).update(cands)
                n_col += len(cands)
        print(f'{college}: {n_col}行 ({len(files)}附件)', flush=True)
        if n_col:
            source_lines.append(f'{college} {url} -> {n_col}行')
        else:
            problems.append(f'PARSE0 {college} {url}')
    return {k: len(v) for k, v in agg.items()}


def parse_luqu_ocr():
    """校级拟录取扫描件 OCR → {(college, code, major, mode): count}，10561 前缀，剔特殊计划。"""
    path = os.path.join(BASE, 'tmp_dl', 'scut_ocr_clean.jsonl')
    pages = {}
    for line in open(path, encoding='utf-8'):
        d = json.loads(line)
        pages[d['page']] = d['items']
    rows = []
    n_bad_cand = 0
    for pno in sorted(pages):
        items = pages[pno]
        # 按 y 聚类成行
        items.sort(key=lambda it: (it[1], it[0]))
        rows_y = []
        for it in items:
            x, y, txt, conf = it
            if rows_y and abs(y - rows_y[-1][0]) < 10:
                rows_y[-1][1].append(it)
            else:
                rows_y.append([y, [it]])
        for y, its in rows_y:
            cand = ''
            for x, yy, txt, conf in its:
                if 30 <= x <= 230:
                    d = re.sub(r'\D', '', txt)
                    if len(d) == 15:
                        cand = d
            if not cand:
                continue
            if not cand.startswith(CODE):
                continue  # 外校考号=调剂录取
            college = major = mode = note = ''
            for x, yy, txt, conf in its:
                if 450 <= x <= 800:
                    college = txt
                elif 800 <= x <= 1110:
                    major = txt
                elif 1100 <= x <= 1215:
                    mode = txt
                elif x >= 1390:
                    note += txt
            if SPECIAL.search(note):
                continue  # 少干/士兵录取剔除
            cm = re.match(r'^(\d{3})(.+)$', college.replace(' ', ''))
            mm = re.match(r'^(\d{4}(?:\d{2}|[A-Z]\d))(.+)$', major.replace(' ', ''))
            if not cm or not mm:
                n_bad_cand += 1
                continue
            direction = '非全日制' if '非全' in mode else ('全日制' if '全' in mode else '')
            rows.append((cm.group(2), mm.group(1), mm.group(2), direction))
    if n_bad_cand:
        problems.append(f'OCR 学院/专业列解析失败 {n_bad_cand} 行(已丢弃)')
    agg = {}
    for r in rows:
        agg[r] = agg.get(r, 0) + 1
    return agg, len(rows)


def main():
    print('== 复试端 ==', flush=True)
    fushi = crawl_fushi()
    print('复试组数=', len(fushi), '复试合计=', sum(fushi.values()), flush=True)

    print('== 录取端(OCR) ==', flush=True)
    luqu, n_luqu_rows = parse_luqu_ocr()
    print('录取组数=', len(luqu), '录取合计(10561)=', n_luqu_rows, flush=True)

    # 配对：以复试端为准找录取端同学院同专业同学方式
    agg = {}
    lq_by_key = {}
    for (col, code, major, mode), cnt in luqu.items():
        lq_by_key[(col, code, mode)] = lq_by_key.get((col, code, mode), 0) + cnt
        lq_by_key[(col, code, mode, major)] = cnt
    matched_lq_cells = set()
    for (col, code, major, mode), fc in sorted(fushi.items()):
        # 录取端同学院+代码+学习方式（专业名可能写法不同，按代码合并且按 major 优先）
        cand_keys = [k for k in luqu if k[0] == col and k[1] == code and k[3] == mode]
        lc = sum(luqu[k] for k in cand_keys)
        for k in cand_keys:
            matched_lq_cells.add(k)
        if not cand_keys:
            # 尝试同学院放宽：学院名差异（如 微电子学院 vs 集成电路学院）
            alt = [k for k in luqu if k[1] == code and k[3] == mode and (col[:4] in k[0] or k[0][:4] in col)]
            if alt:
                cand_keys = alt
                lc = sum(luqu[k] for k in cand_keys)
                problems.append(f'学院名模糊匹配 {col} -> {sorted({k[0] for k in alt})} {code}')
        key = (col, code, major, mode)
        agg[key] = {'fushi': fc, 'luqu': lc, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0, 'names': set()}
        if lc == 0:
            problems.append(f'仅复试端(录取端未见) {key} fushi={fc}')
    # 录取端有但复试端完全没有的学院
    fs_cols = {k[0] for k in fushi}
    for (col, code, major, mode), lc in sorted(luqu.items()):
        if col not in fs_cols:
            problems.append(f'仅录取端(复试名单未获取) {col} {code}{major} {mode} luqu={lc}')

    clean = {}
    for k, a in agg.items():
        if a['luqu'] > a['fushi']:
            problems.append(f"录取>复试 {k} fushi={a['fushi']} luqu={a['luqu']}")
            continue
        if a['luqu'] == 0:
            continue
        clean[k] = a

    prob, report = verify(clean, SCHOOL)
    problems.extend(prob)
    tf = sum(a['fushi'] for a in clean.values())
    tl = sum(a['luqu'] for a in clean.values())
    ncols = len({k[0] for k in clean})
    meta = {
        'site': 'scut.edu.cn',
        'label': '华南理工大学各学院2026年硕士研究生复试名单+校级拟录取名单(不含推免)',
        'article_url': 'https://yz.scut.edu.cn/2026/0511/c30111a626646/page.htm',
        'title': '华南理工大学2026年硕士研究生拟录取名单公示及各学院复试名单',
        'file': '复录比管线/原始件/华南理工大学/',
    }
    scope = (f'复试人数=各学院一志愿复试名单考生行(考号后5位信任,备注少干/士兵剔除,调剂名单不纳入)；'
             f'统考录取=校级拟录取名单中考号前5位=10561考生(剔可识别调剂,备注少干/士兵剔除)；'
             f'校级名单为113页扫描件经离线OCR识别(按学院代码+专业代码+学习方式计数)。'
             f'覆盖学院数={ncols}; 复试{tf}/统考录取{tl}。')
    path, n = emit_migration(SCHOOL, CODE, clean, meta, MIG_NO, scope)
    log_source(SCHOOL, source_lines)
    out_json(SCHOOL, {'fushi': {str(k): v for k, v in fushi.items()},
                      'luqu': {str(k): v for k, v in luqu.items()},
                      'stats': {str(k): {kk: vv for kk, vv in a.items() if kk != 'names'}
                                for k, a in clean.items()},
                      'problems': problems,
                      'totals': {'fushi': tf, 'admit': tl}, 'mig': MIG_NO, 'rows': n})
    print(f'[{SCHOOL}] groups={len(clean)} colleges={ncols} mig_rows={n} path={path}')
    print(f'  复试合计={tf} 录取合计={tl}')
    for p in problems[:80]:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
