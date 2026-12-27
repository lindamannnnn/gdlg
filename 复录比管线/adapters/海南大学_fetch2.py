#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""海南大学 第二轮：从已缓存学院页提取 VSB download.jsp 名单附件并下载。
产出 原始件/海南大学/att_{code}_{i}.{pdf|xlsx|xls} + att_manifest.json"""
import os, re, sys, json, glob, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '海南大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

PAGE_HOST = {}  # page file -> 原页面 URL（用于 urljoin）
def page_url(code, fn):
    m = json.load(open(os.path.join(RAW, 'manifest.json'), encoding='utf-8'))
    return None

# 学院页 URL 映射（与 _fetch.py 的 PAGES 对应）
import importlib.util
spec = importlib.util.spec_from_file_location('f1', os.path.join(BASE, 'adapters', '海南大学_fetch.py'))
f1 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(f1)
PAGES = f1.PAGES

def main():
    man = {}
    mp = os.path.join(RAW, 'att_manifest.json')
    if os.path.exists(mp):
        man = json.load(open(mp, encoding='utf-8'))
    for code, (name, urls) in PAGES.items():
        for u in urls:
            if u.endswith('.pdf'):
                continue
            tag = u.rsplit('/', 1)[-1].replace('.htm', '')
            fn = f'{code}_{tag}_page.html'
            fp = os.path.join(RAW, fn)
            if not os.path.exists(fp):
                continue
            h = open(fp, encoding='utf-8', errors='ignore').read()
            links = re.findall(r'href="([^"]*download\.jsp[^"]*)"[^>]*>([\s\S]{0,120}?)</a>', h)
            i = 0
            for href, txt in links:
                label = re.sub(r'<[^>]+>|\s+', '', txt)
                if '名单' not in label:
                    continue
                if any(k in label for k in ('推免', '调剂', '港澳台')):
                    continue
                au = urllib.parse.urljoin(u, href)
                key = f'{code}_{i}'
                if key in man:
                    i += 1
                    continue
                try:
                    data = fetch(au, referer=u)
                except Exception as e:
                    print('FAIL', code, label[:40], e)
                    man[key] = {'label': label, 'url': au, 'error': str(e)}
                    i += 1
                    continue
                if data[:4] == b'%PDF':
                    ext = '.pdf'
                elif data[:2] == b'PK':
                    ext = '.xlsx'
                elif data[:8].startswith(b'\xd0\xcf\x11\xe0'):
                    ext = '.xls'
                else:
                    print('UNKNOWN', code, label[:40], data[:20])
                    man[key] = {'label': label, 'url': au, 'error': 'unknown type'}
                    i += 1
                    continue
                safe = re.sub(r'[\\/:*?"<>|\s]+', '', label)[:50]
                afn = f'att_{code}_{i}_{safe}{ext}'
                save_raw(SCHOOL, afn, data)
                man[key] = {'label': label, 'url': au, 'file': afn, 'college': name}
                print('OK', code, afn, len(data))
                i += 1
            json.dump(man, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(man, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('done', sum(1 for v in man.values() if 'file' in v), 'files')

if __name__ == '__main__':
    main()
