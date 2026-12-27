# -*- coding: utf-8 -*-
"""福州大学 2026 复录比推算（B组号段 0120-0129，本校 MIG_NO=124）
数据形态: 各学院「复试结果」双端单表（含录取意见列: 拟录取/拟候补/不录取/缺考/放弃）。
  只取一志愿批次页（调剂批次页不取），考生编号前5位=10386 再行校验。
口径: 复录比=复试人数÷统考录取。复试人数剔除 缺考/放弃/弃考 行；候补不计入录取。
"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, html_tables,
                      log_source, emit_migration, out_json, CAND_RE2)

SCHOOL = '福州大学'
CODE = '10386'
MIG_NO = 124
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

# (学院, 类型, url, 备注)  类型: pdf=直接PDF, page=需从页面提取附件或解析HTML表
SOURCES = [
    ('电气工程与自动化学院', 'pdf', 'https://dqxy.fzu.edu.cn/__local/8/77/39/E2358C199122BC9F28AFC154A23_57C66F92_178FF.pdf', '学硕复试结果'),
    ('电气工程与自动化学院', 'pdf', 'https://dqxy.fzu.edu.cn/__local/3/EA/AC/3C2110020601DB3C5AFE383ABF2_C13AAFE0_1FEDF.pdf', '专硕复试结果'),
    ('机械工程及自动化学院', 'page', 'https://jxxy.fzu.edu.cn/info/1063/11924.htm', '一志愿复试结果(附件PDF)'),
    ('计算机与大数据学院', 'pdf', 'https://ccds.fzu.edu.cn/__local/8/96/E8/DA690928B523F44DAD9F83C9E01_04EFC62E_3D431.pdf', '学硕复试结果'),
    ('土木工程学院', 'pdf', 'https://civil.fzu.edu.cn/__local/3/03/05/246450E83A555C5518CE816CDAA_FC1D496D_3DDBF.pdf', '复试考生情况表'),
    ('数学与统计学院', 'page', 'https://math.fzu.edu.cn/info/1193/10088.htm', '复试结果第一批(HTML表)'),
    ('外国语学院', 'pdf', 'https://sfl.fzu.edu.cn/__local/1/C2/CD/DD4DAA8D0CAD3A3E79074FD2AFB_E81447EF_29104.pdf', '一志愿复试结果'),
    ('法学院', 'page', 'https://law.fzu.edu.cn/info/1051/13149.htm', '非全日制法律硕士复试结果'),
    ('经济与管理学院', 'pdf', 'https://jgxy.fzu.edu.cn/fuzhoudaxuejingjiyuguanlixueyuan2026nianquanrizhishuoshiyanjiushengfushiqingkuanggongshiyi.pdf', '全日制复试情况公示(一)'),
    ('经济与管理学院', 'pdf', 'https://jgxy.fzu.edu.cn/fuzhoudaxuejingjiyuguanlixueyuan2026nianquanrizhishuoshiyanjiushengfushiqingkuanggongshier.pdf', '全日制复试情况公示(二)'),
    ('环境与安全工程学院', 'page', 'https://es.fzu.edu.cn/info/1114/9704.htm', '一志愿拟录取结果(附件PDF)'),
    ('数字中国研究院(福建)', 'page', 'https://adc.fzu.edu.cn/info/1030/3216.htm', '复试考生情况(HTML表)'),
    ('图书馆', 'page', 'https://tsqb.fzu.edu.cn/info/1061/1727.htm', '复试结果(HTML表)'),
    ('物理与信息工程学院', 'page', 'https://wx.fzu.edu.cn/info/1077/4208.htm', '一志愿复试结果(附件PDF)'),
    ('化工学院', 'pdf', 'https://che.fzu.edu.cn/__local/E/5B/9A/BCDD952C3D1C9165FC4F8DE7746_9E0DE83D_460ED.pdf', '一志愿复试录取结果'),
    ('生物科学与工程学院', 'page', 'https://bio.fzu.edu.cn/info/1042/3944.htm', '一志愿复试结果(HTML表)'),
    ('马克思主义学院', 'page', 'https://marx.fzu.edu.cn/info/1014/5187.htm', '复试结果(附件XLS)'),
    ('厦门工艺美术学院', 'page', 'https://art.fzu.edu.cn/info/1056/10427.htm', '复试考生成绩及拟录(附件PDF)'),
]
# 化学学院特殊: 复试人数来自复试方案页表格(官方计数), 录取端来自拟录取名单PDF
CHEM_PLAN = 'https://chem.fzu.edu.cn/info/1134/15459.htm'
CHEM_LUQU_PAGE = 'https://chem.fzu.edu.cn/info/1136/15481.htm'

CODE_RE = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')
ABSENT_RE = re.compile(r'缺考|放弃|弃考|未参加')


def safe_name(u):
    return re.sub(r'[^\w.-]+', '_', u)[-80:]


def get(url, referer=None):
    return fetch(url, referer=referer)


def resolve_page_attachments(html):
    """从页面提取附件链接: (abs_url, 上下文文本)"""
    out = []
    for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', html, re.S):
        href, txt = m.group(1), re.sub(r'<[^>]+>', '', m.group(2))
        if re.search(r'download\.jsp|_local|\.pdf|\.xlsx?|\.docx?', href, re.I):
            if re.search(r'审查表|承诺书|政审|证明表|思想品德', txt + href):
                continue
            if href.startswith('http'):
                absu = href
            elif href.startswith('/'):
                absu = 'https://' + re.search(r'https?://([^/]+)', cur_url).group(1) + href
            else:
                absu = re.sub(r'[^/]+$', '', cur_url) + href
            out.append((absu, txt.strip()))
    return out


def parse_table_rows(tables):
    """tables: list[list[list[str]]] → 标准行 dict 列表"""
    rows = []
    for t in tables:
        for r in t:
            cells = [(c or '').replace('\n', '').replace(' ', ' ').strip() for c in r]
            joined = ' '.join(cells)
            m = CAND_RE2.search(joined)
            if not m:
                continue
            cand = m.group(1)
            code, major = '', ''
            for i, c in enumerate(cells):
                if CODE_RE.match(c):
                    code = c
                    if i + 1 < len(cells) and not CODE_RE.match(cells[i + 1]) and not re.fullmatch(r'[\d.]+', cells[i + 1]):
                        major = cells[i + 1]
                    break
            mode = ''
            for c in cells:
                if '非全' in c:
                    mode = '非全日制'
                    break
                if c == '全日制' or '全日制' in c:
                    mode = '全日制'
            houbu = '候补' in joined
            bu = bool(re.search(r'不录取|不予录取|不接收|淘汰', joined))
            luqu = ('拟录取' in joined) and not houbu and not bu
            absent = bool(ABSENT_RE.search(joined))
            rows.append(dict(cand=cand, code=code, major=major, mode=mode,
                             luqu=luqu, houbu=houbu, absent=absent, raw=joined[:120]))
    return rows


def text_rows(txt):
    """纯文本页(无法表格化)回退: 按15位编号切片"""
    rows = []
    for m in CAND_RE2.finditer(txt):
        seg = txt[m.start():m.start() + 200]
        cand = m.group(1)
        code_m = re.search(r'\b(\d{6}|\d{4}[A-Z]\d)\b', seg)
        houbu = '候补' in seg
        bu = bool(re.search(r'不录取|不予录取', seg))
        luqu = ('拟录取' in seg) and not houbu and not bu
        absent = bool(ABSENT_RE.search(seg))
        mode = '非全日制' if '非全' in seg else ('全日制' if '全日制' in seg else '')
        rows.append(dict(cand=cand, code=code_m.group(1) if code_m else '', major='',
                         mode=mode, luqu=luqu, houbu=houbu, absent=absent, raw=seg[:120]))
    return rows


def main():
    os.makedirs(RAW, exist_ok=True)
    all_rows = []
    problems = []
    log_lines = []
    for college, kind, url, note in SOURCES:
        try:
            if kind == 'pdf':
                fn = safe_name(url)
                path = os.path.join(RAW, fn)
                if not os.path.exists(path):
                    save_raw(SCHOOL, fn, get(url))
                tables = parse_pdf_tables(path)
                rows = parse_table_rows([t for _, t in tables])
            else:
                global cur_url
                cur_url = url
                fn = safe_name(url) + '.html'
                path = os.path.join(RAW, fn)
                if not os.path.exists(path):
                    save_raw(SCHOOL, fn, get(url))
                html = open(path, encoding='utf-8', errors='ignore').read()
                atts = resolve_page_attachments(html)
                rows = []
                for au, atxt in atts:
                    if not re.search(r'\.pdf|\.xlsx?|download|_local', au, re.I):
                        continue
                    try:
                        afn = safe_name(au)
                        apath = os.path.join(RAW, afn)
                        if not os.path.exists(apath):
                            save_raw(SCHOOL, afn, get(au, referer=url))
                        head = open(apath, 'rb').read(5)
                        if head.startswith(b'%PDF'):
                            tables = parse_pdf_tables(apath)
                            rows = parse_table_rows([t for _, t in tables])
                        elif head.startswith(b'\xd0\xcf\x11\xe0'):
                            # 老版 .xls (OLE2)，openpyxl 不支持，用 xlrd
                            import xlrd
                            wb = xlrd.open_workbook(apath)
                            sh = wb.sheet_by_index(0)
                            t = [[str(sh.cell_value(ri, ci) or '').strip()
                                  for ci in range(sh.ncols)]
                                 for ri in range(sh.nrows)]
                            rows = parse_table_rows([t])
                        else:
                            from pipeline import parse_xlsx_rows
                            rows = parse_table_rows([parse_xlsx_rows(apath)])
                        log_lines.append(f'{url} 附件 {au[:80]} -> {len(rows)}行')
                        break
                    except Exception as e:
                        problems.append(f'{college} 附件解析失败 {au[:60]}: {e}')
                if not rows:
                    tables = html_tables(html)
                    rows = parse_table_rows(tables)
                    if not rows:
                        txt = re.sub(r'<[^>]+>', ' ', html)
                        txt = re.sub(r'\s+', ' ', txt)
                        rows = text_rows(txt)
            nf = sum(1 for r in rows if not r['absent'] and r['cand'][:5] == CODE)
            nl = sum(1 for r in rows if r['luqu'] and r['cand'][:5] == CODE)
            print(f'{college} [{note}] 解析{len(rows)}行 复试{nf} 录取{nl}')
            log_lines.append(f'{url} | {college} {note} | 解析{len(rows)}行 复试{nf} 录取{nl}')
            for r in rows:
                r['college'] = college
            all_rows.extend(rows)
        except Exception as e:
            problems.append(f'{college} {url} 抓取/解析失败: {e}')
            print(f'{college} [{note}] ERR {e}')

    # ---- 化学学院: 方案页复试人数 + 拟录取PDF ----
    chem_pairs = []
    try:
        fn = safe_name(CHEM_PLAN) + '.html'
        path = os.path.join(RAW, fn)
        if not os.path.exists(path):
            save_raw(SCHOOL, fn, get(CHEM_PLAN))
        html = open(path, encoding='utf-8', errors='ignore').read()
        plan = {}
        for t in html_tables(html):
            for r in t:
                cells = [(c or '').strip() for c in r]
                for i, c in enumerate(cells):
                    if CODE_RE.match(c) and i + 2 < len(cells):
                        m = re.search(r'(\d+)\s*人?$', cells[i + 2])
                        if m and '复试' in ''.join(t[0]) + '一志愿':
                            plan[c] = (cells[i + 1], int(m.group(1)))
        # 更宽松: 全文找 (代码,名称,N人)
        if not plan:
            txt = re.sub(r'<[^>]+>', ' ', html)
            for m in re.finditer(r'(\d{6}|\d{4}[A-Z]\d)\s*[| ]?\s*([\u4e00-\u9fff（）()]+?)\s*[| ]?\s*全日制\s*[| ]?\s*(\d+)\s*人', txt):
                plan[m.group(1)] = (m.group(2).strip(), int(m.group(3)))
        lq_html = get(CHEM_LUQU_PAGE).decode('utf-8', errors='ignore')
        save_raw(SCHOOL, safe_name(CHEM_LUQU_PAGE) + '.html', lq_html.encode('utf-8'))
        cur_url = CHEM_LUQU_PAGE
        atts = resolve_page_attachments(lq_html)
        chem_lq = collections.Counter()
        for au, _ in atts:
            afn = safe_name(au)
            apath = os.path.join(RAW, afn)
            if not os.path.exists(apath):
                save_raw(SCHOOL, afn, get(au, referer=CHEM_LUQU_PAGE))
            for _, t in parse_pdf_tables(apath):
                for r in t:
                    joined = ' '.join((c or '') for c in r)
                    m = CAND_RE2.search(joined)
                    if not m or m.group(1)[:5] != CODE:
                        continue
                    cm = re.search(r'\b(\d{6}|\d{4}[A-Z]\d)\b', joined)
                    if cm:
                        chem_lq[cm.group(1)] += 1
            break
        for code, (name, cnt) in plan.items():
            chem_pairs.append((code, name, cnt, chem_lq.get(code, 0)))
        print(f'化学学院 方案复试{sum(p[2] for p in chem_pairs)} 拟录取(一志愿){sum(p[3] for p in chem_pairs)}')
        log_lines.append(f'{CHEM_PLAN} 一志愿复试人数表 {len(plan)}专业; {CHEM_LUQU_PAGE} 拟录取PDF')
    except Exception as e:
        problems.append(f'化学学院特殊处理失败: {e}')

    # ---- 全校拟录取名单兜底(补"录取=0"组: 物信/外国语等复试结果公示只含成绩排名、无录取意见列) ----
    LUQU_ALL = os.path.join(RAW, 'luqu_all.pdf')
    luqu_all_cnt = collections.Counter()
    if os.path.exists(LUQU_ALL):
        for _, t in parse_pdf_tables(LUQU_ALL):
            for r in t:
                cells = [(c or '').replace('\n', '').strip() for c in r]
                if len(cells) < 7:
                    continue
                cand = cells[6]
                if not re.fullmatch(r'\d{15}', cand or '') or cand[:5] != CODE:
                    continue  # 只记一志愿(编号前5位=10386); 调剂另口径剔除
                college = cells[0].replace('（', '(').replace('）', ')')
                code, mode = cells[1], cells[3]
                if not CODE_RE.match(code):
                    continue
                mode = '非全日制' if '非全' in mode else '全日制'
                luqu_all_cnt[(college, code, mode)] += 1
        log_lines.append(f'{LUQU_ALL} 全校拟录取名单(不含推免) 一志愿{sum(luqu_all_cnt.values())}行 -> 兜底录取端')
    else:
        problems.append('缺全校拟录取名单 luqu_all.pdf，录取=0组无法兜底')

    # ---- 聚合 ----
    f_cnt = collections.Counter()
    a_cnt = collections.Counter()
    seen = set()
    majors = {}
    for r in all_rows:
        if r['cand'][:5] != CODE:
            continue
        k = (r['college'], r['code'], r['major'], r['mode'])
        majors[k] = r['major']
        dk = (k, r['cand'])
        if dk in seen:
            continue
        seen.add(dk)
        if not r['absent']:
            f_cnt[k] += 1
        if r['luqu']:
            a_cnt[k] += 1

    agg = {}
    keys = set(f_cnt) | set(a_cnt)
    for k in sorted(keys):
        tf, al = f_cnt.get(k, 0), a_cnt.get(k, 0)
        if tf == 0:
            problems.append(f'无复试端 {k} 录取{al}')
            continue
        if al == 0:
            al2 = luqu_all_cnt.get((k[0], k[1], k[3]), 0)
            if al2 == 0 and not k[3]:  # 复试端未标注学习方式 → 尝试全日制/非全两键
                al2 = max(luqu_all_cnt.get((k[0], k[1], '全日制'), 0),
                          luqu_all_cnt.get((k[0], k[1], '非全日制'), 0))
            if al2 > tf:
                problems.append(f'兜底录取>复试 {k} 复试{tf}/录取{al2} (该组不产出)')
                continue
            if al2 > 0:
                agg[k] = dict(fushi=tf, luqu=al2, luqu_tiaoji=0, luqu_unknown_id=0)
                continue
            problems.append(f'录取=0 {k} 复试{tf}')
            continue
        if al > tf:
            problems.append(f'录取>复试 {k} 复试{tf}/录取{al} (该组不产出)')
            continue
        agg[k] = dict(fushi=tf, luqu=al, luqu_tiaoji=0, luqu_unknown_id=0)

    for code, name, cnt, lq in chem_pairs:
        k = ('化学学院', code, name, '全日制')
        if k in agg:
            continue
        if cnt == 0 or lq == 0:
            problems.append(f'化学学院 {code}{name} 复试{cnt}/录取{lq} 不产出')
            continue
        if lq > cnt:
            problems.append(f'化学学院 录取>复试 {code}{name} {cnt}/{lq} 不产出')
            continue
        agg[k] = dict(fushi=cnt, luqu=lq, luqu_tiaoji=0, luqu_unknown_id=0)

    tf_all = sum(a['fushi'] for a in agg.values())
    tl_all = sum(a['luqu'] for a in agg.values())
    print(f'产出组数 {len(agg)}; 复试合计 {tf_all} / 录取合计 {tl_all}')

    scope = ('复录比=复试人数÷统考录取。复试端=各学院2026年一志愿复试结果公示(双端单表,含录取意见列),'
             '剔除缺考/放弃/弃考行,候补不计入录取;录取意见=拟录取且考生编号前5位=10386记统考录取;'
             '学院公示只含成绩排名无录取意见的专业,录取端以研究生院全校拟录取名单(不含推免,'
             '考生编号前5位=10386)按(学院,专业代码,学习方式)配对兜底;'
             '化学学院复试人数取学院复试方案页一志愿复试人数表、录取端取学院拟录取名单(编号前5位=10386);'
             '调剂批次公示不纳入。')
    source_meta = dict(site='*.fzu.edu.cn',
                       label='福州大学各学院2026年一志愿复试结果公示(双端单表)',
                       article_url='https://yjsy.fzu.edu.cn/info/1077/5901.htm',
                       title='福州大学2026年硕士研究生招生复试结果公示(各学院)+研究生院拟录取名单公示',
                       file='各学院复试结果PDF/HTML/XLS')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    print('migration:', path, n, 'rows')
    log_source(SCHOOL, log_lines)
    out_json(SCHOOL, dict(rows_produced=n, fushi=tf_all, luqu=tl_all,
                          problems=problems))
    print('PROBLEMS:', len(problems))
    for p in problems[:20]:
        print('  !', p)


if __name__ == '__main__':
    main()
