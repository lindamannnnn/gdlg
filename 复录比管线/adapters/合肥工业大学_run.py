#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合肥工业大学 2026 复录比推算 · v2（迁移号 0133）。
要点：
- VSB 附件验证码用 ddddocr 自动识别（会话保持）。
- 双端表口径：含「是否拟录取/是否同意录取」列的表，每个有编号的行=复试，
  值为 是/拟录取 → 拟录取；空白或 否 → 未录取。
- 整份文件全为录取值 → 判定单端（仅拟录取名单），复试端缺失，组不产出、记 problems。
- 段首「拟录取专业代码及名称：xxx」行更新当前专业；jjxy 按附件名单元文件名补专业。
"""
import os, re, sys, json, io, zipfile, ssl
import urllib.request, http.cookiejar
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_pdf_tables, parse_any,
                      aggregate, verify, emit_migration, out_json, CAND_RE2)

SCH = '合肥工业大学'
CODE = '10359'
MIG = 133
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCH)

SOURCES = [
    ('jjxy', '经济学院', 'https://jjxy.hfut.edu.cn/2026/0331/c9992a318097/page.htm'),
    ('ea', '电气与自动化工程学院', 'https://ea.hfut.edu.cn/info/1081/5112.htm'),
    ('yqkx', '仪器科学与光电工程学院', 'https://yqkx.hfut.edu.cn/2026/0330/c13124a318077/page.htm'),
    ('jxxy', '机械工程学院', 'https://jxxy.hfut.edu.cn/info/1053/4782.htm'),
    ('mse', '材料科学与工程学院', 'https://mse.hfut.edu.cn/info/1370/10237.htm'),
    ('civil', '土木与水利工程学院', 'https://civil.hfut.edu.cn/2026/0331/c8480a318103/page.htm'),
    ('mbampa', 'MBA MPA管理中心', 'https://mbampa.hfut.edu.cn/info/1017/3925.htm'),
    ('mks', '马克思主义学院', 'https://mks.hfut.edu.cn/2026/0331/c8870a318092/page.htm'),
    ('spysw', '食品与生物工程学院', 'https://spysw.hfut.edu.cn/info/1093/5214.htm'),
    ('maths', '数学学院', 'https://maths.hfut.edu.cn/info/1047/7384.htm'),
    ('qjxy', '汽车与交通工程学院', 'https://qjxy.hfut.edu.cn/info/1092/7434.htm'),
    ('wgyxy', '外国语学院', 'https://wgyxy.hfut.edu.cn/2026/0329/c6444a318043/page.htm'),
    ('geoscience', '资源与环境工程学院', 'https://geoscience.hfut.edu.cn/info/1042/5921.htm'),
    ('wfxy', '文法学院', 'https://wfxy.hfut.edu.cn/info/1062/4327.htm'),
    ('wdzxy', '微电子学院', 'https://wdzxy.hfut.edu.cn/_upload/article/files/9c/b8/85de8daa4182b3d1547e36eda324/115710e7-5116-47fb-b7de-ba9067a97216.pdf'),
    ('hgxy', '化学与化工学院', 'https://hgxy.hfut.edu.cn/_upload/article/files/16/af/c4d3a26e485d8fcd3a5ed0948e6d/633eaba2-ac56-4023-8f34-86648ec3452a.pdf'),
    ('som', '管理学院', 'https://som.hfut.edu.cn/info/1004/8344.htm'),
]
problems, rows_all, log_lines = [], [], []

# ---------- 验证码下载器 ----------
CTX = ssl.create_default_context(); CTX.check_hostname = False; CTX.verify_mode = ssl.CERT_NONE
_cj = http.cookiejar.CookieJar()
_op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(_cj),
                                  urllib.request.HTTPSHandler(context=CTX))
_op.addheaders = [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0')]
_ocr = None


def fetch_vsb_attach(url):
    """VSB download.jsp 附件：识别验证码后带 codeValue 重取。"""
    global _ocr
    m = re.match(r'(https?://[^/]+)', url)
    base = m.group(1)
    if 'codeValue=' in url:
        url = url.split('&codeValue=')[0]
    try:
        d = _op.open(url, timeout=40).read()
        if d[:4] in (b'%PDF', b'PK\x03\x04'):
            return d
    except Exception:
        pass
    if _ocr is None:
        import ddddocr
        _ocr = ddddocr.DdddOcr(show_ad=False)
    for _ in range(8):
        try:
            img = _op.open(base + '/system/resource/js/filedownload/createimage.jsp?randnum=1', timeout=20).read()
            code = _ocr.classification(img)
            d = _op.open(url + '&codeValue=' + code, timeout=60).read()
            if d[:4] in (b'%PDF', b'PK\x03\x04'):
                return d
        except Exception:
            continue
    return None


def norm(s):
    return re.sub(r'\s+', '', s or '')


YES = {'是', '拟录取', '同意拟录取', '录取', '同意录取', '同意'}
NO_KW = ('否', '不录取', '不予', '未录取', '淘汰', '不通过')


def parse_tables_v2(tables, college, file_major=''):
    """返回 (rows, admit_only_flag)。
    admit_only_flag=True 表示表有录取列但无非录取行 → 按单端处理。"""
    out = []
    inh = None
    cur_code, cur_major = '', file_major
    cand_rows = 0
    non_yes = 0
    for t in tables:
        if not t:
            continue
        hi = None
        for i, r in enumerate(t[:6]):
            j = norm(''.join(r))
            if ('准考证' in j or '考生编号' in j) and ('姓名' in j or '姓 名' in ''.join(r)):
                hi = i
                break
        if hi is not None:
            # 处理表头之前的段首行（如 mks 的 t[0]）
            for r0 in t[:hi]:
                j0 = norm(''.join(r0))
                if '专业' in j0 and '代码' in j0:
                    m0 = re.search(r'(\d{4,6}[A-Z]?\d?)[\s:：]*([^\d\s:：()（）]{2,20})', j0.replace('专业代码及名称', '').replace('拟录取', ''))
                    if m0:
                        cur_code, cur_major = m0.group(1), m0.group(2)
            header = [norm(c) for c in t[hi]]
            col = {'cand': None, 'code': None, 'major': None, 'mode': None, 'admit': None, 'note': None}
            for k, h in enumerate(header):
                if col['cand'] is None and ('准考证' in h or '考生编号' in h):
                    col['cand'] = k
                elif col['code'] is None and '专业代码' in h and '名称' not in h:
                    col['code'] = k
                elif col['major'] is None and h in ('专业名称', '专业', '报考专业', '拟录取专业', '录取专业'):
                    col['major'] = k
                elif col['mode'] is None and '学习方式' in h:
                    col['mode'] = k
                elif col['admit'] is None and ('是否' in h and '录取' in h or h in ('拟录取', '录取结果', '录取情况')):
                    col['admit'] = k
                elif col['note'] is None and h == '备注':
                    col['note'] = k
            inh = col
            data = t[hi + 1:]
        elif inh and t and CAND_RE2.search(' '.join(t[0])):
            col = inh
            data = t
        else:
            j1 = norm(' '.join(' '.join(r) for r in t[:3]))
            if '专业' in j1 and '代码' in j1:
                m1 = re.search(r'(\d{4,6}[A-Z]?\d?)[\s:：]*([^\d\s:：()（）]{2,20})', j1.replace('专业代码及名称', '').replace('拟录取', ''))
                if m1:
                    cur_code, cur_major = m1.group(1), m1.group(2)
            continue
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
                if '专业' in line and ('代码' in line or re.match(r'^\(?\d{6}', line)):
                    m2 = re.search(r'(\d{4,6}[A-Z]?\d?)[\s:：]*([^\d\s:：()（）]{2,20})', line.replace('专业代码及名称', '').replace('拟录取', ''))
                    if m2:
                        cur_code, cur_major = m2.group(1), m2.group(2)
                        if '单独考试' in line or '单考' in line:
                            cur_major += '(单独考试)'
                continue
            cand_rows += 1
            code = norm(r[col['code']]) if col['code'] is not None and col['code'] < len(r) else ''
            major = norm(r[col['major']]) if col['major'] is not None and col['major'] < len(r) else ''
            if not code and not major:
                code, major = cur_code, cur_major
            if not code:
                m3 = re.search(r'(\d{4,6}[A-Z]?\d?)', major)
                if m3:
                    code = m3.group(1)
                    major = major.replace(m3.group(1), '')
            if code and code in major:
                major = major.replace(code, '').strip('（）()')
            mode = norm(r[col['mode']]) if col['mode'] is not None and col['mode'] < len(r) else ''
            note = norm(r[col['note']]) if col['note'] is not None and col['note'] < len(r) else ''
            if '单独考试' in (major + note):
                cand_rows -= 1
                continue
            direction = '非全日制' if '非全' in (mode + note + major) else '全日制'
            major_c = re.sub(r'[（(](非全|单独).*?[）)]', '', major)
            admit_v = norm(r[col['admit']]) if col['admit'] is not None and col['admit'] < len(r) else ''
            if col['admit'] is None:
                out.append({'college': college, 'code': code, 'major': major_c,
                            'direction': direction, 'cand': cand, 'kind': '拟录取', 'note': note})
                non_yes += 1  # 无录取列=单端名单，不让它触发 admit_only 判定歧义
                continue
            is_yes = any(k in admit_v for k in YES) and not any(k in admit_v for k in NO_KW)
            if not is_yes:
                non_yes += 1
            out.append({'college': college, 'code': code, 'major': major_c,
                        'direction': direction, 'cand': cand, 'kind': '复试', 'note': ''})
            if is_yes:
                out.append({'college': college, 'code': code, 'major': major_c,
                            'direction': direction, 'cand': cand, 'kind': '拟录取', 'note': note})
    admit_only = cand_rows > 0 and non_yes == 0
    if admit_only:
        # 回退为单端：只保留拟录取行
        out = [dict(r, kind='拟录取') for r in out if r['kind'] == '拟录取']
    return out, admit_only


def process_file(path, college, tag, file_major=''):
    tables = parse_any(path)
    if not tables:
        problems.append(f'{college} {tag}: 无表格（可能扫描件）')
        return 0
    rows, admit_only = parse_tables_v2(tables, college, file_major)
    n_c = sum(1 for r in rows if r['kind'] == '拟录取')
    print(f'  [{college}] {tag}: rows={len(rows)} admit={n_c} admit_only={admit_only}')
    if admit_only:
        problems.append(f'{college} {tag}: 名单全为录取行（疑似仅拟录取名单，无复试端），相关组不产出')
    rows_all.extend(rows)
    return len(rows)


ATT_LI_RE = re.compile(r'<a\s[^>]*href=["\']([^"\']*(?:_upload/article/files/[^"\']+\.(?:pdf|zip|xlsx?)|system/_content/download\.jsp[^"\']+)[^"\']*)["\'][^>]*>([^<]*)</a>', re.I)


def absurl(page, href):
    href = href.replace('&amp;', '&')
    if href.startswith('http'):
        return href
    m = re.match(r'(https?://[^/]+)', page)
    return m.group(1) + (href if href.startswith('/') else '/' + href)


def major_from_name(name):
    m = re.search(r'[-_—]([^-_—\.]{2,20})\.(?:pdf|zip)', name or '')
    if m:
        s = m.group(1)
        if s not in ('名单', '公示', '结果', '汇总表'):
            return s
    return ''


for sub, cname, url in SOURCES:
    print(f'== {sub} {cname}')
    try:
        if url.lower().endswith('.pdf'):
            d = None
            try:
                d = fetch(url, retries=1, timeout=60)
            except Exception:
                host = re.match(r'(https?://[^/]+)', url).group(1)
                d = fetch(url, referer=host + '/', retries=1, timeout=60)
            if not d:
                raise ValueError('empty')
            p = save_raw(SCH, f'att_{sub}_0.pdf', d)
            log_lines.append(f'{cname} 直链PDF {url}')
            process_file(p, cname, '直链PDF')
            continue
        h = fetch(url, retries=1, timeout=30).decode('utf-8', 'ignore')
        save_raw(SCH, f'page_{sub}.html', h.encode('utf-8'))
        log_lines.append(f'{cname} {url}')
    except Exception as e:
        problems.append(f'{cname}: 页面/直链失败 {url} {repr(e)[:60]}')
        print('  FAIL', repr(e)[:80])
        continue
    atts = [(u, t) for u, t in ATT_LI_RE.findall(h)]
    atts = list(dict.fromkeys(atts))
    # 去重保序
    seen = set(); atts2 = []
    for u, t in atts:
        if u not in seen:
            seen.add(u); atts2.append((u, t))
    if not atts2:
        n = process_file(os.path.join(RAW, f'page_{sub}.html'), cname, '内嵌')
        if not n:
            problems.append(f'{cname}: 无附件且无内嵌名单 {url}')
        continue
    for i, (a, atext) in enumerate(atts2):
        au = absurl(url, a)
        try:
            if 'download.jsp' in au:
                d = fetch_vsb_attach(au)
                if d is None:
                    problems.append(f'{cname}: 附件验证码下载失败 {au[:70]}')
                    continue
            else:
                d = fetch(au, referer=url, retries=1, timeout=60)
        except Exception as e:
            problems.append(f'{cname}: 附件失败 {au[:70]} {repr(e)[:50]}')
            continue
        if d[:4] == b'PK\x03\x04':
            ext = '.zip'
        elif d[:4] == b'%PDF':
            ext = '.pdf'
        else:
            problems.append(f'{cname}: 附件类型未知 {d[:12]!r}')
            continue
        p = save_raw(SCH, f'att_{sub}_{i}{ext}', d)
        log_lines.append(f'  附件 {au} {atext.strip()}')
        fm = major_from_name(atext.strip()) or major_from_name(os.path.basename(au))
        if ext == '.zip':
            try:
                z = zipfile.ZipFile(io.BytesIO(d))
                for j, name in enumerate(z.namelist()):
                    if name.lower().endswith(('.pdf', '.xlsx')):
                        q = save_raw(SCH, f'att_{sub}_{i}_{j}' + os.path.splitext(name)[1], z.read(name))
                        process_file(q, cname, f'zip:{name}', major_from_name(name))
            except Exception as e:
                problems.append(f'{cname}: zip 解包失败 {repr(e)[:50]}')
        else:
            process_file(p, cname, f'附件{i}', fm)

# ---------- 补扫：未覆盖学院 ----------
TITLE_RE = re.compile(r'<title>([^<]+)</title>')
HIT_KW = re.compile(r'复试结果|拟录取名单|复试成绩|复试名单')
BAD_KW = re.compile(r'博士|推免|港澳台|调剂|专项|分数线|细则|方案|办法|夏令营|退役')


def handle_found_page(cname, url, tag):
    try:
        h = fetch(url, retries=0, timeout=20).decode('utf-8', 'ignore')
    except Exception:
        return
    save_raw(SCH, f'page_{tag}.html', h.encode('utf-8'))
    log_lines.append(f'{cname} {url}')
    atts = [(u, t) for u, t in ATT_LI_RE.findall(h)]
    seen = set()
    for i, (a, atext) in enumerate(atts):
        if a in seen:
            continue
        seen.add(a)
        au = absurl(url, a)
        try:
            if 'download.jsp' in au:
                d = fetch_vsb_attach(au)
                if d is None:
                    problems.append(f'{cname}: 附件验证码下载失败 {au[:70]}')
                    continue
            else:
                d = fetch(au, referer=url, retries=0, timeout=60)
        except Exception as e:
            problems.append(f'{cname}: 附件失败 {repr(e)[:50]}')
            continue
        if d[:4] == b'PK\x03\x04':
            ext = '.zip'
        elif d[:4] == b'%PDF':
            ext = '.pdf'
        else:
            continue
        p = save_raw(SCH, f'att_{tag}_{i}{ext}', d)
        log_lines.append(f'  附件 {au} {atext.strip()}')
        fm = major_from_name(atext.strip())
        if ext == '.zip':
            try:
                z = zipfile.ZipFile(io.BytesIO(d))
                for j, name in enumerate(z.namelist()):
                    if name.lower().endswith(('.pdf', '.xlsx')):
                        q = save_raw(SCH, f'att_{tag}_{i}_{j}' + os.path.splitext(name)[1], z.read(name))
                        process_file(q, cname, f'zip:{name}', major_from_name(name))
            except Exception:
                pass
        else:
            process_file(p, cname, f'{tag}附件{i}', fm)


def covered(cname):
    return any(r['college'] == cname for r in rows_all)


print('== 补扫 webplus（wdzxy/hgxy，栏目id来自细则页） ==')
for sub, cname, cat in [('wdzxy', '微电子学院', 5630), ('hgxy', '化学与化工学院', 9386)]:
    if covered(cname):
        continue
    found = False
    for nid in range(318030, 318140):
        for dt in ('0330', '0331'):
            u = f'https://{sub}.hfut.edu.cn/2026/{dt}/c{cat}a{nid}/page.htm'
            try:
                h = fetch(u, retries=0, timeout=8).decode('utf-8', 'ignore')
            except Exception:
                continue
            if len(h) < 3000:
                continue
            m = TITLE_RE.search(h)
            t = (m.group(1) if m else '').strip()
            if '2026' in t and HIT_KW.search(t) and not BAD_KW.search(t):
                print('  hit', sub, nid, dt, t[:56])
                handle_found_page(cname, u, f'{sub}_{nid}')
                found = True
                break
        if found:
            break
    if not found:
        problems.append(f'{cname}: 名单页未找到（webplus ID 扫描无命中），该学院不产出')

print('== 补扫 vsb（ci/jyxy/wlxy/som） ==')
for sub, cname, tid, lo, hi in [('ci', '计算机与信息学院', 1063, 16362, 16470),
                                ('jyxy', '建筑与艺术学院', 1047, 5435, 5545),
                                ('wlxy', '物理学院', 1047, 3927, 4040),
                                ('som', '管理学院', 1004, 8281, 8460)]:
    if covered(cname):
        continue
    found = False
    for nid in range(lo, hi):
        u = f'http://{sub}.hfut.edu.cn/info/{tid}/{nid}.htm'
        try:
            h = fetch(u, retries=0, timeout=8).decode('utf-8', 'ignore')
        except Exception:
            continue
        m = TITLE_RE.search(h)
        t = (m.group(1) if m else '').strip()
        if '2026' in t and HIT_KW.search(t) and not BAD_KW.search(t):
            print('  hit', sub, nid, t[:56])
            handle_found_page(cname, u, f'{sub}_{nid}')
            found = True
            break
    if not found:
        problems.append(f'{cname}: 名单页未找到（ID {lo}-{hi} 无命中），该学院不产出')

# ---------- 聚合 + 红线 ----------
agg = aggregate(rows_all, CODE)
bad = []
for k, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        bad.append((k, a['fushi'], tongkao))
for k, f, l in bad:
    problems.append(f'{k}: 统考录取{l} > 复试{f}（复试端不全/单端），该组不产出')
agg2 = {k: a for k, a in agg.items() if k not in {b[0] for b in bad}}

probs2, rep = verify(agg2, SCH)
problems.extend(probs2)
print(rep[0])
for b in bad:
    print('DROP', b)

src = {'site': 'hfut.edu.cn', 'label': '各学院2026硕士一志愿复试结果/拟录取名单公示',
       'article_url': 'https://yjszs.hfut.edu.cn/13533/list.htm',
       'title': '合肥工业大学各学院2026年硕士研究生招生考试一志愿复试结果公示（学院官网附件）',
       'file': '原始件/合肥工业大学/'}
path, n = emit_migration(SCH, CODE, agg2, src, MIG,
                         scope_extra='一志愿名单（无调剂混入）；单独考试行已剔除；'
                                     '双端判定：名单含未录取行方为双端，全录取名单按单端剔除')
print('migration:', path, 'rows:', n)
out_json(SCH, {'report': rep, 'problems': problems,
               'agg': {str(k): {kk: vv for kk, vv in a.items() if kk != 'names'}
                       for k, a in agg.items()}}, '聚合.json')
log_source(SCH, ['==== 2026 复录比采集 v2（0133） ===='] + log_lines + ['problems:'] + problems)
print('DONE', n)
