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

if __name__ == '__main__':
    print('pipeline helpers OK; next migration no:', next_mig_no())
