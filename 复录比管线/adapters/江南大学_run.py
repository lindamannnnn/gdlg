#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""江南大学 2026 复录比推算 · 主执行（迁移号 0132）。
形态：学院「复试名单」（一志愿，无录取列）+「建议录取名单」（无状态列=全员拟录取）
双端配对。学校代码 10295。调剂按考生编号前5位识别剔除（双端都剔）。
资产续用：fushi_*.html/page_*.html/foodsci_复试名单.pdf 已在 原始件/江南大学/。"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_any,
                      aggregate, verify, emit_migration, out_json, CAND_RE2)

SCH = '江南大学'
CODE = '10295'
MIG = 132
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

CNAME = {
 'foodsci': '食品学院', 'biotech': '生物工程学院', 'sodcn': '设计学院',
 'chem': '化学与材料工程学院', 'sme': '机械工程学院', 'busi': '商学院',
 'mba': '商学院MBA中心', 'science': '理学院', 'foreign': '外国语学院',
 'iot': '物联网工程学院', 'renwen': '人文学院', 'marxism': '马克思主义学院',
 'law': '法学院', 'wxms': '无锡医学院', 'ctc': '纺织科学与工程学院',
 'ai': '人工智能与计算机学院', 'slshe': '生命科学与健康工程学院',
 'see': '环境与生态学院', 'feet': '未来食品科学中心',
 'dtid': '数字科技与创意设计学院', 'ic': '集成电路学院',
 'im': '智能制造学院（君远学院）',
}

# 复试名单来源：('inline', 文件) 已下载 / ('attach', 文章页url) 需取附件 / ('retry', url)
FUSHI = {
 'chem': ('inline', 'fushi_chem.html'), 'ctc': ('inline', 'fushi_ctc.html'),
 'dtid': ('inline', 'fushi_dtid.html'), 'slshe': ('inline', 'fushi_slshe.html'),
 'sodcn': ('inline', 'fushi_sodcn.html'), 'ai': ('inline', 'page_ai_1109.html'),
 'marxism': ('inline', 'page_marxism_2776.html'),
 'foodsci': ('inline', 'foodsci_复试名单.pdf'),
 'biotech': ('attach', 'https://biotech.jiangnan.edu.cn/info/1082/13538.htm'),
 'foreign': ('attach', 'https://foreign.jiangnan.edu.cn/info/1038/4289.htm'),
 'ic': ('attach', 'https://ic.jiangnan.edu.cn/info/1021/1805.htm'),
 'im': ('attach', 'https://im.jiangnan.edu.cn/info/1044/1946.htm'),
 'law': ('attach', 'https://law.jiangnan.edu.cn/info/1205/9500.htm'),
 'mba': ('attach', 'https://mba.jiangnan.edu.cn/info/1043/6404.htm'),
 'renwen': ('attach', 'https://renwen.jiangnan.edu.cn/info/1049/4602.htm'),
 'science': ('attach', 'https://science.jiangnan.edu.cn/info/1030/10273.htm'),
 'see': ('attach', 'https://see.jiangnan.edu.cn/info/1096/8257.htm'),
 'sme': ('attach', 'https://sme.jiangnan.edu.cn/info/1070/8198.htm'),
 'busi': ('retry', 'https://busi.jiangnan.edu.cn/info/1172/18760.htm'),
 'iot': ('retry', 'https://iot.jiangnan.edu.cn/info/1022/4664.htm'),
 'wxms': ('retry', 'https://wxms.jiangnan.edu.cn/info/1023/9379.htm'),
 'feet': ('retry', 'https://feet.jiangnan.edu.cn/info/1050/1572.htm'),
}

# 建议录取名单文章页（已侦察确认）
LUQU = {
 'dtid': ['https://dtid.jiangnan.edu.cn/info/1038/1822.htm', 'https://dtid.jiangnan.edu.cn/info/1038/1823.htm'],
 'foreign': ['https://foreign.jiangnan.edu.cn/info/1038/4294.htm'],
 'ic': ['https://ic.jiangnan.edu.cn/info/1021/1814.htm', 'https://ic.jiangnan.edu.cn/info/1021/1813.htm', 'https://ic.jiangnan.edu.cn/info/1021/1839.htm'],
 'im': ['https://im.jiangnan.edu.cn/info/1044/1963.htm', 'https://im.jiangnan.edu.cn/info/1044/1987.htm'],
 'law': ['https://law.jiangnan.edu.cn/info/1205/9508.htm', 'https://law.jiangnan.edu.cn/info/1205/9531.htm'],
 'marxism': ['https://marxism.jiangnan.edu.cn/info/1018/2775.htm'],
 'renwen': ['https://renwen.jiangnan.edu.cn/info/1049/4628.htm', 'https://renwen.jiangnan.edu.cn/info/1049/4692.htm'],
 'science': ['https://science.jiangnan.edu.cn/info/1030/10299.htm', 'https://science.jiangnan.edu.cn/info/1030/10303.htm',
             'https://science.jiangnan.edu.cn/info/1030/10336.htm', 'https://science.jiangnan.edu.cn/info/1030/10337.htm'],
 'see': ['https://see.jiangnan.edu.cn/info/1096/8277.htm', 'https://see.jiangnan.edu.cn/info/1096/8278.htm'],
 'slshe': ['https://slshe.jiangnan.edu.cn/info/1039/7261.htm', 'https://slshe.jiangnan.edu.cn/info/1039/7262.htm'],
 'sme': ['https://sme.jiangnan.edu.cn/info/1070/8206.htm', 'https://sme.jiangnan.edu.cn/info/1070/8230.htm'],
 'biotech': ['https://biotech.jiangnan.edu.cn/info/1082/13553.htm', 'https://biotech.jiangnan.edu.cn/info/1082/13554.htm'],
 'foodsci': ['https://foodsci.jiangnan.edu.cn/info/1172/19005.htm', 'https://foodsci.jiangnan.edu.cn/info/1172/19004.htm'],
}
# 录取端缺失学院：ID 邻扫 (sub, treeid, lo, hi)
LUQU_SCAN = [('chem', 1129, 9505, 9595), ('ctc', 1073, 4663, 4745),
             ('ai', 1055, 4618, 4705), ('sodcn', 1074, 7470, 7560),
             ('mba', 1043, 6408, 6480), ('busi', 1172, 18758, 18850),
             ('feet', 1050, 1573, 1650), ('iot', 1022, 4665, 4740),
             ('wxms', 1023, 9380, 9450)]

problems, rows_all, log_lines = [], [], []

ATT_RES = [re.compile(r'href=["\'](/system/_content/download\.jsp[^"\']+)["\']'),
           re.compile(r'(?:pdfsrc|href)=["\']([^"\']*_upload/article/files/[^"\']+\.pdf)["\']', re.I),
           re.compile(r'href=["\'](/virtual_attach_file\.vsb[^"\']+)["\']')]


def norm(s):
    return re.sub(r'\s+', '', s or '')


def parse_list_tables(tables, college, default_kind):
    """名单表解析（表头继承）。无录取状态列时整表按 default_kind 计。"""
    out = []
    inh = None
    for t in tables:
        if not t:
            continue
        hi = None
        for i, r in enumerate(t[:6]):
            j = norm(''.join(r))
            if ('考生编号' in j or '准考证' in j) and '姓名' in j:
                hi = i
                break
        if hi is not None:
            header = [norm(c) for c in t[hi]]
            col = {'cand': None, 'code': None, 'major': None, 'mode': None,
                   'admit': None, 'note': None}
            for k, h in enumerate(header):
                if col['cand'] is None and ('考生编号' in h or '准考证' in h):
                    col['cand'] = k
                elif col['code'] is None and '专业代码' in h:
                    col['code'] = k
                elif col['major'] is None and h in ('专业名称', '报考专业名称', '拟录取专业名称', '专业', '报考专业', '拟录取专业'):
                    col['major'] = k
                elif col['mode'] is None and '学习方式' in h:
                    col['mode'] = k
                elif col['admit'] is None and ('是否拟录取' in h or '录取结果' in h or '录取情况' in h or h == '是否录取'):
                    col['admit'] = k
                elif col['note'] is None and h in ('备注', '说明'):
                    col['note'] = k
            inh = col
            data = t[hi + 1:]
        elif inh and t and CAND_RE2.search(' '.join(t[0])):
            col = inh
            data = t
        else:
            continue
        cur_code, cur_major, cur_mode = '', '', ''
        for r in data:
            line = norm(''.join(r))
            if not line:
                continue
            cand = None
            for c in r:
                m = CAND_RE2.search(c or '')
                if m:
                    cand = m.group(1)
                    break
            if not cand:
                if '专业' in line:
                    m2 = re.search(r'\(?(\d{4,6}[A-Z]?\d?)\)?([^\d\s:：()（）]{2,20})', line)
                    if m2:
                        cur_code, cur_major = m2.group(1), m2.group(2)
                continue
            code = norm(r[col['code']]) if col['code'] is not None and col['code'] < len(r) else ''
            major = norm(r[col['major']]) if col['major'] is not None and col['major'] < len(r) else ''
            if not code and not major:
                code, major = cur_code, cur_major
            if not code:
                m2 = re.search(r'(\d{4,6}[A-Z]?\d?)', major)
                if m2:
                    code = m2.group(1)
                    major = major.replace(m2.group(1), '')
            if code and code in major:
                major = major.replace(code, '').strip('（）()')
            mode = norm(r[col['mode']]) if col['mode'] is not None and col['mode'] < len(r) else ''
            note = norm(r[col['note']]) if col['note'] is not None and col['note'] < len(r) else ''
            direction = '非全日制' if '非全' in (mode + major + note) else '全日制'
            if cand[:5] != CODE:
                continue  # 双端都剔除可识别调剂（一志愿口径一致）
            kind = default_kind
            if col['admit'] is not None:
                av = norm(r[col['admit']]) if col['admit'] < len(r) else ''
                yes = ('是' in av or '拟录取' in av) and '否' not in av and '不' not in av
                out.append({'college': college, 'code': code, 'major': major,
                            'direction': direction, 'cand': cand, 'kind': '复试', 'note': ''})
                if yes:
                    out.append({'college': college, 'code': code, 'major': major,
                                'direction': direction, 'cand': cand, 'kind': '拟录取', 'note': note})
                continue
            out.append({'college': college, 'code': code, 'major': major,
                        'direction': direction, 'cand': cand, 'kind': kind, 'note': note})
    return out


def get_attach(page_html, page_url, sub, tag):
    """文章页 → 附件二进制（PDF）。"""
    for att_re in ATT_RES:
        m = att_re.search(page_html)
        if m:
            a = m.group(1).replace('&amp;', '&')
            if a.startswith('/'):
                a = f'https://{sub}.jiangnan.edu.cn' + a
            d = fetch(a, referer=page_url, retries=1, timeout=60)
            return a, d
    return None, None


def handle_article(sub, url, kind, tag):
    """抓文章页；内嵌表或附件 → 解析。"""
    cname = CNAME[sub]
    try:
        h = fetch(url, retries=1, timeout=30).decode('utf-8', 'ignore')
    except Exception as e:
        problems.append(f'{cname} {tag}: 页面失败 {url} {repr(e)[:60]}')
        return
    save_raw(SCH, f'{tag}_{sub}_{url.rsplit("/",1)[-1].replace(".htm","")}.html', h.encode('utf-8'))
    log_lines.append(f'{cname} {tag} {url}')
    n_cand = len(re.findall(r'\b1\d{14}\b', h))
    if n_cand >= 5:
        rows = parse_list_tables(parse_any_from_html(h), cname, kind)
        print(f'  [{sub}] {tag} 内嵌 rows={len(rows)}')
        rows_all.extend(rows)
        return
    au, d = get_attach(h, url, sub, tag)
    if d is None:
        problems.append(f'{cname} {tag}: 无附件且无内嵌名单 {url}')
        return
    ext = '.pdf' if d[:4] == b'%PDF' else ('.zip' if d[:4] == b'PK\x03\x04' else '.bin')
    p = save_raw(SCH, f'{tag}_{sub}_{os.path.basename(url).replace(".htm","")}{ext}', d)
    log_lines.append(f'  附件 {au}')
    if ext == '.zip':
        import io, zipfile
        z = zipfile.ZipFile(io.BytesIO(d))
        for j, name in enumerate(z.namelist()):
            if name.lower().endswith('.pdf'):
                q = save_raw(SCH, f'{tag}_{sub}_{j}.pdf', z.read(name))
                rows = parse_list_tables(parse_any(q), cname, kind)
                print(f'  [{sub}] {tag} zip:{name} rows={len(rows)}')
                rows_all.extend(rows)
        return
    rows = parse_list_tables(parse_any(p), cname, kind)
    print(f'  [{sub}] {tag} 附件 rows={len(rows)}')
    rows_all.extend(rows)


def parse_any_from_html(h):
    from pipeline import html_tables
    return html_tables(h)


# ---------- 1. 复试端 ----------
print('==== 复试端 ====')
for sub, (mode, src) in FUSHI.items():
    cname = CNAME[sub]
    if mode == 'inline':
        p = os.path.join(RAW, src)
        if not os.path.exists(p):
            problems.append(f'{cname}: 复试名单文件缺失 {src}')
            continue
        rows = parse_list_tables(parse_any(p), cname, '复试')
        print(f'[{sub}] inline rows={len(rows)}')
        rows_all.extend(rows)
        log_lines.append(f'{cname} 复试名单(本地) {src}')
    else:
        # attach/retry：抓文章页
        handle_article(sub, src, '复试', 'fushi')

# ---------- 2. 录取端 ----------
print('==== 录取端 ====')
for sub, urls in LUQU.items():
    for u in urls:
        handle_article(sub, u, '拟录取', 'luqu')

print('==== 录取端 ID 邻扫（缺失学院） ====')
for sub, tid, lo, hi in LUQU_SCAN:
    if any(r['college'] == CNAME[sub] and r['kind'] == '拟录取' for r in rows_all):
        continue
    hits = []
    for nid in range(lo, hi):
        u = f'https://{sub}.jiangnan.edu.cn/info/{tid}/{nid}.htm'
        try:
            h = fetch(u, retries=0, timeout=8).decode('utf-8', 'ignore')
        except Exception:
            continue
        m = re.search(r"<span class=['\"]Article_Title['\"]>([^<]+)</span>", h) or re.search(r'<title>([^<]+)</title>', h)
        t = (m.group(1) if m else '').strip()
        if '2026' in t and re.search(r'建议录取|拟录取', t) and '博士' not in t and '推免' not in t and '港澳台' not in t:
            hits.append((u, t))
            print(' ', sub, nid, t[:60])
    if not hits:
        problems.append(f'{CNAME[sub]}: 建议录取名单未找到（ID {lo}-{hi} 扫描无命中）')
    for u, t in hits:
        handle_article(sub, u, '拟录取', 'luqu')

# ---------- 3. 聚合 + 红线 + 产出 ----------
agg = aggregate(rows_all, CODE)
bad = []
for k, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi'] and a['fushi'] >= 0:
        bad.append((k, a['fushi'], tongkao))
for k, f, l in bad:
    problems.append(f'{k}: 统考录取{l} > 复试{f}（复试端不全），该组不产出')
agg2 = {k: a for k, a in agg.items() if k not in {b[0] for b in bad}}

probs2, rep = verify(agg2, SCH)
problems.extend(probs2)
print(rep[0])
for b in bad:
    print('DROP', b)

src = {'site': 'jiangnan.edu.cn', 'label': '各学院2026硕士复试名单+建议录取名单',
       'article_url': 'https://yz.jiangnan.edu.cn/',
       'title': '江南大学各学院2026年硕士研究生复试名单及建议录取名单公示（学院官网）',
       'file': '原始件/江南大学/'}
path, n = emit_migration(SCH, CODE, agg2, src, MIG,
                         scope_extra='复试端与录取端均剔除可识别调剂（考生编号前5位≠10295）；'
                                     '卓工专项名单单独批次并入（按编号去重）')
print('migration:', path, 'rows:', n)
out_json(SCH, {'report': rep, 'problems': problems,
               'agg': {str(k): {kk: vv for kk, vv in a.items() if kk != 'names'}
                       for k, a in agg.items()}}, '聚合.json')
log_source(SCH, ['==== 2026 复录比采集（0132） ===='] + log_lines + ['problems:'] + problems)
print('DONE', n)
