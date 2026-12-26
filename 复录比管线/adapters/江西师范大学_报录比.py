# -*- coding: utf-8 -*-
"""江西师范大学 2026 报录比推算(MIG_NO=80, 混合: 官方报考统计+官方拟录取名单)
来源1: https://yz.jxnu.edu.cn/2025/1201/c6249a286630/page.htm
  《2026年硕士研究生分专业报考人数统计表》(2025-12-01)
  列: 院系所码/报考院系所/报考专业代码/报考专业名称/学习方式/少骨/士兵/普通/接收推免生人数
来源2: https://yz.jxnu.edu.cn/2026/0506/c6248a293201/page.htm 附件
  《江西师范大学2026年硕士研究生拟录取名单(公示)》PDF
  列: 考生编号/姓名/院系所码/录取院系所/录取专业代码/录取专业名称/研究方向码/学习方式/专项计划
口径: 报录比=报考人数(少骨+士兵+普通)÷统考录取;
      统考录取=拟录取名单人数−可识别调剂(考生编号前5位!=10414)−接收推免生人数;
      少骨/士兵专项含在报名与录取内不另剔除;
      admit_total=拟录取人数, admit_tuimian=接收推免生人数,
      admit_tongkao=拟录取−调剂−推免。
data_kind='官方名单推算'; ky_year=2026。
"""
import sys, os, re, time, hashlib, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, html_tables, parse_pdf_tables, log_source, out_json

SCHOOL = '江西师范大学'
CODE = '10414'
KY_YEAR = 2026
MIG_NO = 80
BAO_URL = 'https://yz.jxnu.edu.cn/2025/1201/c6249a286630/page.htm'
ADMIT_URL = ('https://yz.jxnu.edu.cn/_upload/article/files/73/c9/'
             '81fdd09c4582b13f4511cc4e39f6/a9bd5679-0f13-4fc2-afa5-8b0b3f577e9c.pdf')
ARTICLE_URL = 'https://yz.jxnu.edu.cn/2026/0506/c6248a293201/page.htm'
LABEL = '江西师范大学2026年硕士研究生分专业报考人数统计表+拟录取名单'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
CAND = re.compile(r'\b(\d{15})\b')


def cache(url, name):
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        save_raw(SCHOOL, name, fetch(url))
    return p


def main():
    # ---- 报考端 ----
    bp = cache(BAO_URL, 'baokao_2026_page.html')
    t = open(bp, encoding='utf-8', errors='ignore').read()
    tb = max(html_tables(t), key=len)
    bao = {}   # (院系所码, code, direction) -> [报名, 推免, 学院名, 专业名]
    problems = []
    for r in tb:
        r = [re.sub(r'\s+', '', c or '') for c in r]
        j = ''.join(r)
        if not j or '报考专业代码' in j:
            continue
        if re.fullmatch(r'\d{3}', r[0] or ''):
            ysm, college = r[0], r[1]
            f = r[2:]
        else:
            problems.append(f'报考表异常行跳过: {r}')
            continue
        if len(f) < 7:
            f += [''] * (7 - len(f))
        code, major, mode = f[0], f[1], f[2]
        if not re.fullmatch(r'\d[0-9A-Z]{5}', code):
            problems.append(f'报考表无代码行跳过: {r}')
            continue
        try:
            sg, sb, pt, tm = int(f[3] or 0), int(f[4] or 0), int(f[5] or 0), int(f[6] or 0)
        except ValueError:
            problems.append(f'报考表数字失败: {r}')
            continue
        direction = '非全日制' if '非全' in mode else '全日制'
        bao[(ysm, code, direction)] = [sg + sb + pt, tm, college, major]
    print('报考组数:', len(bao), '报名合计:', sum(v[0] for v in bao.values()))

    # ---- 录取端 ----
    ap = cache(ADMIT_URL, 'admit_2026.pdf')
    ad = collections.Counter()      # (院系所码, code, direction) -> 统考录取基数(含调剂)
    ad_tiaoji = collections.Counter()
    n_ad = 0
    for _, t2 in parse_pdf_tables(ap):
        hi = None
        for i, r in enumerate(t2[:4]):
            if any('考生编号' in (c or '') for c in r):
                hi = i
                break
        if hi is None:
            continue
        header = [re.sub(r'\s+', '', c or '') for c in t2[hi]]

        def col(*kws):
            for jj, hh in enumerate(header):
                if any(k in hh for k in kws):
                    return jj
            return None
        c_cand, c_ys, c_code = col('考生编号'), col('院系所码'), col('专业代码')
        c_mode = col('学习方式', '培养方式')
        for r in t2[hi + 1:]:
            r = list(r) + [''] * (len(header) - len(r))
            m = CAND.search(r[c_cand] or '') if c_cand is not None else None
            if not m:
                continue
            cand = m.group(1)
            ysm = re.sub(r'\s+', '', r[c_ys] or '') if c_ys is not None else ''
            code = re.sub(r'\s+', '', r[c_code] or '') if c_code is not None else ''
            mode = re.sub(r'\s+', '', r[c_mode] or '') if c_mode is not None else ''
            direction = '非全日制' if '非全' in mode else '全日制'
            k = (ysm, code, direction)
            ad[k] += 1
            if not cand.startswith(CODE):
                ad_tiaoji[k] += 1
            n_ad += 1
    print('拟录取行:', n_ad, '组数:', len(ad), '可识别调剂:', sum(ad_tiaoji.values()))

    # ---- 配对产出 ----
    rows = []
    tot_bao = tot_lq = tot_tm = tot_tk = 0
    for k, (b, tm, college, major) in sorted(bao.items()):
        lq = ad.get(k, 0)
        tj = ad_tiaoji.get(k, 0)
        tk = lq - tj - tm
        if lq == 0:
            problems.append(f'无拟录取记录(报考端有),剔组: {k} {college}{major} 报名{b}')
            continue
        if tk <= 0:
            problems.append(f'统考录取<=0,剔组: {k} {college}{major} 报名{b} 录取{lq} 调剂{tj} 推免{tm}')
            continue
        if tk > b:
            problems.append(f'统考录取>报名(异常),剔组: {k} {college}{major} 报名{b} 统考{tk}')
            continue
        ratio = f'{b / tk:.2f}'
        rows.append((SCHOOL, KY_YEAR, college, k[1], major, k[2],
                     str(b), str(lq), str(tm), str(tk), ratio,
                     'yz.jxnu.edu.cn', LABEL, ARTICLE_URL,
                     '江西师范大学2026年硕士研究生拟录取名单公示',
                     '复录比管线/原始件/江西师范大学/',
                     '报录比=报考人数(少骨+士兵+普通)÷统考录取(拟录取−考生编号前5位!=10414的'
                     '可识别调剂−接收推免生);少骨/士兵专项含在报名与录取内不另剔除;'
                     '来源=官方2026年分专业报考人数统计表(2025-12-01)+拟录取名单(2026-05-06);'
                     'admit_total=拟录取人数,admit_tuimian=接收推免生人数,'
                     'admit_tongkao=拟录取−调剂−推免',
                     '官方名单推算', time.strftime('%Y-%m-%d')))
        tot_bao += b; tot_lq += lq; tot_tm += tm; tot_tk += tk
    unpaired = [k for k in ad if k not in bao]
    if unpaired:
        problems.append(f'拟录取端有而报考统计无的组({len(unpaired)}个): {sorted(unpaired)[:10]}')
    print('rows', len(rows), f'报名{tot_bao}/拟录取{tot_lq}/推免{tot_tm}/统考{tot_tk}')
    for p in problems:
        print('PROBLEM:', p)

    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 报录比推算入库(官方报考统计+官方拟录取名单)。
来源: {LABEL}
口径: 报录比=报考人数(少骨+士兵+普通)÷统考录取(拟录取−可识别调剂−接收推免生);
      apply_cnt=报考人数, admit_total=拟录取人数, admit_tuimian=接收推免生人数,
      admit_tongkao=拟录取−调剂−推免; direction=学习方式。
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [{chr(10).join(lines)}]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='{SCHOOL}' AND ky_year={KY_YEAR} AND data_kind='官方名单推算'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[{SCHOOL}]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='{SCHOOL}' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
'''
    path = os.path.normpath(os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        '..', 'migrations', f'{MIG_NO:04d}_{SCHOOL}{KY_YEAR}报录比推算.py'))
    with open(path, 'w', encoding='utf-8', newline='\n') as fp:
        fp.write(body)
    print('migration:', path, 'rows:', len(rows))
    log_source(SCHOOL, [
        f'{BAO_URL} | 2026年硕士研究生分专业报考人数统计表 | {len(bao)}组',
        f'{ARTICLE_URL} | 2026年硕士研究生拟录取名单公示 | admit_2026.pdf {n_ad}行'])
    out_json(SCHOOL, {'rows': len(rows), 'problems': problems,
                      'totals': {'报名': tot_bao, '拟录取': tot_lq, '推免': tot_tm, '统考': tot_tk},
                      'mig': MIG_NO})


if __name__ == '__main__':
    main()
