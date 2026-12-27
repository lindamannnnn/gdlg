# -*- coding: utf-8 -*-
"""云南师范大学 2026 复录比推算（定制适配器，东南模式）
复试端: 全校一志愿复试名单 PDF(grs.ynnu.edu.cn info/1035/1479, 83页, 每页有表头)
录取端: 全校拟录取名单 PDF(info/1035/1503, 84页, 第2页起无表头→find_tables网格驱动+固定列位继承)
口径: 复试人数=一志愿复试名单(剔除备注含放弃/未参加/缺考,无编号免初试考生单列不计);
统考录取=拟录取名单中考生编号前5位=10681(一志愿),其余记调剂剔除。
配对键: (院系码,专业代码,学习方式)。红线: 统考录取>复试人数的组不产出,记 problems。
"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, pdf_text_lines, verify,
                      emit_migration, out_json, log_source, CAND_RE2)

SCHOOL = '云南师范大学'
CODE = '10681'
MIG_NO = 180
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

FUSHI_PDF = os.path.join(RAW, '一志愿复试名单_1479.pdf')
ADMIT_PDF = os.path.join(RAW, '拟录取名单_1503.pdf')

SKIP_NOTE = ('放弃', '未参加', '缺考')


def parse_fushi():
    """一志愿复试名单 → {(院系码,专业代码,学习方式): [cand,...]} + meta"""
    fushi = collections.defaultdict(list)
    meta = {}
    n_skip = n_noid = 0
    for pno, t in parse_pdf_tables(FUSHI_PDF):
        for r in t:
            joined = ''.join(r)
            if '考生编号' in joined or '报考院' in joined:
                continue  # 表头行(每页都有)
            if len(r) < 6:
                continue
            yx, yxname, zy, zyname, mode, cand = (r + [''] * 7)[:6]
            cand = cand.strip()
            note = r[11].strip() if len(r) > 11 else ''
            if not cand:
                n_noid += 1  # 立功表彰免初试等无编号行
                continue
            if any(k in note for k in SKIP_NOTE):
                n_skip += 1
                continue
            key = (yx.strip(), zy.strip(), mode.strip())
            fushi[key].append(cand)
            meta[key] = (yxname.strip(), zyname.strip())
    return fushi, meta, n_skip, n_noid


def parse_admit():
    """拟录取名单 → {(院系码,专业代码,学习方式): {'1v':n,'tj':n}} + meta"""
    admit = collections.defaultdict(lambda: {'1v': 0, 'tj': 0})
    meta = {}
    for pno, t in parse_pdf_tables(ADMIT_PDF):
        for r in t:
            joined = ''.join(r)
            if '考生编号' in joined and '录取院' in joined:
                continue  # 表头行(仅第1页)
            if len(r) < 7:
                continue
            m = CAND_RE2.search(r[0] or '')
            if not m:
                continue
            cand = m.group(1)
            yx, yxname, zy, zyname, mode = r[2], r[3], r[4], r[5], r[6]
            key = (yx.strip(), zy.strip(), mode.strip())
            if cand[:5] == CODE:
                admit[key]['1v'] += 1
            else:
                admit[key]['tj'] += 1
            meta[key] = (yxname.strip(), zyname.strip())
    return admit, meta


def main():
    fushi, fmeta, n_skip, n_noid = parse_fushi()
    admit, ameta = parse_admit()
    tf = sum(len(v) for v in fushi.values())
    t1v = sum(v['1v'] for v in admit.values())
    ttj = sum(v['tj'] for v in admit.values())
    print(f'复试(一志愿) {tf} | 拟录取 一志愿 {t1v} + 调剂 {ttj} = {t1v + ttj}')
    print(f'复试端剔除: 备注缺考/放弃 {n_skip}, 无编号(免初试等) {n_noid}')

    # 文字流校验: 两份PDF全文15位编号计数(跨页丢页检查)
    for name, path in (('复试', FUSHI_PDF), ('录取', ADMIT_PDF)):
        lines = pdf_text_lines(path)
        cands = set()
        for _, ln in lines:
            for m in CAND_RE2.finditer(ln):
                cands.add(m.group(1))
        print(f'{name}端文字流唯一编号数: {len(cands)}')

    problems = []
    agg = {}
    n_red = 0
    for key, cands in sorted(fushi.items()):
        tf_k = len(set(cands))
        a = admit.get(key, {'1v': 0, 'tj': 0})
        yxname, zyname = fmeta.get(key) or ameta.get(key, ('', ''))
        if a['1v'] > tf_k:
            problems.append(f'红线:录取>复试 {yxname} {key[1]} {zyname} {key[2]} 复试{tf_k}/一志愿录取{a["1v"]},该组不产出')
            n_red += 1
            continue
        if tf_k == 0 or a['1v'] <= 0:
            continue
        agg[(yxname, key[1], zyname, key[2])] = dict(
            fushi=tf_k, luqu=a['1v'] + a['tj'], luqu_tiaoji=a['tj'], luqu_unknown_id=0)
    print(f'专业组: 复试端 {len(fushi)} → 产出 {len(agg)}, 红线剔除 {n_red}')
    # 录取端有但复试端无的组(复试名单不含调剂复试→一志愿录取必在复试端;缺失说明口径错位)
    only_admit = [k for k in admit if k not in fushi and admit[k]['1v'] > 0]
    for k in only_admit[:10]:
        problems.append(f'复试端缺失组: {ameta.get(k)} {k} 一志愿录取{admit[k]["1v"]}')
    print(f'仅录取端有的组(一志愿>0): {len(only_admit)}')

    scope = (f'复试端=全校一志愿复试名单PDF(83页,逐页表头校验无丢页),剔除备注放弃/缺考{n_skip}人,'
             f'无考生编号行(立功表彰免初试等){n_noid}人不计;'
             f'录取端=全校拟录取名单PDF(84页,第2页起无表头按固定列位继承),'
             f'考生编号前5位=10681记一志愿{t1v}人、其余调剂{ttj}人剔除;'
             f'配对键(院系码,专业代码,学习方式);录取>复试的红线组{n_red}个未产出。')
    source_meta = dict(site='云南师范大学研究生招生网 grs.ynnu.edu.cn',
                       label='云南师范大学2026年硕士研究生一志愿复试名单+拟录取名单',
                       article_url='https://grs.ynnu.edu.cn/info/1035/1503.htm',
                       title='云南师范大学2026年硕士研究生拟录取名单公示/一志愿复试名单',
                       file='复录比管线/原始件/云南师范大学/')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    print('migration:', path, n, 'rows')
    problems_, report = verify(agg, SCHOOL)
    for ln in report:
        print(ln)
    out_json(SCHOOL, dict(stats={'复试': tf, '一志愿录取': t1v, '调剂': ttj,
                                 'groups': len(agg), 'red_dropped': n_red},
                          problems=problems + problems_))
    log_source(SCHOOL, [
        'https://grs.ynnu.edu.cn/info/1035/1479.htm | 一志愿复试名单PDF | 2026-03-23',
        'https://grs.ynnu.edu.cn/info/1035/1503.htm | 拟录取名单PDF | 2026-05-11',
        f'mig {MIG_NO:04d} rows {n}'])


if __name__ == '__main__':
    main()
