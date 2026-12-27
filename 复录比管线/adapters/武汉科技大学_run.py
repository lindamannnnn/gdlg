# -*- coding: utf-8 -*-
"""武汉科技大学 2026 复录比推算(定制适配器)
来源: 各学院「复试结果公示」PDF 直链(__local)。校级索引页/公示页多已撤下(404),
      直链 PDF 仍存活; 覆盖 13 个学院(机械/资环/城建/外国语/生科/材料/化工/
      马克思/电子/公卫/汽车/计算机/士兵计划), 其余学院页面撤下不可得 → partial。
表格口径: 序号|考生编号|姓名|初试成绩(百分制)|复试成绩(百分制)|录取总成绩|
      是否拟录取|拟录取专业代码|拟录取专业名称|拟录取类型|拟录取学习方式|备注(1,2)
      - 复试成绩>0 或 拟录取=是 → 计入复试; 备注含'放弃复试'且复试0 → 不计
      - 拟录取=是 → 拟录取; 考生编号前5位≠10488 → 调剂剔除
      - 跨页续页: 无表头页继承上一表列映射
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, is_tiaoji,
                      emit_migration, out_json, log_source)

SCHOOL = '武汉科技大学'
CODE = '10488'
MIG_NO = 251

SOURCES = [
    ('机械工程学院', 'jxcd_机械.pdf',
     'https://jxcd.wust.edu.cn/__local/B/3B/10/033A541C23857E922072522AE02_9CDA6E2C_18DE1.pdf'),
    ('资源与环境工程学院', 'cree_资环1_一志愿.pdf',
     'https://cree.wust.edu.cn/__local/C/ED/29/04C804E30D70905E0A5E3EDC2BC_B7F61ADA_E81B.pdf'),
    ('资源与环境工程学院', 'cree_资环2.pdf',
     'https://cree.wust.edu.cn/__local/1/46/82/F186A498CD90E924A927F89CF0C_57DC085B_22234.pdf'),
    ('资源与环境工程学院', 'cree_资环3.pdf',
     'https://cree.wust.edu.cn/__local/9/45/92/74E869A27CCCD975B07041DFB37_7D8D83FA_12D44.pdf'),
    ('城市建设学院', 'cjxy_城建_调剂二轮.pdf',
     'https://cjxy.wust.edu.cn/__local/8/C5/13/24818638AC6DEFEA0FDEABB8DE2_91637FC5_1524D.pdf'),
    ('城市建设学院', 'cjxy_城建_调剂四轮.pdf',
     'https://cjxy.wust.edu.cn/__local/6/83/B2/47E9C596D722406DEC2615081DE_D84F999B_DC3D.pdf'),
    ('外国语学院', 'wgy_外国语_一志愿.pdf',
     'https://wgy.wust.edu.cn/__local/4/71/AE/8DDAF6D531A68ECD8CAD9000D04_0FCC6AAA_139B1.pdf'),
    ('外国语学院', 'wgy_外国语_调剂.pdf',
     'https://wgy.wust.edu.cn/__local/6/46/57/3E35F19D2CCF893E1874B12B9C2_94319018_1EF43.pdf'),
    ('生命科学与健康学院', 'smkx_生科1.pdf',
     'https://smkx.wust.edu.cn/__local/F/A5/B1/7DBA1F8EC163E9057373AC48E2C_61FE1D81_2A2DA.pdf'),
    ('生命科学与健康学院', 'smkx_生科2.pdf',
     'https://smkx.wust.edu.cn/__local/1/E8/F4/3FF8E463DC428D1A1D4EDCDBB46_37865B11_2227C.pdf'),
    ('材料学部', 'cl_材料_调剂二批.pdf',
     'https://cl.wust.edu.cn/__local/6/A0/07/61E03B62966EB3059281266ED07_3788BB4E_CE9B.pdf'),
    ('化学与化工学院', 'hxyhg_化工_调剂二批.pdf',
     'https://hxyhg.wust.edu.cn/__local/8/B9/4A/2ACC167DBD470E72DCF2637F9BB_ECED1644_DA55.pdf'),
    ('马克思主义学院', 'my_马克思_一志愿.pdf',
     'https://my.wust.edu.cn/__local/7/41/1F/5722CEF03FEB93A6D5C5FA33CF1_8D8A77C7_16950.pdf'),
    ('马克思主义学院', 'my_马克思_调剂.pdf',
     'https://my.wust.edu.cn/__local/1/A1/5D/BF87B841C2FD67F295FBCDE9ADE_DE3B3DE9_11B81.pdf'),
    ('电子信息学院', 'dx_电子.pdf',
     'https://dx.wust.edu.cn/__local/2/29/D6/183BF85590FCCCA29066B4120C5_16491630_100F6.pdf'),
    ('公共卫生学院', 'sph_公卫_调剂一批.pdf',
     'https://sph.wust.edu.cn/__local/C/05/EF/A13D8C1A8741C5AFDAC556AF4A9_AE5F58C6_17B53.pdf'),
    ('汽车与交通工程学院', 'qcyjt_汽车_调剂三批.pdf',
     'https://qcyjt.wust.edu.cn/__local/E/E4/52/9E2A498E74484334E8E5CB6BF75_1EE9A342_BA36.pdf'),
    ('汽车与交通工程学院', 'qcyjt_汽车_补录.pdf',
     'https://qcyjt.wust.edu.cn/__local/B/02/C1/91871727D3A1324E6FC86DD7812_B8108D3D_FD49.pdf'),
    ('计算机科学与技术学院', 'jsjkx_计算机_一志愿补录.pdf',
     'https://jsjkx.wust.edu.cn/__local/B/37/21/436C1F933E2F6CEA0E8721CF0A9_777D9181_13763.pdf'),
    ('退役大学生士兵计划', 'ysxy_士兵计划.pdf',
     'https://ysxy.wust.edu.cn/__local/9/3B/22/CF28122B084C8B16416D4836731_29D91401_104BD.pdf'),
]

CAND = re.compile(r'(\d{15})')


def norm_code(c):
    c = re.sub(r'\D', '', c or '')
    if len(c) == 5:
        c += '0'
    return c if len(c) == 6 else (c if c else '')


def locate_cols(header):
    """表头归一化后定位列。"""
    col = {}
    for j, h in enumerate(header):
        h2 = re.sub(r'\s+', '', h or '')
        if '考生编号' in h2 or '准考证' in h2:
            col['cand'] = j
        elif h2 in ('姓名', '考生姓名'):
            col['name'] = j
        elif '复试' in h2 and '成绩' in h2 and 'fushi' not in col:
            col['fushi'] = j
        elif '是否' in h2 and '录取' in h2:
            col['admit'] = j
        elif '专业' in h2 and '代码' in h2:
            col['code'] = j
        elif '专业' in h2 and '名称' in h2:
            col['major'] = j
        elif '学习方式' in h2 or '学习形式' in h2:
            col['mode'] = j
        elif h2.startswith('备注') and 'note' not in col:
            col['note'] = j
    return col


def parse_tables(tables, college):
    """→ std rows; 支持跨页续页继承列映射。"""
    rows = []
    inherited = None
    for t in tables:
        hi = None
        for i, r in enumerate(t[:5]):
            joined = ''.join(r or '')
            if '考生编号' in joined and ('录取' in joined):
                hi = i
                break
        if hi is not None:
            col = locate_cols(t[hi])
            data = t[hi + 1:]
            if 'cand' not in col:
                # 表头异常, 尝试按单元格内容找编号列
                continue
            inherited = col
        else:
            if inherited is None or not data_has_cand(t):
                continue
            col = inherited
            data = t
        for r in data:
            cells = [(c or '').strip() for c in r]
            joined = ' '.join(cells)
            m = CAND.search(joined)
            if not m:
                continue
            cand = m.group(1)
            def gv(k):
                j = col.get(k)
                return cells[j] if j is not None and j < len(cells) else ''
            admit_v = re.sub(r'\s+', '', gv('admit'))
            note_v = re.sub(r'\s+', '', gv('note') + ' '.join(cells[-2:]))
            fs = gv('fushi')
            fs_num = None
            fm = re.search(r'(\d+(?:\.\d+)?)', fs.replace(',', ''))
            if fm:
                fs_num = float(fm.group(1))
            is_yes = ('是' in admit_v) and not any(k in admit_v for k in ('否', '不', '候补'))
            # 放弃复试/缺考且未录取 → 不计复试
            if not is_yes and ('放弃复试' in note_v or '拒绝复试' in note_v
                               or (fs_num == 0.0 and '放弃' in note_v)):
                continue
            code = norm_code(gv('code'))
            major = re.sub(r'\s+', '', gv('major'))
            mode = gv('mode')
            direction = '非全日制' if '非全' in mode else '全日制' if '全' in mode else ''
            rows.append(dict(college=college, code=code, major=major,
                             direction=direction, cand=cand, kind='复试', note=''))
            if is_yes:
                rows.append(dict(college=college, code=code, major=major,
                                 direction=direction, cand=cand, kind='拟录取',
                                 note='tiaoji' if '调剂' in note_v else ''))
    return rows


def data_has_cand(t):
    return any(CAND.search(' '.join(c or '' for c in r)) for r in t[:3])


def aggregate_rows(rows):
    agg = {}
    seen = set()
    for r in rows:
        key = (r['college'], r['code'], r['major'], r['direction'])
        a = agg.setdefault(key, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0})
        dk = (r['kind'], r['cand'], key)
        if dk in seen:
            continue
        seen.add(dk)
        if r['kind'] == '复试':
            a['fushi'] += 1
        else:
            a['luqu'] += 1
            tj = is_tiaoji(r['cand'], CODE)
            if tj is True:
                a['luqu_tiaoji'] += 1
            elif tj is None:
                a['luqu_unknown_id'] += 1
    return agg


def main():
    all_rows, stats = [], {}
    for college, fn, url in SOURCES:
        local = os.path.join('原始件', SCHOOL, fn)
        if not os.path.exists(local):
            try:
                data = fetch(url)
                assert data[:4] == b'%PDF', data[:20]
                save_raw(SCHOOL, fn, data)
            except Exception as e:
                stats[fn] = {'error': str(e)}
                print('FAIL', fn, e)
                continue
        tables = [t for _, t in parse_pdf_tables(local)]
        rows = parse_tables(tables, college)
        stats[fn] = {'tables': len(tables), 'rows': len(rows)}
        print(f'{fn}: tables={len(tables)} rows={len(rows)}')
        all_rows.extend(rows)
    agg = aggregate_rows(all_rows)
    problems = []
    drop = []
    for key, a in sorted(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if tongkao > a['fushi']:
            problems.append(f'{key}: 统考录取{tongkao}>复试{a["fushi"]} → 剔除该组')
            drop.append(key)
    for k in drop:
        del agg[k]
    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    ttj = sum(a['luqu_tiaoji'] for a in agg.values())
    print(f'合计: 复试{tf} 拟录取{tl}(调剂{ttj}) 组数{len(agg)}')
    scope_extra = ('学院级复试结果公示PDF双端(含是否拟录取列);'
                   '校级公示页多已撤下,仅13个学院直链PDF存活(缺化工/材料/汽车/城建/计算机一志愿及'
                   '人工智能/管理/理/冶金/艺术/医学部/法经学院→partial);'
                   '备注含放弃复试者不计入复试;调剂按考生编号前5位识别')
    source_meta = dict(site='wust.edu.cn各学院网站',
                       label='武汉科技大学2026年硕士研究生各学院复试结果公示(含是否拟录取)',
                       article_url='https://ysxy.wust.edu.cn/__local/B/F9/12/99643FCA9FBA08785FB2FCD4F5A_75B6E89A_23EB1.pdf',
                       title='武汉科技大学2026年硕士研究生复试录取信息公开(持续更新中)',
                       file=f'复录比管线/原始件/{SCHOOL}/')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope_extra)
    print('migration:', path, n, 'rows')
    out_json(SCHOOL, dict(stats=stats, problems=problems,
                          total=dict(fushi=tf, luqu=tl, tiaoji=ttj, groups=len(agg)), rows=n))
    log_source(SCHOOL, ['[custom] 13学院复试结果公示直链PDF,校级页撤下→partial'] + [u for _, _, u in SOURCES])
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
