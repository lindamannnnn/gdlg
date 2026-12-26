#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E5 复录比推算管线 · 公共组件。

用法（在适配器里）：
    from pipeline import fetch, save_raw, parse_xlsx_rows, parse_pdf_tables, \
        aggregate, emit_migration, CAND_RE

适配器职责：fetch 名单 → parse 成标准行 → 调 aggregate → emit_migration。
标准行 dict:
    {college, code, major, direction, cand (考生编号), name, kind ('复试'|'拟录取'), note}
"""
import os, re, sys, json, time, sqlite3, urllib.request, urllib.error, ssl, gzip
from collections import defaultdict

BASE = os.path.dirname(os.path.abspath(__file__))
RAW_DIR = os.path.join(BASE, '原始件')
OUT_DIR = os.path.join(BASE, '输出')
MIG_DIR = os.path.normpath(os.path.join(BASE, '..', 'migrations'))
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36'
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

CAND_RE = re.compile(r'\b(1[0-9]{14})\b')          # 15 位考生编号（202x 年起 1 开头）
CAND_RE_LOOSE = re.compile(r'\b(\d{15})\b')        # 更宽松
CODE6_RE = re.compile(r'\b(\d{6})\b')              # 专业代码 6 位
CODE6J_RE = re.compile(r'\b(\d{5}[0-9A-Z]\d?|\d{6})\b')

def fetch(url, referer=None, timeout=40, retries=2):
    """下载 URL → bytes。自动处理 gzip。失败重试。"""
    last = None
    for _ in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={
                'User-Agent': UA,
                'Accept-Encoding': 'gzip',
                'Referer': referer or url.rsplit('/', 1)[0] + '/',
            })
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                data = r.read()
                if r.headers.get('Content-Encoding') == 'gzip':
                    data = gzip.decompress(data)
                return data
        except Exception as e:
            last = e
            time.sleep(2)
    raise last

def save_raw(school, filename, data):
    d = os.path.join(RAW_DIR, school)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, filename)
    with open(p, 'wb') as f:
        f.write(data if isinstance(data, bytes) else data.encode('utf-8'))
    return p

def log_source(school, lines):
    """每校来源记录（URL + 日期 + 备注），追加写。"""
    d = os.path.join(RAW_DIR, school)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, '来源.txt'), 'a', encoding='utf-8') as f:
        for ln in lines:
            f.write(ln.rstrip() + '\n')

def parse_xlsx_rows(path, sheet=None):
    """xlsx → list[list[str]]（去掉全空行）。"""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb[sheet] if sheet else wb.active
    rows = []
    for r in ws.iter_rows(values_only=True):
        cells = [('' if v is None else str(v).strip()) for v in r]
        if any(cells):
            rows.append(cells)
    return rows

def parse_pdf_tables(path, page_filter=None):
    """PDF → list[(page_no, table)]，table = list[list[str]]。用 pymupdf find_tables。"""
    import pymupdf
    doc = pymupdf.open(path)
    out = []
    for pno, page in enumerate(doc):
        if page_filter and pno not in page_filter:
            continue
        try:
            tabs = page.find_tables()
        except Exception:
            continue
        for t in tabs:
            data = [[(c or '').strip() for c in row] for row in t.extract()]
            if data:
                out.append((pno, data))
    return out

def pdf_text_lines(path):
    import pymupdf
    doc = pymupdf.open(path)
    lines = []
    for pno, page in enumerate(doc):
        for ln in page.get_text().splitlines():
            ln = ln.strip()
            if ln:
                lines.append((pno, ln))
    return lines

def is_tiaoji(cand, school_code):
    """考生编号前 5 位 != 本校代码 → 调剂生。"""
    cand = (cand or '').strip()
    if len(cand) < 5:
        return None  # 无法判断
    return cand[:5] != school_code

def aggregate(rows, school_code):
    """标准行 → {(college, code, major, direction): {...}}。
    去重：同 kind 同 cand 只算一次。"""
    agg = {}
    seen = set()
    for r in rows:
        key = (r.get('college', ''), r.get('code', ''), r.get('major', ''), r.get('direction', ''))
        a = agg.setdefault(key, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0,
                                 'luqu_unknown_id': 0, 'names': set()})
        cand = (r.get('cand') or '').strip()
        dk = (r['kind'], cand if cand else r.get('name', ''), key)
        if dk in seen:
            continue
        seen.add(dk)
        if r['kind'] == '复试':
            a['fushi'] += 1
        else:
            a['luqu'] += 1
            tj = is_tiaoji(cand, school_code)
            if tj is True:
                a['luqu_tiaoji'] += 1
            elif tj is None:
                a['luqu_unknown_id'] += 1
    return agg

def verify(agg, school):
    """校验：录取 ≤ 复试（同学院专业方向粒度可能错位，只做全校总量校验 + 区间校验）。
    返回 (problems, report_lines)。"""
    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    ttj = sum(a['luqu_tiaoji'] for a in agg.values())
    problems = []
    if tl > tf:
        problems.append(f'全校拟录取({tl}) > 复试({tf})，名单可能不全或口径错位')
    rep = [f'{school}: 复试 {tf} / 拟录取 {tl}（其中可识别调剂 {ttj}）→ 全校复录比 {tf/max(1, tl-ttj):.2f}']
    return problems, rep

def emit_migration(school, school_code, agg, source_meta, mig_no, scope_extra=''):
    """聚合结果 → migration 文件。返回 (path, n_rows)。"""
    rows = []
    for (college, code, major, direction), a in sorted(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] == 0 or tongkao <= 0:
            continue
        ratio = f"{a['fushi']/tongkao:.2f}"
        scope = (f'复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；'
                 f'复试{a["fushi"]}/拟录取{a["luqu"]}(含调剂{a["luqu_tiaoji"]}'
                 f'{(",考生编号缺失"+str(a["luqu_unknown_id"])+"人") if a["luqu_unknown_id"] else ""})；'
                 f'{scope_extra}').replace('；；', '；')
        rows.append((school, 2026, college, code, major, direction,
                     str(a['fushi']), str(a['luqu']), '', str(tongkao), ratio,
                     source_meta['site'], source_meta['label'],
                     source_meta['article_url'], source_meta['title'],
                     source_meta['file'], scope, '官方名单推算',
                     time.strftime('%Y-%m-%d')))
    if not rows:
        return None, 0
    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {mig_no:04d}：{school} 2026 复录比推算（官方名单推算）。
来源: {source_meta['label']} — {source_meta['article_url']}
口径: 复录比=复试人数/统考录取(拟录取剔除可识别调剂,考生编号前5位!=学校代码{school_code})；
      apply_cnt=复试人数, admit_total=拟录取(未剔除), admit_tongkao=统考录取, ratio=复录比。
      {scope_extra}
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [{chr(10).join(lines)}]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='{school}' AND ky_year=2026 AND data_kind='官方名单推算'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[{school}]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='{school}' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
'''
    path = os.path.join(MIG_DIR, f'{mig_no:04d}_{school}2026复录比推算.py')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(body)
    return path, len(rows)

def out_json(school, obj, name='聚合.json'):
    d = os.path.join(OUT_DIR, school)
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, name)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=1, default=str)
    return p

def next_mig_no():
    import glob
    nums = []
    for p in glob.glob(os.path.join(MIG_DIR, '[0-9]' * 4 + '_*.py')):
        nums.append(int(os.path.basename(p)[:4]))
    return max(nums) + 1 if nums else 1

# ---------- 通用「单表双端」解析器（B类学校学院级名单） ----------

def html_tables(html):
    """HTML → list[table]，table = list[list[str]]。处理 rowspan/colspan 简单展开。"""
    from html.parser import HTMLParser

    class TP(HTMLParser):
        def __init__(self):
            super().__init__()
            self.tables = []
            self._t = None
            self._row = None
            self._cell = None
            self._rs = {}   # rowspan carry: col_idx -> (remaining, text)

        def handle_starttag(self, tag, attrs):
            a = dict(attrs)
            if tag == 'table':
                self._t = []
            elif tag == 'tr' and self._t is not None:
                self._row = []
                self._col = 0
            elif tag in ('td', 'th') and self._row is not None:
                txt = ''
                cs = int(a.get('colspan', 1) or 1)
                rs = int(a.get('rowspan', 1) or 1)
                self._cell = [txt, cs, rs]
            elif tag == 'br' and self._cell is not None:
                self._cell[0] += ' '

        def handle_data(self, data):
            if self._cell is not None:
                self._cell[0] += data

        def handle_endtag(self, tag):
            if tag in ('td', 'th') and self._cell is not None and self._row is not None:
                txt, cs, rs = self._cell
                # fill from rowspan carries first
                while self._col in self._rs:
                    rem, t2 = self._rs[self._col]
                    self._row.append(t2)
                    if rem - 1 > 0:
                        self._rs[self._col] = (rem - 1, t2)
                    else:
                        del self._rs[self._col]
                    self._col += 1
                for k in range(cs):
                    self._row.append(txt.strip())
                    if rs > 1:
                        self._rs[self._col] = (rs - 1, txt.strip())
                    self._col += 1
                self._cell = None
            elif tag == 'tr' and self._row is not None:
                # flush remaining carries
                while self._rs and self._col in self._rs:
                    rem, t2 = self._rs[self._col]
                    self._row.append(t2)
                    if rem - 1 > 0:
                        self._rs[self._col] = (rem - 1, t2)
                    else:
                        del self._rs[self._col]
                    self._col += 1
                self._t.append(self._row)
                self._row = None
                self._rs = {}
            elif tag == 'table' and self._t is not None:
                self.tables.append(self._t)
                self._t = None

    p = TP()
    p.feed(html)
    return p.tables

def _norm(s):
    return re.sub(r'\s+', '', s or '')

CAND_RE2 = re.compile(r'(?:^|\D)(\d{15})(?:\D|$)')
CODE_RE = re.compile(r'[（(]?(\d{6}|\d{5}Z\d|\d{4}Z\d{2}|\d{5}[A-Z]\d?)[）)]?')

ADMIT_YES = {'是', '拟录取', '录取', '同意录取', '通过'}
ADMIT_NO = {'否', '不录取', '不予录取', '未录取', '淘汰', '不通过', '候补', '递补', '放弃'}

def parse_both_ends_table(table, college='', default_direction='', inherited_cols=None):
    """通用「复试结果单表」解析。
    识别列：专业(代码+名称)、学习方式、考生编号、姓名、复试成绩、是否拟录取/录取结果、备注。
    行级输出 std rows: {college, code, major, direction, cand, kind, note}
      - 复试成绩为数字（含0）→ kind='复试'
      - 录取列 ∈ ADMIT_YES → 追加 kind='拟录取'，备注含'调剂'→ note='tiaoji'
      - 复试成绩为'缺考'/'——' 且录取为否 → 不计复试（记 note='缺考' 跳过）
    inherited_cols: 上一页表格解析出的列映射（PDF 跨页续页无表头时继承使用）。
    返回 (rows, stats)，stats['_cols'] 为本次使用的列映射，可传给下一页。
    """
    if not table or len(table) < 1:
        return [], {'reason': 'empty'}
    # 找表头行：含「考生编号」或「是否拟录取」或「录取结果」的行
    hi = None
    for i, row in enumerate(table[:5]):
        joined = _norm(''.join(row))
        if ('考生编号' in joined or '准考证' in joined) and ('录取' in joined or '复试' in joined):
            hi = i
            break
    if hi is None:
        # 跨页续页：无表头但首行含考生编号，继承上一页列映射
        if inherited_cols and len(table) > 0 and CAND_RE2.search(' '.join(table[0])):
            col = inherited_cols
            start = 0
        else:
            return [], {'reason': 'no_header'}
    else:
        start = None  # 下面正常流程确定
    if hi is not None:
        header = [_norm(c) for c in table[hi]]
        col = {'cand': None, 'name': None, 'major': None, 'mode': None,
               'fushi': None, 'admit': None, 'note': None, 'code': None}
        for j, h in enumerate(header):
            if col['cand'] is None and ('考生编号' in h or '准考证' in h):
                col['cand'] = j
            elif col['name'] is None and h in ('姓名', '考生姓名'):
                col['name'] = j
            elif col['mode'] is None and ('学习方式' in h or '学习形式' in h):
                col['mode'] = j
            elif col['fushi'] is None and (h == '复试成绩' or h == '复试总成绩' or h == '复试总分'):
                col['fushi'] = j
            elif col['admit'] is None and ('是否拟录取' in h or '录取结果' in h or '拟录取情况' in h
                                           or '录取情况' in h or h == '是否录取' or '是否拟录' in h
                                           or '拟录取意见' in h or '录取意见' in h
                                           or h in ('拟录取', '录取', '是否拟录取（是/否）')):
                col['admit'] = j
            elif col['note'] is None and h in ('备注', '说明'):
                col['note'] = j
            elif col['major'] is None and ('专业' in h and ('名称' in h or h in ('复试专业', '报考专业', '专业', '拟录取专业', '录取专业', '拟录取专业代码及名称'))):
                col['major'] = j
            elif col['code'] is None and h in ('专业代码', '报考专业代码'):
                col['code'] = j
        if col['cand'] is None or col['admit'] is None:
            return [], {'reason': 'missing_cols', 'header': header}
        data_rows = table[hi + 1:]
    else:
        data_rows = table
    # 专业列可能拆成 专业+专业名称 两列；major 优先含名称的列
    rows = []
    cur_major, cur_mode = '', default_direction
    n_yes = n_no = n_skip = 0
    for r in data_rows:
        if not any(r):
            continue
        cand_m = None
        for j, c in enumerate(r):
            m = CAND_RE2.search(c or '')
            if m:
                cand_m = m.group(1)
                break
        # 行内专业（新行带专业，后续行可能留空 → 继承）
        mtxt = ''
        if col['major'] is not None and col['major'] < len(r):
            mtxt = (r[col['major']] or '').strip()
            if mtxt:
                cur_major = mtxt
        if col['mode'] is not None and col['mode'] < len(r):
            m2 = (r[col['mode']] or '').strip()
            if m2:
                cur_mode = m2
        if cand_m is None:
            # 可能是「小计」或续行
            continue
        # 专业代码+名称
        code, major = '', cur_major
        if col['code'] is not None and col['code'] < len(r):
            code = (r[col['code']] or '').strip()
        if not code:
            cm = CODE_RE.search(cur_major or '')
            if cm:
                code = cm.group(1)
                major = (cur_major.replace(cm.group(0), '') or '').strip() or cur_major
        major = re.sub(r'[（(]?\s*' + re.escape(code) + r'\s*[）)]?', '', major).strip() if code else major
        major = re.sub(r'\s+', '', major).strip('（）()')
        direction = cur_mode if '非全' in (cur_mode or '') else '全日制' if '全' in (cur_mode or '') else default_direction
        admit_v = _norm(r[col['admit']] if col['admit'] < len(r) else '')
        note_v = _norm(r[col['note']] if col['note'] is not None and col['note'] < len(r) else '')
        fs_v = _norm(r[col['fushi']] if col['fushi'] is not None and col['fushi'] < len(r) else '')
        attended = col['fushi'] is None or bool(re.fullmatch(r'\d+(\.\d+)?', fs_v))
        is_yes = any(k in admit_v for k in ADMIT_YES) and '不' not in admit_v and '候补' not in admit_v and '否' not in admit_v
        if attended or is_yes:
            # 录取者必然参加了复试（个别名单复试成绩缺失/标缺考但录取的异常行一并计入）
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand_m, 'kind': '复试', 'note': ''})
        else:
            n_skip += 1
        if is_yes:
            n_yes += 1
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand_m, 'kind': '拟录取',
                         'note': 'tiaoji' if '调剂' in (note_v + admit_v) else ''})
        else:
            n_no += 1
    return rows, {'yes': n_yes, 'no': n_no, 'absent': n_skip, '_cols': col}

def parse_any(path):
    """按扩展名解析文件 → list[table]"""
    low = path.lower()
    if low.endswith('.pdf'):
        return [t for _, t in parse_pdf_tables(path)]
    if low.endswith(('.xlsx', '.xlsm')):
        rows = parse_xlsx_rows(path)
        return [rows] if rows else []
    if low.endswith(('.html', '.htm')):
        return html_tables(open(path, encoding='utf-8', errors='ignore').read())
    return []

if __name__ == '__main__':
    print('pipeline helpers OK; next migration no:', next_mig_no())
