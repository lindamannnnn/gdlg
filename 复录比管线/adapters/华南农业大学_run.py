# -*- coding: utf-8 -*-
"""华南农业大学 2026 复录比推算（迁移 0222）。
来源: 研招网汇总页「各学院2026年硕士研究生复试结果公示(第一志愿)」
      https://yzb.scau.edu.cn/_t170/2026/0326/c2138a430247/page.htm → 30个学院公示页(HTML双端表)
口径: 复试人数=各学院一志愿复试结果公示中参加复试人数(候补计入复试,放弃/缺考行剔除);
      统考录取=拟录取(一志愿表内均为10564考生,调剂自动剔除);
      增补/递补录取(另页)未计入,统考录取略偏低;调剂批次未计入。
"""
import sys, os, re
from urllib.parse import urljoin
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, html_tables, parse_both_ends_table,
                      parse_xlsx_rows, parse_pdf_tables,
                      aggregate, verify, emit_migration, out_json)

ATTACH = re.compile(r'href="([^"]+\.(?:pdf|xlsx?))"', re.I)

SCHOOL, CODE, MIG = '华南农业大学', '10564', 222
HUB = 'https://yzb.scau.edu.cn/_t170/2026/0326/c2138a430247/page.htm'

# (url, college) — 仅「复试结果公示(第一志愿)」页; 增补/递补/调剂页不收
SOURCES = [
    ('https://ggglxy.scau.edu.cn/2026/0326/c13179a430191/page.htm', '公共管理学院'),
    ('https://ggglxy.scau.edu.cn/2026/0327/c13179a430278/page.htm', '公共管理学院'),
    ('https://ggglxy.scau.edu.cn/2026/0327/c13179a430381/page.htm', '公共管理学院'),
    ('https://ggglxy.scau.edu.cn/2026/0328/c13179a430398/page.htm', '公共管理学院'),
    ('https://ggglxy.scau.edu.cn/2026/0328/c13179a430393/page.htm', '公共管理学院'),
    ('https://wcce.scau.edu.cn/2026/0327/c4275a430270/page.htm', '水利与土木工程学院'),
    ('https://webplus.scau.edu.cn/_s363/2026/0327/c19631a430296/page.psp', '生物质学院'),
    ('https://webplus.scau.edu.cn/_s25/2026/0328/c18102a430397/page.psp', '兽医学院'),
    ('https://webplus.scau.edu.cn/_s25/2026/0329/c18102a430442/page.psp', '兽医学院'),
    ('https://cmce.scau.edu.cn/2026/0327/c19692a430292/page.htm', '材料与化学工程学院'),
    ('https://zyhjxy.scau.edu.cn/2026/0328/c13018a430383/page.htm', '资源环境学院'),
    ('https://zyhjxy.scau.edu.cn/2026/0329/c13018a430413/page.htm', '资源环境学院'),
    ('https://mkszyxy.scau.edu.cn/2026/0328/c16223a430400/page.htm', '马克思主义学院'),
    ('https://gcxy.scau.edu.cn/2026/0329/c2105a430435/page.htm', '工程学院'),
    ('https://spxy.scau.edu.cn/2026/0329/c6187a430431/page.htm', '食品学院'),
    ('https://spxy.scau.edu.cn/2026/0330/c6187a430553/page.htm', '食品学院'),
    ('https://spxy.scau.edu.cn/2026/0331/c6187a430685/page.htm', '食品学院'),
    ('https://sfs.scau.edu.cn/2026/0330/c3518a430479/page.htm', '外国语学院'),
    ('https://dzxy.scau.edu.cn/2026/0328/c9675a430384/page.htm', '人工智能与低空技术学院'),
    ('https://dzxy.scau.edu.cn/2026/0329/c9675a430436/page.htm', '人工智能与低空技术学院'),
    ('https://lf.scau.edu.cn/2026/0330/c888a430471/page.htm', '林学与风景园林学院'),
    ('https://dongke.scau.edu.cn/2026/0330/c10696a430470/page.htm', '动物科学学院'),
    ('https://cem.scau.edu.cn/2026/0327/c5593a430363/page.htm', '经济管理学院'),
    ('https://cem.scau.edu.cn/2026/0330/c5593a430588/page.htm', '经济管理学院'),
    ('https://cem.scau.edu.cn/2026/0403/c5593a431144/page.htm', '经济管理学院'),
    ('https://rw.scau.edu.cn/2026/0328/c3688a430395/page.htm', '人文与法学学院'),
    ('https://zb.scau.edu.cn/2026/0330/c11946a430514/page.htm', '植物保护学院'),
    ('https://nxy.scau.edu.cn/2026/0330/c14465a430510/page.htm', '农学院'),
    ('https://hy.scau.edu.cn/2026/0330/c5388a430585/page.htm', '海洋学院'),
    ('https://hy.scau.edu.cn/2026/0331/c5388a430679/page.htm', '海洋学院'),
    ('https://info.scau.edu.cn/2026/0330/c3773a430567/page.htm', '数学与信息学院、软件学院'),
    ('https://yy.scau.edu.cn/2026/0330/c2448a430590/page.htm', '园艺学院'),
    ('https://art.scau.edu.cn/2026/0401/c10860a430846/page.htm', '艺术学院'),
    ('https://life.scau.edu.cn/2026/0330/c10678a430550/page.htm', '生命科学学院'),
]

BAD_ROW = re.compile(r'放弃|缺考')

def main():
    all_rows, stats = [], {}
    for i, (url, college) in enumerate(SOURCES):
        fn = f'src_{i:02d}_{college}.html'
        local = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                             '原始件', SCHOOL, fn)
        if not os.path.exists(local):
            try:
                data = fetch(url)
                save_raw(SCHOOL, fn, data)
            except Exception as e:
                stats[fn] = {'error': str(e)}
                print(f'FAIL {url}: {e}')
                continue
        html = open(local, encoding='utf-8', errors='ignore').read()
        tables = html_tables(html)
        rows_all, inherited = [], None
        for t in tables:
            # 剔除 放弃/缺考 行（不计复试）
            t2 = [r for r in t if not BAD_ROW.search(''.join(r))]
            rows, s2 = parse_both_ends_table(t2, college=college, inherited_cols=inherited)
            if isinstance(s2, dict) and s2.get('_cols'):
                inherited = s2['_cols']
            rows_all.extend(rows)
        stats[fn] = {'tables': len(tables), 'rows': len(rows_all)}
        # 回退: 页面无 inline 双端表 → 下载附件(xlsx/xls/pdf)解析
        if not rows_all:
            for link in dict.fromkeys(ATTACH.findall(html)):
                aurl = urljoin(url, link)
                ext = aurl.rsplit('.', 1)[-1].lower()
                afn = fn.replace('.html', f'_att.{ext}')
                alocal = os.path.join(os.path.dirname(local), afn)
                if not os.path.exists(alocal):
                    try:
                        save_raw(SCHOOL, afn, fetch(aurl))
                    except Exception as e:
                        print(f'  ATTACH FAIL {aurl}: {e}')
                        continue
                try:
                    if ext in ('xlsx', 'xls'):
                        if ext == 'xls':
                            import xlrd
                            wb = xlrd.open_workbook(alocal)
                            sheets = [[[('' if v is None else str(v).strip())
                                        for v in sh.row_values(r)]
                                       for r in range(sh.nrows)] for sh in wb.sheets()]
                        else:
                            import openpyxl
                            wb = openpyxl.load_workbook(alocal, data_only=True, read_only=True)
                            sheets = [[[('' if v is None else str(v).strip()) for v in r]
                                       for r in ws.iter_rows(values_only=True)]
                                      for ws in wb.worksheets]
                        # 年份校验: 附件首行含非2026年份(如2025旧表)→ 跳过该附件
                        head_txt = ' '.join(' '.join(r) for r in (sheets[0][:2] if sheets else []))
                        if re.search(r'20(1\d|2[0-5])\s*年', head_txt):
                            print(f'  skip {afn}: 非2026年附件({head_txt[:40]})')
                            continue
                        inherited = None
                        for sh in sheets:
                            sh = [r for r in sh if any(r) and not BAD_ROW.search(''.join(r))]
                            rows, s2 = parse_both_ends_table(sh, college=college,
                                                             inherited_cols=inherited)
                            if isinstance(s2, dict) and s2.get('_cols'):
                                inherited = s2['_cols']
                            rows_all.extend(rows)
                    elif ext == 'pdf':
                        inherited = None
                        for _pno, t in parse_pdf_tables(alocal):
                            t = [r for r in t if any((c or '') for c in r)
                                 and not BAD_ROW.search(''.join(c or '' for c in r))]
                            rows, s2 = parse_both_ends_table(t, college=college,
                                                             inherited_cols=inherited)
                            if isinstance(s2, dict) and s2.get('_cols'):
                                inherited = s2['_cols']
                            rows_all.extend(rows)
                    print(f'  attach {afn}: rows={len(rows_all)}')
                except Exception as e:
                    print(f'  ATTACH PARSE FAIL {afn}: {e}')
            stats[fn]['rows'] = len(rows_all)
        print(f'{fn}: tables={len(tables)} rows={len(rows_all)}')
        all_rows.extend(rows_all)
    if not all_rows:
        print('NO ROWS, abort')
        out_json(SCHOOL, {'stats': stats}, name='失败.json')
        return
    agg = aggregate(all_rows, CODE)
    problems, report = verify(agg, SCHOOL)
    bad = {k: a for k, a in agg.items() if a['luqu'] - a['luqu_tiaoji'] > a['fushi']}
    for k, a in bad.items():
        problems.append(f'{k} 统考录取{a["luqu"]-a["luqu_tiaoji"]}>复试{a["fushi"]}, 该组剔除')
        del agg[k]
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yzb.scau.edu.cn',
        'label': '华南农业大学各学院2026年硕士研究生复试结果公示(第一志愿)',
        'article_url': HUB,
        'title': '各学院2026年硕士研究生复试结果公示(第一志愿)',
        'file': '复录比管线/原始件/华南农业大学/',
    }, MIG, scope_extra='学院级一志愿复试结果公示双端表(HTML页内表或xlsx/pdf附件;拟录取/不予录取/候补);'
                        '候补计入复试人数;备注含放弃/缺考的行不计复试;'
                        '增补录取/递补录取(另页公示)未计入,统考录取略偏低;调剂批次未计入;'
                        '食品学院/人文与法学学院/海洋学院公示页已410无法采集,缺口3学院')
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG, 'rows_out': n, 'groups': len(agg)})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[run] {len(SOURCES)} sources -> {n} rows, mig {MIG:04d}', HUB]
               + [u for u, _ in SOURCES])

if __name__ == '__main__':
    main()
