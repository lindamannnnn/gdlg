#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""兰州理工大学 2026 复录比推算 adapter（迁移号 0201）。

路线（B区院校，校/院均不公布复试名单，过线即复试）：
  双端单表 = 各学院《2026年硕士研究生招生复试一志愿拟录取结果公示》名单，
  表内含 不予录取/放弃复试/空备注(未录取) 行 → 复试端；备注=拟录取 → 录取端。
  口径 = 一志愿复录比；调剂批次公示一律不采。
解析：PDF 统一「15位考生编号锚点」文本流扫描（跨页/续页免疫）；
      .md 为 WebFetch 抓取的内联表落盘（.htm 页面对直连 412，见 problems）。
质量红线：统考录取>复试人数的专业组不产出，记 problems。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (pdf_text_lines, aggregate, verify, emit_migration,
                      out_json, log_source, is_tiaoji)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '兰州理工大学')
SCHOOL, CODE, MIG = '兰州理工大学', '10731', 201

CAND = re.compile(r'^1\d{14}$')
CJK = re.compile(r'^[\u4e00-\u9fff·（）()]{2,20}$')
NUM = re.compile(r'^\d{1,3}(\.\d+)?$')

problems, notes = [], []

# (学院, 文件, 类型, 来源URL)
FILES = [
    ('机电工程学院', '机电_一志愿拟录取.pdf', 'pdf',
     'https://jidian.lut.edu.cn/__local/6/98/72/C6FF9B97424AE3A58E90CEF13EE_16B95F06_3CB18.pdf'),
    ('微电子现代产业学院', '微电子_一志愿拟录取.pdf', 'pdf',
     'https://weidianzi.lut.edu.cn/__local/6/43/26/A4180401571DB8887F1DE1E3243_60345B89_AD3E.pdf'),
    ('外国语学院', '外国语_一志愿拟录取.pdf', 'pdf',
     'https://waiyu.lut.edu.cn/__local/9/56/B2/0085C2A916342AC52D35BC73F0E_56601DC1_1D16D.pdf'),
    ('材料科学与工程学院', '材料_一志愿拟录取.md', 'md',
     'https://cailiao.lut.edu.cn/info/1294/25443.htm'),
    ('石油化工学院', '石化_一志愿拟录取.md', 'md',
     'https://huagong.lut.edu.cn/info/1367/10061.htm'),
    ('冶金与环境学院', '冶环_一志愿拟录取.md', 'md',
     'https://yjyhj.lut.edu.cn/info/1027/2012.htm'),
]


def flat_tokens_pdf(path):
    toks = []
    for _, ln in pdf_text_lines(path):
        for t in re.split(r'\s+', ln.strip()):
            if t:
                toks.append(t)
    return toks


def cross_page_check(path):
    """逐页检查：≥5 个 15 位编号但无表头（考生编号/序号）的页 → 记录。
    文本锚点法对此免疫，仅作审计留痕。"""
    import fitz
    doc = fitz.open(path)
    for pno, page in enumerate(doc, 1):
        txt = page.get_text()
        n_ids = len(re.findall(r'1\d{14}', txt))
        has_hdr = ('考生编号' in txt) or ('序号' in txt)
        if n_ids >= 5 and not has_hdr:
            notes.append(f'跨页续页 {os.path.basename(path)} 第{pno}页: {n_ids}个编号无表头（锚点法已覆盖）')


def scan_pdf(path, college):
    """编号锚点扫描 → rows。状态取自编号后窗口；专业=编号后首个CJK（相邻CJK拼接）。"""
    toks = flat_tokens_pdf(path)
    rows = []
    stat_cnt = {'拟录取': 0, '不予录取': 0, '放弃复试': 0, '空备注': 0}
    for i, t in enumerate(toks):
        if not CAND.match(t):
            continue
        # 窗口取8：状态词最远在第6位（3成绩+2段专业名+1备注）；
        # 窗口再大就会把"空备注行的下一行拟录取"误吸进来（机电实测227→229）
        win = toks[i + 1: i + 9]
        joined = ''.join(win)
        if '不予录取' in joined:
            st = '不予录取'
        elif '放弃复试' in joined or '未参加复试' in joined:
            st = '放弃复试'
        elif '拟录取' in joined:
            st = '拟录取'
        else:
            st = '空备注'
        # 专业：编号后跳过成绩数字，取首个CJK并拼接相邻CJK（如 外国语言学及+应用语言学）
        major = ''
        for j, t2 in enumerate(win):
            if NUM.match(t2):
                continue
            if CJK.match(t2) and '录取' not in t2 and '放弃' not in t2 and '备注' not in t2:
                major = t2
                k = j + 1
                while k < len(win) and CJK.match(win[k]) and '录取' not in win[k] \
                        and '放弃' not in win[k] and len(major) < 12:
                    major += win[k]
                    k += 1
                break
            if not NUM.match(t2):
                break  # 遇到非数字非专业token（如下一行序号前的姓名），停止
        if not major:
            problems.append(f'{college} {t} 未能提取专业，已跳过')
            continue
        stat_cnt[st] += 1
        rows.append({'college': college, 'code': '', 'major': major, 'direction': '',
                     'cand': t, 'status': st})
    notes.append(f'{college} [{os.path.basename(path)}]: 锚定{len(rows)} 状态分布{stat_cnt}')
    return rows


def scan_md(path, college):
    rows = []
    stat_cnt = {}
    for ln in open(path, encoding='utf-8'):
        ln = ln.strip()
        if not re.match(r'^\d+\|', ln):
            continue
        f = [x.strip() for x in ln.split('|')]
        if len(f) < 8 or not CAND.match(f[2]):
            problems.append(f'{college} 行解析失败: {ln[:60]}')
            continue
        st = f[7] if f[7] else '空备注'
        stat_cnt[st] = stat_cnt.get(st, 0) + 1
        rows.append({'college': college, 'code': '', 'major': f[6], 'direction': '',
                     'cand': f[2], 'status': st})
    notes.append(f'{college} [{os.path.basename(path)}]: {len(rows)}行 状态分布{stat_cnt}')
    return rows


# ---------- 采集 ----------
all_rows = []
src_files, src_urls = [], []
for college, fn, typ, url in FILES:
    p = os.path.join(RAW, fn)
    if not os.path.exists(p):
        problems.append(f'{college} 缺原始件 {fn}')
        continue
    if typ == 'pdf':
        cross_page_check(p)
        recs = scan_pdf(p, college)
    else:
        recs = scan_md(p, college)
    src_files.append(fn)
    src_urls.append(url)
    all_rows.extend(recs)

# 调剂防御性检查（一志愿表应全为10731前缀）
tj = [r for r in all_rows if is_tiaoji(r['cand'], CODE)]
if tj:
    problems.append(f'一志愿表中发现非本校前缀编号 {len(tj)} 个，已按调剂剔除录取端')

# 双端展开：复试 = 非放弃复试行；录取 = 拟录取行
rows = []
for r in all_rows:
    if r['status'] in ('放弃复试', '未参加复试'):
        continue
    rows.append({'college': r['college'], 'code': r['code'], 'major': r['major'],
                 'direction': r['direction'], 'cand': r['cand'], 'kind': '复试', 'note': ''})
    if r['status'] == '拟录取':
        rows.append({'college': r['college'], 'code': r['code'], 'major': r['major'],
                     'direction': r['direction'], 'cand': r['cand'], 'kind': '拟录取', 'note': ''})

# 空备注说明（机电45行：对照校级拟录取名单仅4人递补录取，按公示表口径不计录取）
notes.append('机电学院空备注45行按表内备注口径计为未录取（对照校级拟录取名单其中4人后递补录取，保守不计）')

# 采集缺口（复试端不可得，相关学院整院不产出）
BLOCKED = [
    '计算机与人工智能学院: 一志愿拟录取PDF走download.jsp验证码(wbfileid=E381F6EA6B88F20E481B6A3D7C89C2D9)，无__local直链，未获取',
    '土木与水利工程学院: 一志愿拟录取PDF走download.jsp验证码(wbfileid=0ED9CBD1CEC5AC320C5764771225DBCE)，未获取',
    '自动化与电气工程学院: 一志愿结果为docx附件同样验证码拦截，未获取',
    '理学院: 一志愿拟录取公示页(info/1214/79xx)已下线404，未获取',
    '能源与动力工程学院: 官网通知公告无一志愿拟录取公示（仅复试通知7353/调剂公告7361），或未发布或已下线',
    '生命科学与工程学院: 一志愿拟录取公示未检索到（仅见调剂批次11286/11291）',
    '经济管理学院/文学院/绿色能源与储能学院/建筑与艺术设计学院/马克思主义学院/体育教学研究部: 一志愿公示直链未检索到（口袋兰理公众号证实建艺/经管/外语/微电子、能动/文/土木/绿储曾发布，但官网原文多已下线或验证码拦截）',
    'lut.edu.cn全系.htm页面对直连请求返回412(WAF)，本次内联表均经WebFetch远端渲染抓取落盘为.md',
]
problems.extend(BLOCKED)

agg = aggregate(rows, CODE)

# ---------- 质量红线：统考录取>复试 的组不产出 ----------
dropped = []
for key, a in list(agg.items()):
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        dropped.append(key)
        problems.append(f'红线剔除 {key}: 统考录取{tongkao}>复试{a["fushi"]}，复试端不全')
        del agg[key]
if dropped:
    notes.append(f'红线剔除 {len(dropped)} 组')

vprob, rep = verify(agg, SCHOOL)
problems.extend(vprob)
notes.extend(rep)

source_meta = {
    'site': '兰州理工大学各学院官网',
    'label': '兰州理工大学各学院2026年硕士研究生招生复试一志愿拟录取结果公示（机电/微电子/外国语/材料/石化/冶环）',
    'article_url': src_urls[0] if src_urls else '',
    'title': '2026年硕士研究生招生复试一志愿拟录取结果公示',
    'file': ';'.join(src_files),
}
mig_path, n_rows = emit_migration(SCHOOL, CODE, agg, source_meta, MIG,
                                  scope_extra='一志愿复录比；调剂批次公示未纳入；')
notes.append(f'migration: {mig_path} rows={n_rows}')

out_json(SCHOOL, {'notes': notes, 'problems': problems,
                  'groups': {str(k): {kk: (vv if not isinstance(vv, set) else sorted(vv))
                                      for kk, vv in v.items()}
                             for k, v in agg.items()}})
log_source(SCHOOL, [f'{u}' for u in src_urls] + ['', '== notes =='] + notes
           + ['', '== problems =='] + problems)
print('\n'.join(notes))
print('== problems ==')
print('\n'.join(problems) if problems else '(none)')
