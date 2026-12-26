# -*- coding: utf-8 -*-
"""西北师范大学 2026 复录比推算(校级双名单配对)
复试端: 研究生院《2026年硕士研究生招生第一志愿复试考生名单》(全校PDF)
录取端: 研究生院《2026年硕士研究生拟录取名单》(全校PDF, all.pdf)
口径: 两端均仅取考生编号前5位=10736的一志愿统考生(拟录取名单中调剂生考号为外校前缀,
      自动剔除; 推免生无15位统考考生编号, 自动剔除); 按(学院,专业代码,专业名称,学习方式)配对。
注意: nwnu.edu.cn 全站HTML有WAF(412), 但 /_upload/ 直链PDF不受限。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, parse_pdf_tables, emit_migration, out_json, log_source

SCHOOL = '西北师范大学'
CODE = '10736'
MIG_NO = 96
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)
os.makedirs(RAW, exist_ok=True)

FUSHI_URL = 'https://yjsy.nwnu.edu.cn/_upload/article/files/9b/42/908114254736a9c501347c1deaad/cedba992-230a-4eb7-b921-b4566a418cdb.pdf'
FUSHI_ART = 'https://yjsy.nwnu.edu.cn/2026/0327/c2701a271828/page.htm'
LUQU_URL = 'https://yjsy.nwnu.edu.cn/_upload/article/files/cc/3a/dc1c5f1e4925ade1485ce3c3286d/2fe08849-218b-44d1-8034-0dcbd31e9729.pdf'
ALL_PDF = os.path.join(RAW, 'all.pdf')           # 全校拟录取名单(已存)
FUSHI_PDF = os.path.join(RAW, 'fushi_all.pdf')

CAND_RE = re.compile(r'\b(\d{15})\b')


def dl(url, path):
    if not os.path.exists(path):
        b = fetch(url)
        open(path, 'wb').write(b)
        time.sleep(1)


def iter_rows(pdf):
    """跨页承载表头, 逐行产出 dict 行(去空白)。"""
    last_hdr = None
    for _pno, tb in parse_pdf_tables(pdf):
        hi = None
        for i, r in enumerate(tb[:6]):
            if '考生编号' in ''.join(r):
                hi = i
                break
        if hi is None:
            if last_hdr is None or not tb:
                continue
            hdr, start = last_hdr, 0
        else:
            hdr = [re.sub(r'\s+', '', c) for c in tb[hi]]
            start = hi + 1
            last_hdr = hdr
        for r in tb[start:]:
            r = list(r) + [''] * (len(hdr) - len(r))
            yield hdr, [re.sub(r'\s+', '', c) for c in r]


def col(hdr, *kws):
    for k, h in enumerate(hdr):
        if any(w in h for w in kws):
            return k
    return None


def main():
    problems = []
    dl(FUSHI_URL, FUSHI_PDF)
    agg = {}

    def key_of(college, code, major, direction):
        return (college, code, major, direction)

    def bump(k, field):
        a = agg.setdefault(k, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0,
                               'luqu_unknown_id': 0})
        a[field] += 1

    # 复试端: 全校一志愿复试名单
    nf = 0
    seen_f = set()
    for hdr, r in iter_rows(FUSHI_PDF):
        joined = ' '.join(r)
        m = CAND_RE.search(joined)
        if not m:
            continue
        cand = m.group(1)
        if not cand.startswith(CODE):
            continue
        if cand in seen_f:
            continue
        seen_f.add(cand)
        cc = col(hdr, '报考院系', '院系')
        cn = col(hdr, '报考院系', '院系')  # 名称列(同列含名称)
        c_code = col(hdr, '报考专业码', '专业代码')
        c_name = col(hdr, '报考专业', '专业名称')
        c_dir = col(hdr, '学习方式')
        college = r[cc] if cc is not None else ''
        # 若院系列是'001'代码, 取下一列名称
        if re.fullmatch(r'\d{3}', college) and cc + 1 < len(r):
            college = r[cc + 1]
        code = r[c_code] if c_code is not None else ''
        major = r[c_name] if c_name is not None else ''
        if major == code and c_name + 1 < len(r):
            major = r[c_name + 1]
        dir_v = r[c_dir] if c_dir is not None else ''
        direction = '非全日制' if '非全' in dir_v else ('全日制' if '全' in dir_v else '')
        bump(key_of(college, code, major, direction), 'fushi')
        nf += 1

    # 录取端: 全校拟录取名单, 仅10736前缀(一志愿统考), 剔除推免考号
    nl = 0
    ntm = 0
    seen_l = set()
    for hdr, r in iter_rows(ALL_PDF):
        joined = ' '.join(r)
        m = CAND_RE.search(joined)
        if not m:
            continue
        cand = m.group(1)
        if not cand.startswith(CODE):
            continue  # 调剂生剔除
        if cand.startswith('10736610736'):
            ntm += 1
            continue  # 推免生剔除(考号形态10736-6-10736-xxxx, 初试成绩空)
        if cand in seen_l:
            continue
        seen_l.add(cand)
        cc = col(hdr, '学院名称')
        c_code = col(hdr, '拟录取专业代码', '专业代码')
        c_name = col(hdr, '拟录取专业名称', '专业名称')
        c_dir = col(hdr, '学习方式')
        college = r[cc] if cc is not None else ''
        code = r[c_code] if c_code is not None else ''
        major = r[c_name] if c_name is not None else ''
        dir_v = r[c_dir] if c_dir is not None else ''
        direction = '非全日制' if '非全' in dir_v else ('全日制' if '全' in dir_v else '')
        bump(key_of(college, code, major, direction), 'luqu')
        nl += 1

    # 清洗: 录取>复试 的组剔除并记录(多为配对口径差异)
    for k in [k for k, a in agg.items() if a['luqu'] > a['fushi']]:
        problems.append(f'录取>复试 {k} {agg[k]}')
        del agg[k]
    # 复试=0 的组无法计算(可能复试名单缺学院), 记录
    for k in [k for k, a in agg.items() if a['fushi'] == 0]:
        problems.append(f'复试端缺失 {k} {agg[k]}')
        del agg[k]

    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    scope = (f'复录比=一志愿复试人数÷一志愿统考录取。复试端=研究生院全校一志愿复试名单(共{nf}人次); '
             f'录取端=研究生院全校拟录取名单,仅取考生编号前5位=10736者(一志愿统考{nl}人,'
             f'调剂生考号为外校前缀已剔除,推免生考号形态10736610736xxxx已剔除{ntm}人)。'
             f'按(学院,专业,学习方式)配对;剔除录取>复试及复试端缺失组。'
             f'配对后复试{tf}/录取{tl}。')
    source_meta = dict(site='yjsy.nwnu.edu.cn',
                       label='西北师范大学2026年硕士第一志愿复试名单+拟录取名单(校级)',
                       article_url=FUSHI_ART,
                       title='西北师范大学2026年硕士研究生招生第一志愿复试考生名单/拟录取名单',
                       file='复录比管线/原始件/西北师范大学/')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    log_source(SCHOOL, [f'{FUSHI_ART} mig {MIG_NO:04d} rows {n} fushi {nf} luqu {nl}'])
    out_json(SCHOOL, dict(problems=problems, totals={'fushi': tf, 'admit': tl},
                          raw={'fushi': nf, 'luqu': nl}, mig=MIG_NO, rows=n))
    print('TOTAL 复试', tf, '录取', tl, 'migration:', path, n, 'rows')
    for p in problems[:30]:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
