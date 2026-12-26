#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用学校执行器：给定 sources 列表 → fetch → parse_both_ends_table → aggregate → emit。

用法: python adapters/runner.py <config.py>
config.py 里定义:
    SCHOOL = '南开大学'
    CODE = '10055'
    SOURCES = [
        {'url': 'https://...', 'college': '计算机学院', 'file': '计算机_597350.html'},  # file 可省→自动命名
    ]
    SCOPE_EXTRA = '...'  # 可选
    MIG_NAME = None      # 可选，默认 <SCHOOL>2026复录比推算
"""
import sys, os, re, json, importlib.util

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE)
from pipeline import (fetch, save_raw, log_source, parse_any, parse_both_ends_table,
                      aggregate, verify, emit_migration, out_json, next_mig_no)

def load_config(path):
    spec = importlib.util.spec_from_file_location('cfg', path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

def main(cfg_path):
    cfg = load_config(cfg_path)
    SCHOOL, CODE = cfg.SCHOOL, cfg.CODE
    all_rows, stats = [], {}
    sources = list(cfg.SOURCES)
    # 附件展开：HTML 页面里的名单类附件(pdf/xlsx)自动追加为 source
    if getattr(cfg, 'EXPAND_ATTACHMENTS', False):
        import re as _re
        expanded = []
        for src in sources:
            if _re.search(r'\.(pdf|xlsx?|docx?)($|\?)', src['url'], _re.I):
                expanded.append(src)
                continue
            try:
                html = fetch(src['url'], referer=src.get('referer')).decode('utf-8', 'ignore')
            except Exception as e:
                print(f'  expand FAIL {src["url"]}: {e}')
                continue
            save_raw(SCHOOL, 'page_' + src['url'].replace('https://', '').replace('http://', '').replace('/', '_')[:80] + '.html', html)
            # 原页面本身保留（内嵌表格也要解析；附件与其重复时按考生编号去重）
            expanded.append(src)
            base = src['url']
            links = _re.findall(r'(?:href|src)="([^"]+\.(?:pdf|xlsx?|docx?)(?:\?[^"]*)?)"', html, _re.I)
            # VSB 附件下载器链接
            links += _re.findall(r'(?:href|src)="([^"]*download\.jsp[^"]*)"', html, _re.I)
            added = 0
            for lk in links:
                if lk.startswith('/'):
                    from urllib.parse import urlparse
                    host = urlparse(base)
                    lk = f'{host.scheme}://{host.netloc}{lk}'
                elif not lk.startswith('http'):
                    lk = base.rsplit('/', 1)[0] + '/' + lk
                if _re.search(r'\.docx?($|\?)', lk, _re.I):
                    continue  # doc 跳过（多为体检表等）
                # 立即下载并嗅探类型
                try:
                    data = fetch(lk, referer=base)
                except Exception as e:
                    print(f'    attach FAIL {lk[:90]}: {e}')
                    continue
                if data[:4] == b'%PDF':
                    ext = '.pdf'
                elif data[:2] == b'PK':
                    ext = '.xlsx'
                elif data[:8].startswith(b'\xd0\xcf\x11\xe0'):
                    ext = '.xls'   # 老格式，openpyxl 读不了，跳过
                else:
                    ext = None
                if not ext:
                    continue
                fn = f"{src.get('college','')}_{added:02d}{ext}"
                save_raw(SCHOOL, fn, data)
                expanded.append({'url': lk, 'college': src.get('college', ''),
                                 'direction': src.get('direction', ''), 'file': fn})
                added += 1
            print(f'  expand {src.get("college","")}: +{added} attachments')
        sources = expanded
    for i, src in enumerate(sources):
        url = src['url']
        ext = '.pdf' if url.lower().endswith('.pdf') else ('.xlsx' if url.lower().endswith(('.xlsx', '.xlsm')) else '.html')
        fn = src.get('file') or f'src_{i:02d}{ext}'
        local = os.path.join(BASE, '原始件', SCHOOL, fn)
        if not os.path.exists(local):
            try:
                data = fetch(url, referer=src.get('referer'))
                save_raw(SCHOOL, fn, data)
            except Exception as e:
                stats[fn] = {'error': str(e)}
                print(f'  FAIL {url} -> {e}')
                continue
        else:
            pass
        tables = parse_any(local)
        rows_all, st = [], {'files_tables': len(tables)}
        inherited = None  # 跨页续页继承列映射
        for t in tables:
            rows, s2 = parse_both_ends_table(t, college=src.get('college', ''),
                                             default_direction=src.get('direction', ''),
                                             inherited_cols=inherited)
            if isinstance(s2, dict) and s2.get('_cols'):
                inherited = s2['_cols']
            rows_all.extend(rows)
        stats[fn] = {'tables': len(tables), 'rows': len(rows_all), 'college': src.get('college', '')}
        all_rows.extend(rows_all)
        print(f'  {fn}: tables={len(tables)} rows={len(rows_all)}')
    if not all_rows:
        print('NO ROWS, abort')
        out_json(SCHOOL, {'stats': stats}, name='失败.json')
        return
    agg = aggregate(all_rows, CODE)
    problems, report = verify(agg, SCHOOL)
    mig = next_mig_no()
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': getattr(cfg, 'SITE', SCHOOL + '研究生招生'),
        'label': getattr(cfg, 'LABEL', SCHOOL + '2026年硕士研究生复试结果公示(学院级名单)'),
        'article_url': cfg.SOURCES[0]['url'],
        'title': getattr(cfg, 'TITLE', SCHOOL + '2026年硕士研究生复试结果公示'),
        'file': f'复录比管线/原始件/{SCHOOL}/',
    }, mig, scope_extra=getattr(cfg, 'SCOPE_EXTRA', '学院级单表含复试+拟录取两端;调剂按名单备注或考生编号前5位识别'))
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report, 'mig': mig, 'rows': n})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[runner] {len(cfg.SOURCES)} sources -> {n} rows, mig {mig:04d}'] + [s['url'] for s in cfg.SOURCES])

if __name__ == '__main__':
    main(sys.argv[1])
