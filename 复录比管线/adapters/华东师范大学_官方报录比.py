# -*- coding: utf-8 -*-
"""华东师范大学 2026 官方报录数据 → 官方报录比迁移(路线 d)
来源: yjszs.ecnu.edu.cn/a9/05/c43468a764165/page.htm「华东师范大学2026年全国统一考试
      硕士研究生招生录取数据」(官方PDF 3页, 仅第1页有文字层, 第2/3页为纯扫描图;
      采用中公考研转载的全文HTML表格(kaoyan365_2026.html, 124行), 与PDF第1页39行
      交叉校验一致; OCR噪声(I→1/SI→S1/缺位代码)人工规则修复, 比值逐行勾稽。
口径(官方备注): 实考数和录取数均为全国统一考试一志愿非专项考生, 不含推免/公费师范生/
      立功退役军人免试/少干/退役士兵专项, 录取数不含调剂; 实考=参加初试且总分>0。
      apply_cnt=实考数, admit_total=admit_tongkao=录取数(统考一志愿), admit_tuimian未公布;
      ratio=实考/录取(报录比, 非复录比)。
      录取数为0的行不产出: 设计学院设计学(2/0)、经管信息资源管理(1/0)。
data_kind='官方'; ky_year=2026
"""
import sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCHOOL = '华东师范大学'
CODE = '10269'
KY_YEAR = 2026
URL = 'https://yjszs.ecnu.edu.cn/a9/05/c43468a764165/page.htm'
LABEL = '华东师范大学2026年全国统一考试硕士研究生招生录取数据'
MIG_NO = 55

def clean_college(s):
    s = re.sub(r'\s+', '', s)
    s = re.sub(r'^\d+', '', s)
    return s

def clean_num(s):
    s = re.sub(r'\s+', '', s)
    if s in ('Ⅱ', 'IⅡ', '|Ⅱ', 'II', 'ⅡI'):
        return 11
    s = s.replace('I', '1').replace('|', '1').replace('Ⅱ', '1').replace('l', '1')
    s = re.sub(r'\D', '', s)
    return int(s) if s else None

# 学科串 -> (code, name) OCR修复表(按原始串前缀)
CODE_FIX = {
    '1202ZI': '1202Z1', '0554SI': '0554S1', '0356SI': '0356S1', '0455SI': '0455S1',
    '0864SI': '0864S1', '35700': '135700', '45200': '145200', '25300': '125300',
    '25200': '125200',
}
NAME_FIX = {'图书惰报': '图书情报'}

def split_subject(s):
    s = re.sub(r'\s+', '', s)
    m = re.match(r'^([0-9A-Z]{4,7})(.*)$', s)
    if not m:
        m = re.match(r'^([0-9]{4,5})(.*)$', s)
    head, name = m.group(1), m.group(2)
    code = CODE_FIX.get(head, head)
    name = NAME_FIX.get(name, name)
    return code, name

def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    raw = json.load(open(os.path.join(here, '原始件', '华东师范大学', 'kaoyan365_rows.json'),
                         encoding='utf-8'))
    rows, problems = [], []
    seen = set()
    for r in raw:
        college = clean_college(r[0])
        code, name = split_subject(r[1])
        dtype, form = r[2], r[3]
        sk, lq = clean_num(r[4]), clean_num(r[5])
        pub = r[6].replace('I', '1').replace('|', '1')
        if sk is None or lq is None:
            problems.append(f'数字缺失: {college}{code}{name} {r}')
            continue
        if lq == 0:
            problems.append(f'录取0不产出: {college} {code}{name}({dtype},{form}) 实考{sk}')
            continue
        ratio = sk / lq
        try:
            if abs(float(pub) - ratio) > 0.15:
                problems.append(f'比值勾稽不符(以实考/录取重算为准): {college}{code}{name} {sk}/{lq}={ratio:.1f} vs 公布{pub}')
        except ValueError:
            problems.append(f'公布比值缺失: {college}{code}{name}')
        key = (college, code, name, form)
        if key in seen:
            problems.append(f'重复行: {key}')
            continue
        seen.add(key)
        scope = ('报录比=统考实考人数÷统考录取人数;官方《华东师范大学2026年全国统一考试硕士研究生招生录取数据》'
                 '(yjszs.ecnu.edu.cn PDF 3页,第2/3页纯扫描图,采用中公考研全文转载表格124行与PDF第1页交叉校验);'
                 f'官方口径:实考/录取均为统考一志愿非专项考生,不含推免与专项计划,录取不含调剂;'
                 f'apply_cnt=实考数,admit_total=admit_tongkao=录取数(推免未单列);学位类型:{dtype}')
        rows.append((SCHOOL, KY_YEAR, college, code, name, form,
                     str(sk), str(lq), '', str(lq), f'{ratio:.2f}',
                     'yjszs.ecnu.edu.cn', LABEL, URL, LABEL,
                     '复录比管线/原始件/华东师范大学/baolu_2026.pdf', scope,
                     '官方', time.strftime('%Y-%m-%d')))
    print('rows:', len(rows), '实考合计:', sum(int(r[6]) for r in rows),
          '录取合计:', sum(int(r[7]) for r in rows))
    for p in problems:
        print('PROBLEM:', p)

    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方报录数据入库。
来源: {LABEL} — {URL}
口径: 报录比=统考实考人数÷统考录取人数；官方备注:实考/录取均为统考一志愿非专项考生,
      不含推免/公费师范生/立功退役军人免试/少干/退役士兵专项,录取数不含调剂;
      apply_cnt=实考数, admit_total=admit_tongkao=录取数(推免未单列);
      官方PDF第2/3页为纯扫描图,采用中公考研全文转载表格(124行)与PDF第1页39行交叉校验,
      OCR噪声规则修复,比值逐行勾稽;录取0的2行(设计学/信息资源管理)未产出。
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [{chr(10).join(lines)}]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='{SCHOOL}' AND ky_year={KY_YEAR} AND data_kind='官方'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[{SCHOOL}]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='{SCHOOL}' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
'''
    mig_dir = os.path.join(os.path.dirname(here), 'migrations')
    path = os.path.join(mig_dir, f'{MIG_NO:04d}_{SCHOOL}2026官方报录比.py')
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write(body)
    from pipeline import out_json, log_source
    out_json(SCHOOL, {'problems': problems, 'mig': MIG_NO, 'rows': len(rows),
                      '实考合计': sum(int(r[6]) for r in rows),
                      '录取合计': sum(int(r[7]) for r in rows)})
    print('migration:', path)
    log_source(SCHOOL, ['[run] 路线d 官方报录数据(转载全文+PDF第1页交叉校验) -> %d rows, mig %04d' % (len(rows), MIG_NO),
                        URL + ' | 官方原文(PDF)',
                        'https://m.sa.kaoyan365.cn/yanzhaoxinxi/sakycf/67197.html | 中公考研全文转载(124行表格)'])


if __name__ == '__main__':
    main()
