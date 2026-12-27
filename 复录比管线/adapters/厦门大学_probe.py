# -*- coding: utf-8 -*-
"""厦门大学 2026 复录比推算 · 第一步：下载侦察。
复试端：聚创汇总页(m.juyingonline.com/news/357818.html)收集的各院系官方一志愿复试名单
        (sm.xmu.edu.cn 管理学院/会计学系附件已随公示期撤下,其余院系站点逐一尝试);
录取端：全校拟录取名单(不含推免)PDF 官方文件镜像(img.gaokaozhitongche.com 转存
        zs.xmu.edu.cn 2026-05-08 公示件, 52页)。
本脚本只做下载与盘点，解析在 厦门大学_run.py。
"""
import sys, os, re, json, time, html as H
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source

SCHOOL = '厦门大学'
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

def sniff(data):
    if data[:4] == b'%PDF':
        return '.pdf'
    if data[:2] == b'PK':
        return '.xlsx'
    if data[:8].startswith(b'\xd0\xcf\x11\xe0'):
        return '.xls'
    if b'<html' in data[:500].lower() or b'<HTML' in data[:500]:
        return '.html'
    return None

def main():
    links = json.load(open(os.path.join(RAW, '复试名单链接.json'), encoding='utf-8'))
    results = []
    for i, (u, label) in enumerate(links):
        label = re.sub(r'[\\/:*?"<>|【】]', '', label)[:50]
        fn = f'fushi_{i:02d}_{label}'
        hit = None
        for ext_try in ('',):
            try:
                d = fetch(u)
            except Exception as e:
                results.append((u, label, f'FETCH_FAIL {repr(e)[:60]}'))
                print('FAIL', label[:30], repr(e)[:60])
                break
            ext = sniff(d)
            if ext == '.html':
                # 页面：找附件
                h = d.decode('utf-8', 'ignore')
                save_raw(SCHOOL, fn + '.html', d)
                subs = re.findall(r'(?:href|src)="([^"]+)"', h)
                got = 0
                for s in subs:
                    s = H.unescape(s)
                    if not re.search(r'(download\.jsp|_upload|\.pdf|\.xlsx?|virtual_attach)', s, re.I):
                        continue
                    if re.search(r'\.(docx?|css|js|png|jpg|gif)($|\?)', s, re.I):
                        continue
                    if s.startswith('/'):
                        from urllib.parse import urlparse
                        p = urlparse(u)
                        s = f'{p.scheme}://{p.netloc}{s}'
                    elif not s.startswith('http'):
                        s = u.rsplit('/', 1)[0] + '/' + s
                    try:
                        d2 = fetch(s, referer=u)
                    except Exception as e:
                        print('  attach FAIL', s[:80], repr(e)[:50])
                        continue
                    ext2 = sniff(d2)
                    if ext2 in ('.pdf', '.xlsx'):
                        fn2 = f'{fn}_att{got}{ext2}'
                        save_raw(SCHOOL, fn2, d2)
                        print('  OK', fn2, len(d2))
                        got += 1
                results.append((u, label, f'HTML att={got}'))
                hit = got
            elif ext in ('.pdf', '.xlsx'):
                save_raw(SCHOOL, fn + ext, d)
                results.append((u, label, f'OK {ext} {len(d)}B'))
                print('OK', fn + ext, len(d))
            else:
                results.append((u, label, f'DEAD/UNKNOWN {len(d)}B'))
                print('DEAD', label[:30], len(d))
            break
        time.sleep(0.3)
    save_raw(SCHOOL, '下载结果.json', json.dumps(results, ensure_ascii=False, indent=1))
    ok = sum(1 for _, _, s in results if s.startswith('OK') or (s.startswith('HTML att=') and not s.endswith('att=0')))
    print(f'可用 {ok}/{len(results)}')

if __name__ == '__main__':
    main()
