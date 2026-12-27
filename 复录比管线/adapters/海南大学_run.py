#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""海南大学 2026 复录比推算（迁移号 0171）。
复试端: 25 个学院《复试考生名单》附件（att_manifest.json，单端名单）。
录取端: 全校拟录取名单PDF（含学院代码/专业代码，表格每页有表头）。
配对: 复试考生编号 ∩ 拟录取编号 = 统考录取（一志愿复试名单天然不含调剂）。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_xlsx_rows, parse_pdf_tables, aggregate, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '海南大学'
CODE = '10589'
MIG_NO = 171
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

CAND_RE = re.compile(r'(1\d{14})')
CODE6 = re.compile(r'^\d{6}$')

def rows_from_cells(table_rows, college):
    """从二维表行里按内容提取：cand、6位代码、代码后首个文本=专业、含'全'的单元格=学习方式。
    单元格内换行会把15位编号拆断，先把各单元格空白全部去掉再匹配。"""
    out, skipped = [], 0
    for r in table_rows:
        r = [re.sub(r'\s+', '', c or '') for c in r]
        line = ' '.join(c for c in r if c)
        m = CAND_RE.search(line)
        if not m:
            continue
        cand = m.group(1)
        if any(k in line for k in ('缺考', '放弃', '未参加')):
            skipped += 1
            continue
        code, code_j = '', None
        for j, c in enumerate(r):
            c2 = (c or '').strip().replace('\n', '')
            if CODE6.match(c2):
                code, code_j = c2, j
                break
        major = ''
        if code_j is not None:
            for c in r[code_j + 1:]:
                c2 = (c or '').strip().replace('\n', '')
                if c2 and not re.fullmatch(r'[\d.]+', c2):
                    major = c2
                    break
        mode = ''
        for c in r:
            c2 = (c or '').replace('\n', '')
            if '非全' in c2:
                mode = '非全日制'
                break
            if '全日制' in c2:
                mode = '全日制'
        major = re.sub(r'\s+', '', major)
        out.append({'college': college, 'code': code, 'major': major,
                    'direction': mode or '全日制', 'cand': cand,
                    'kind': '复试', 'note': ''})
    return out, skipped

def parse_xls_rows(path):
    """老格式 xls → list[list[str]]（xlrd）。"""
    import xlrd
    wb = xlrd.open_workbook(path)
    sh = wb.sheet_by_index(0)
    rows = []
    for i in range(sh.nrows):
        cells = [str(sh.cell_value(i, j)).strip() for j in range(sh.ncols)]
        cells = [c[:-2] if c.endswith('.0') else c for c in cells]
        if any(cells):
            rows.append(cells)
    return rows

def parse_scanned_pdf(path, college):
    """扫描PDF(无文本层) → rapidocr 编号锚点行。"""
    import pymupdf
    from rapidocr_onnxruntime import RapidOCR
    ocr = RapidOCR(use_cls=False)
    doc = pymupdf.open(path)
    out = []
    CAND15 = re.compile(r'^\d{15}$')
    for pno in range(doc.page_count):
        pix = doc[pno].get_pixmap(dpi=130)
        tmp = os.path.join(RAW, '_scan_tmp.png')
        pix.save(tmp)
        res, _ = ocr(tmp)
        if not res:
            continue
        boxes = [(b[0][0], b[0][1], t) for b, t, _ in res]
        # 编号可能被竖排拆成 14+1~3 两行：找 14 位锚点，拼紧邻下方同列数字
        anchors = []
        for ax, ay, t in boxes:
            tt = re.sub(r'\D', '', t)
            if CAND15.match(tt):
                anchors.append((ax, ay, tt))
            elif re.fullmatch(r'\d{14}', tt):
                tail = ''
                for bx, by, t2 in boxes:
                    u2 = re.sub(r'\D', '', t2)
                    if abs(bx - ax) < 40 and 4 < by - ay < 30 and re.fullmatch(r'\d{1,3}', u2):
                        tail = u2
                        break
                if tail and len(tt + tail) == 15:
                    anchors.append((ax, ay, tt + tail))
                elif not tail:
                    # 末位 OCR 识别不出：保留14位前缀，配对时用前缀匹配
                    anchors.append((ax, ay, tt))
        for ax, ay, tt in anchors:
            row = sorted([(x, tx) for x, y, tx in boxes if abs(y - ay) <= 6])
            txt = ' '.join(tx for _, tx in row)
            code, major, mode = '', '', ''
            mcode = re.search(r'\b(\d{6})\b', txt.replace(tt, ' '))
            if mcode:
                code = mcode.group(1)
                after = txt[mcode.end():].strip()
                mm = re.match(r'[\u4e00-\u9fffA-Za-z（(][^\d]{1,25}', after)
                if mm:
                    major = mm.group(0).strip()
            if '非全' in txt:
                mode = '非全日制'
            elif '全' in txt:
                mode = '全日制'
            out.append({'college': college, 'code': code, 'major': major,
                        'direction': mode or '全日制', 'cand': tt,
                        'kind': '复试', 'note': 'ocr'})
    try:
        os.remove(os.path.join(RAW, '_scan_tmp.png'))
    except OSError:
        pass
    return out, 0

def parse_att(path, college):
    low = path.lower()
    if low.endswith('.xlsx'):
        return rows_from_cells(parse_xlsx_rows(path), college)
    if low.endswith('.xls'):
        return rows_from_cells(parse_xls_rows(path), college)
    if low.endswith('.pdf'):
        import pymupdf
        doc = pymupdf.open(path)
        textlen = sum(len(p.get_text()) for p in doc[:2])
        doc.close()
        if textlen < 50:
            return parse_scanned_pdf(path, college)
        out, sk = [], 0
        for pno, t in parse_pdf_tables(path):
            o, s = rows_from_cells(t, college)
            out += o
            sk += s
        return out, sk
    return [], 0

def luqu_set():
    s = set()
    n = 0
    for pno, t in parse_pdf_tables(os.path.join(RAW, '全校拟录取名单.pdf')):
        for r in t:
            line = ' '.join(c for c in r if c)
            m = CAND_RE.search(line)
            if m:
                s.add(m.group(1))
                n += 1
    return s, n

MAJOR_908 = {'090800': '水产', '095134': '渔业发展'}

def fushi_908():
    """908 扫描件：编号末位OCR不可靠且前缀重复，用OCR行数构造唯一伪编号复试行。
    code 大多行识别为空：按 y 排序后全局跨页继承（边界页内前段仍为上一专业）。"""
    data = json.load(open(os.path.join(RAW, '_908_ocr.json'), encoding='utf-8'))
    out, i = [], 0
    # 首非空 code 作为初始值（名单开头若干行 OCR 未识别 code，与其后同专业）
    first = ''
    for page in data:
        for r in page:
            if r['code']:
                first = r['code']
                break
        if first:
            break
    cur_code = first
    for page in data:
        for r in sorted(page, key=lambda r: r['y']):
            if r['code']:
                cur_code = r['code']
            code = r['code'] or cur_code
            out.append({'college': '海洋生物与水产学院', 'code': code,
                        'major': MAJOR_908.get(code, ''), 'direction': r['mode'],
                        'cand': f'908ocr{i:04d}', 'kind': '复试', 'note': 'ocr计数行'})
            i += 1
    return out

def luqu_by_college908():
    """全校拟录取PDF中学院代码=908的行 → 拟录取标准行(真实编号,可识别调剂)。"""
    out = []
    for pno, t in parse_pdf_tables(os.path.join(RAW, '全校拟录取名单.pdf')):
        for r in t:
            cells = [re.sub(r'\s+', '', c or '') for c in r]
            line = ' '.join(cells)
            m = CAND_RE.search(line)
            if not m:
                continue
            # 列: 总序 姓名 考生编号 学院代码 学院名称 专业代码 专业名称 方向代码 方向名称 学习方式
            idx = None
            for j, c in enumerate(cells):
                if m.group(1) in c:
                    idx = j
                    break
            if idx is None or idx + 5 >= len(cells) or cells[idx + 1] != '908':
                continue
            code = cells[idx + 3]
            major = cells[idx + 4]
            mode = '非全日制' if any('非全' in c for c in cells[idx:]) else '全日制'
            out.append({'college': '海洋生物与水产学院', 'code': code, 'major': major,
                        'direction': mode, 'cand': m.group(1), 'kind': '拟录取', 'note': ''})
    return out

def main():
    man = json.load(open(os.path.join(RAW, 'att_manifest.json'), encoding='utf-8'))
    all_rows, stats, problems = [], {}, []
    for k, v in sorted(man.items()):
        if 'file' not in v:
            if 'error' in v:
                problems.append(f"附件下载失败 {v.get('label','')}: {v['error']}")
            continue
        f = v['file']
        college = v.get('college', '')
        p = os.path.join(RAW, f)
        if f.startswith('att_908_'):
            # 扫描件编号不可可靠配对：复试端OCR计数行 + 拟录取端按学院代码908配对
            rows = fushi_908()
            sk = 0
            luqu908 = luqu_by_college908()
            stats[f] = {'rows': len(rows), 'luqu908': len(luqu908), 'college': college,
                        'note': '扫描件编号末位OCR不可靠,复试端按OCR行数计数,录取端按学院代码908配对'}
            all_rows.extend(rows)
            all_rows.extend(luqu908)
            print(f, college, 'fushi', len(rows), 'luqu', len(luqu908), flush=True)
            continue
        rows, sk = parse_att(p, college)
        stats[f] = {'rows': len(rows), 'absent_skip': sk, 'college': college}
        all_rows.extend(rows)
        print(f, college, 'rows', len(rows), flush=True)
    lq, n_lq = luqu_set()
    lq14 = {c[:14] for c in lq}
    print('拟录取编号行', n_lq, '去重', len(lq), flush=True)
    n_match = 0
    for r in list(all_rows):
        if r['kind'] != '复试':
            continue
        c = r['cand']
        if c in lq or (len(c) == 14 and c in lq14):
            all_rows.append(dict(r, kind='拟录取'))
            n_match += 1
    print('配对录取', n_match, flush=True)
    agg = aggregate(all_rows, CODE)
    # 组级红线：统考录取>复试 → 复试端不全，该组剔除并记 problems
    bad = [k for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']]
    for k in bad:
        a = agg.pop(k)
        problems.append(f'复试端不全(录取{a["luqu"]}>复试{a["fushi"]}),该组剔除: {k}')
    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '海南大学研究生院',
        'label': '海南大学2026年硕士研究生拟录取名单+各学院复试考生名单',
        'article_url': 'https://gs.hainanu.edu.cn/',
        'title': '海南大学2026年硕士研究生拟录取名单公示',
        'file': f'复录比管线/原始件/{SCHOOL}/',
    }, MIG_NO, scope_extra=('复试端=各学院复试考生名单附件(一志愿)；录取端=全校拟录取名单PDF；'
                            '配对法:复试考生编号∩拟录取编号=统考录取,一志愿复试名单不含调剂生'))
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'luqu_rows': n_lq, 'matched': n_match, 'mig': MIG_NO, 'rows': n})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[run] mig {MIG_NO:04d} rows {n} matched {n_match}'])

if __name__ == '__main__':
    main()
