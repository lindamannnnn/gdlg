# -*- coding: utf-8 -*-
"""首都经济贸易大学 2026 官方对照表 → 官方报录比迁移(路线 d)
来源: 首都经济贸易大学2026年硕士研究生实际录取人数与复试分数对照表(2026-06-05)
      https://yjs.cueb.edu.cn/zsgz/ckzl/a748122720114f44a8f3a1f6b58267ca.htm
      (旧站镜像 old/zsks/zsdt/234abfead64446c5a812cea21177bc91.htm)
表头: 学院/学位类别/专业/学习方式/统考报名人数/接收推免生数/统考录取人数/复试总分线/单科线
      (rowspan 合并: 学院/专业/分数线, 状态机展开)
口径: 报录比=统考报名人数÷统考录取人数; apply_cnt=统考报名人数, admit_tuimian=接收推免生数,
      admit_tongkao=统考录取人数, admit_total=统考录取+推免; 录取0的行不产出。
data_kind='官方'; ky_year=2026
"""
import sys, os, re, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SCHOOL = '首都经济贸易大学'
CODE = '10038'
KY_YEAR = 2026
URL = 'https://yjs.cueb.edu.cn/zsgz/ckzl/a748122720114f44a8f3a1f6b58267ca.htm'
LABEL = '首都经济贸易大学2026年硕士研究生实际录取人数与复试分数对照表'
MIG_NO = 58

def parse_rows(raw_rows):
    out = []
    college = code = name = ''
    for cells in raw_rows:
        if cells and cells[0] == '学院':
            continue
        cells = [c for c in cells if c != '']
        if not cells:
            continue
        # 新学院行: 首格以数字编号+中文学院名开头
        if re.match(r'^\d{3}[\u4e00-\u9fff]', cells[0]):
            college = re.sub(r'^\d{3}', '', cells[0])
            cells = cells[1:]
        if not cells or cells[0] not in ('学术', '专业'):
            continue  # 注释行等
        dtype = cells[0]; cells = cells[1:]
        if re.match(r'^[0-9][0-9A-Z]{4}[0-9A-Z]', cells[0]):
            m = re.match(r'^([0-9][0-9A-Z]{4}[0-9A-Z])(.*)$', cells[0])
            code, name = m.group(1), m.group(2)
            cells = cells[1:]
        form = cells[0].replace('(1)', '').replace('(2)', '')
        nums = cells[1:]
        # nums: 报名 推免 录取 (分数线3列忽略; 分数线可能rowspan缺失)
        baokao = int(nums[0]) if re.fullmatch(r'\d+', nums[0]) else None
        tuimian = nums[1] if len(nums) > 1 and re.fullmatch(r'\d+', nums[1]) else ''
        luqu = None
        for n in nums[1:]:
            if re.fullmatch(r'\d+', n):
                if n == tuimian:
                    tuimian_marked = n
                    continue
                luqu = int(n)
                break
        # 更稳妥: 位置2为推免, 位置3为录取(分数线3位数>100可区分)
        tuimian_v, luqu_v = '', None
        tail = [n for n in nums[1:] if re.fullmatch(r'\d+', n)]
        if tail:
            # 报名后第一个数=推免(可空,空时已被前面过滤掉故shift), 之后=统考录取; 分数线>=100结尾
            cand = [int(n) for n in tail]
            if len(cand) >= 2:
                # 若第一个数后紧跟的数<=报名, 按 推免/录取 顺序
                tuimian_v = str(cand[0]) if cand[0] < 100 else ''
                luqu_v = cand[1] if cand[0] < 100 else cand[0]
            else:
                luqu_v = cand[0]
        out.append({'college': college, 'dtype': '学术学位' if dtype == '学术' else '专业学位',
                    'code': code, 'name': name, 'form': form,
                    'baokao': baokao, 'tuimian': tuimian_v, 'luqu': luqu_v})
    return out

def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    raw = json.load(open(os.path.join(here, '原始件', '首都经济贸易大学', 'duizhao_raw.json'),
                         encoding='utf-8'))
    parsed = parse_rows(raw)
    rows, problems = [], []
    for p in parsed:
        if p['baokao'] is None or p['luqu'] is None:
            problems.append(f"数字缺失: {p}")
            continue
        if p['luqu'] == 0:
            problems.append(f"统考录取0不产出: {p['college']} {p['code']}{p['name']}({p['form']}) 报名{p['baokao']}")
            continue
        total = p['luqu'] + (int(p['tuimian']) if p['tuimian'] else 0)
        ratio = p['baokao'] / p['luqu']
        scope = ('报录比=统考报名人数÷统考录取人数;官方《2026年硕士研究生实际录取人数与复试分数对照表》(2026-06-05);'
                 'apply_cnt=统考报名人数,admit_total=统考录取+接收推免,admit_tuimian=接收推免生数,admit_tongkao=统考录取人数;'
                 f"学位类别:{p['dtype']}")
        rows.append((SCHOOL, KY_YEAR, p['college'], p['code'], p['name'], p['form'],
                     str(p['baokao']), str(total), p['tuimian'], str(p['luqu']), f'{ratio:.2f}',
                     'yjs.cueb.edu.cn', LABEL, URL, LABEL,
                     '复录比管线/原始件/首都经济贸易大学/duizhao_2026.html', scope,
                     '官方', time.strftime('%Y-%m-%d')))
    print('rows:', len(rows), '报名合计:', sum(int(r[6]) for r in rows),
          '统考录取合计:', sum(int(r[9]) for r in rows))
    for p in problems:
        print('PROBLEM:', p)

    lines = [repr(r) + ',' for r in rows]
    body = f'''#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 {MIG_NO:04d}：{SCHOOL} {KY_YEAR} 官方对照表入库。
来源: {LABEL} — {URL}
口径: 报录比=统考报名人数÷统考录取人数；apply_cnt=统考报名人数,
      admit_total=统考录取+接收推免, admit_tuimian=接收推免生数, admit_tongkao=统考录取人数;
      统考录取为0的行未产出。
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
                      '报名合计': sum(int(r[6]) for r in rows),
                      '统考录取合计': sum(int(r[9]) for r in rows)})
    print('migration:', path)
    log_source(SCHOOL, ['[run] 路线d 官方对照表 -> %d rows, mig %04d' % (len(rows), MIG_NO),
                        URL + ' | 2026年硕士研究生实际录取人数与复试分数对照表'])


if __name__ == '__main__':
    main()
