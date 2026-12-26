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
    for i, src in enumerate(cfg.SOURCES):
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
        for t in tables:
            rows, s2 = parse_both_ends_table(t, college=src.get('college', ''),
                                             default_direction=src.get('direction', ''))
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
