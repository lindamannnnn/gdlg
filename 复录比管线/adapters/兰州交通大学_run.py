#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兰州交通大学(10732) 2026 复录比：学院级 PDF 双端拼接。
形态：复试端=各学院一志愿复试名单（细则/公告 PDF 内嵌，文字流解析）；
     录取端=各学院一志愿拟录取名单 PDF。
WAF(412) 封锁全部 .htm 页面，__local 附件可直下；校级拟录取名单公示期结束已撤页。
机电(jdxy)复试名单含报考专业代码→专业级；其余学院复试名单无专业列→学院级行。
迁移号硬编码 0325。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, aggregate, verify, emit_migration, out_json, log_source

SCHOOL, CODE, MIG = '兰州交通大学', '10732', 325
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)

CAND = re.compile(r'^\d{15}$')
CODE6 = re.compile(r'^\d{4}(\d{2}|Z\d|\dZ)$|^\d{6}$')

def lines_of(fn):
    return pdf_text_lines(os.path.join(RAW, fn))

def parse_list(fn, college, kind, start_pat, code_after=False, college_level=True,
               luqu_code_name=False):
    """文字流解析名单。返回标准行。
    code_after: cand 行下一行是 6 位专业代码（jdxy 复试名单）。
    luqu_code_name: cand 行后依次为 姓名/代码/名称 或 姓名在前、代码名称在后。"""
    lines = lines_of(fn)
    start = 0
    for i, (p, l) in enumerate(lines):
        if re.search(start_pat, l):
            start = i
            break
    rows, problems = [], []
    bad_year = []
    for i in range(start, len(lines)):
        p, l = lines[i]
        if not CAND.match(l.strip()):
            continue
        cand = l.strip()
        if cand[5] != '6':
            bad_year.append(cand)
            continue
        prev = lines[i - 1][1].strip() if i > 0 else ''
        nxt = lines[i + 1][1].strip() if i + 1 < len(lines) else ''
        code, major = '', ''
        if code_after and CODE6.match(nxt):
            code = nxt
        if luqu_code_name:
            # 两种布局: 编号/姓名/代码/名称 (dqxy,jdxy,xnyxy,wy) 或 姓名/编号/代码/名称 (tmgc)
            if CODE6.match(lines[i + 2][1].strip() if i + 2 < len(lines) else ''):
                code = lines[i + 2][1].strip()
                major = lines[i + 3][1].strip() if i + 3 < len(lines) else ''
            elif CODE6.match(nxt):
                code = nxt
                major = lines[i + 2][1].strip() if i + 2 < len(lines) else ''
        if college_level:
            code, major = '', ''
        rows.append({'college': college, 'code': code, 'major': major,
                     'direction': '', 'cand': cand, 'kind': kind, 'note': ''})
    return rows, bad_year

# (college, fushi文件配置, luqu文件配置)
PLAN = [
    ('自动化与电气工程学院',
     dict(fn='dqxy_fushi_gonggao.pdf', start_pat=r'一志愿复试名单', college_level=True),
     dict(fn='dqxy_luqu_1v.pdf', start_pat=r'拟录取专业代码', college_level=True)),
    ('土木工程学院',
     dict(fn='tmgc_fushi_xize.pdf', start_pat=r'第一批次复试名单', college_level=True),
     dict(fn='tmgc_luqu_1v.pdf', start_pat=r'^序号$', college_level=True)),
    ('机电工程学院',
     dict(fn='jdxy_fushi_online.pdf', start_pat=r'线上复试考生名单', code_after=True, college_level=False),
     dict(fn='jdxy_luqu_1v.pdf', start_pat=r'^序号$', college_level=False)),
    ('新能源与动力工程学院',
     dict(fn='xnyxy_fushi_xize.pdf', start_pat=r'一志愿复试名单', college_level=True),
     dict(fn='xnyxy_luqu_1v.pdf', start_pat=r'拟录取专业代码', college_level=True)),
    ('外国语学院',
     dict(fn='wy_fushi_xize.pdf', start_pat=r'外国语学院一志愿复试考生名单', college_level=True),
     dict(fn='wy_luqu_1v.pdf', start_pat=r'拟录取专业名', college_level=True)),
]
JDXY_OFFLINE = dict(fn='jdxy_fushi_offline.pdf', start_pat=r'线下复试考生名单', code_after=True, college_level=False)

def main():
    all_rows, problems = [], {'year': [], 'fetch': []}
    # 机电：线下名单合并到 online
    for college, fs_cfg, lq_cfg in PLAN:
        frows, bad1 = parse_list(kind='复试', college=college, **fs_cfg)
        if college == '机电工程学院':
            f2, bad1b = parse_list(kind='复试', college=college, **JDXY_OFFLINE)
            frows += f2
            bad1 += bad1b
        lrows, bad2 = parse_list(kind='拟录取', college=college, luqu_code_name=True, **lq_cfg)
        problems['year'] += bad1 + bad2
        nf, nl = len(frows), len(lrows)
        print(f'{college:14s} 复试 {nf:4d} / 一志愿拟录取 {nl:4d}')
        if nf == 0:
            problems['fetch'].append(f'{college} 复试端解析为0: {fs_cfg["fn"]}')
        all_rows += frows + lrows
    # jdxy：用录取端代码→名称映射补复试端专业名
    code2name = {}
    for r in all_rows:
        if r['code'] and r['major']:
            code2name[r['code']] = r['major']
    for r in all_rows:
        if r['code'] and not r['major'] and r['code'] in code2name:
            r['major'] = code2name[r['code']]
    agg = aggregate(all_rows, CODE)
    vprob, rep = verify(agg, SCHOOL)
    problems['verify'] = vprob
    print(rep[0])
    dropped = {}
    for k, a in list(agg.items()):
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and tongkao > 0 and a['fushi'] < tongkao:
            dropped[str(k)] = dict(fushi=a['fushi'], luqu=a['luqu'], tiaoji=a['luqu_tiaoji'])
            del agg[k]
    zero_fushi = {str(k): v['luqu'] for k, v in agg.items() if v['fushi'] == 0}
    print(f'ratio<1 剔除 {len(dropped)} 组; 无复试端组 {len(zero_fushi)} 个(不产出行)')
    meta = dict(site='兰州交通大学各学院官网',
                label='2026硕士各学院一志愿复试名单(细则/公告PDF内嵌)+一志愿拟录取名单PDF(学院级拼接)',
                article_url='https://yjsc.lzjtu.edu.cn/info/1016/3484.htm(一志愿复试信息汇总);各学院__local附件PDF',
                title='兰州交通大学2026年硕士研究生各学院一志愿复试/拟录取名单',
                file='原始件/兰州交通大学/*.pdf')
    scope_extra = ('全校.htm页面被WAF(412)封锁、校级拟录取名单公示期结束已撤页，按学院级PDF拼接；'
                   '复试端仅一志愿(调剂复试名单未公布)；dqxy/tmgc/xnyxy/wy复试名单无专业列按学院级聚合，'
                   'jdxy按报考专业代码专业级聚合；缺交通运输学院等其余学院复试名单(页面被WAF封锁无法获取附件URL)')
    path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG, scope_extra=scope_extra)
    print('emit:', path, n, '行')
    out_json(SCHOOL, {'rep': rep, 'problems': problems, 'dropped': dropped,
                      'zero_fushi_groups': zero_fushi,
                      'agg': {str(k): {kk: vv for kk, vv in v.items() if kk != 'names'}
                              for k, v in agg.items()}})
    log_source(SCHOOL, [
        f'2026-12-28 采集: 学院级PDF双端拼接',
        f'  dqxy_fushi_gonggao.pdf https://dqxy.lzjtu.edu.cn/__local/7/0D/1D/66F233F877EB06339A4C819F9E5_FB1CFD0B_B1CEF.pdf',
        f'  dqxy_luqu_1v.pdf https://dqxy.lzjtu.edu.cn/__local/5/09/74/C017F3F87EA00B3FE66396680E1_9CD8D819_2FF2C.pdf',
        f'  tmgc_fushi_xize.pdf / tmgc_luqu_1v.pdf (tmgcxy.lzjtu.edu.cn __local)',
        f'  jdxy_fushi_online.pdf https://jdxy.lzjtu.edu.cn/__local/B/27/4E/BFC2B83C961231E065F39EBED6A_561C99C8_7D80C.pdf',
        f'  jdxy_fushi_offline.pdf https://jdxy.lzjtu.edu.cn/__local/6/64/6A/67C7CD93CF061D01B496CA1C0F1_7B7D0C31_C3ACC.pdf',
        f'  jdxy_luqu_1v.pdf https://jdxy.lzjtu.edu.cn/__local/4/91/7A/C19CCE1EE62742356B93A0E4A0F_0C6B18CC_7B8BC.pdf',
        f'  xnyxy_fushi_xize.pdf https://xnyxy.lzjtu.edu.cn/__local/7/30/7A/915ED78ACCDB5D1517566BA06EB_83531DC8_61913.pdf',
        f'  xnyxy_luqu_1v.pdf https://xnyxy.lzjtu.edu.cn/__local/4/07/5A/D36BCA629A551D21F9A7054EDB2_B8168ED2_2F947.pdf',
        f'  wy_fushi_xize.pdf https://wy.lzjtu.edu.cn/__local/B/77/1A/73644534F0AEC80C69C79836CA6_1A2CBBBA_218F4.pdf',
        f'  wy_luqu_1v.pdf https://wy.lzjtu.edu.cn/__local/1/5D/3E/F628C15FBDA81F1893F5608679D_AA921756_F69C.pdf',
        f'  届次鉴定: 全部考生编号第6位=6 (2026届); 弃用旧届次文件: yjsc __local/C/F5/0E (2025届邮寄名单,第6位=5)、__local/F/EB/EA (2020届校级名单,第6位=0)',
        f'  未采用(缺复试端): hgxweb/jzxy/slxy/ysxy/jjgl/mks/dxxy(缺录取端)/jtys/hgxy/cdxy/wenxue/mse/swyzy/MBA — .htm页面WAF412封锁',
    ])

if __name__ == '__main__':
    main()
