#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""华中农业大学 2026 复录比推算 adapter（迁移号 0134）。

路线：录取端 = 研究生院各学院统考拟录取名单 yjs_<代码>ssnlq2026.pdf；
      复试端 = 各学院复试成绩公示/复试名单（剔除可识别调剂：编号前5位≠10504）。
解析：统一「文本流编号锚点」法（PDF 跨页/续页免疫）。
质量红线：统考录取>复试人数的专业组不产出，记 problems。
"""
import os, re, sys, json, glob
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (pdf_text_lines, html_tables, verify, emit_migration,
                      out_json, log_source, is_tiaoji)

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '华中农业大学')
SCHOOL, CODE, MIG = '华中农业大学', '10504', 134

COLLEGES = {'301': '植物科学技术学院', '302': '动物科学技术学院、动物医学院',
            '303': '资源与环境学院', '304': '生命科学技术学院', '305': '园艺林学学院',
            '306': '经济管理学院', '307': '工学院', '308': '水产学院',
            '309': '食品科学技术学院', '310': '化学学院', '311': '文法学院',
            '312': '外国语学院', '314': '马克思主义学院', '315': '公共管理学院',
            '317': '信息学院'}

CAND = re.compile(r'^(1\d{14})$')
CODE6 = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')
CJK = re.compile(r'^[\u4e00-\u9fff·]{2,20}$')
MAJOR_STOP = {'非定向就业', '定向就业', '全日制', '非全日制', '学硕', '专硕',
              '学术学位', '专业学位', '非定向', '定向', '硕士', '学术型', '专业型'}

problems, notes = [], []


def norm_tokens(tokens):
    """拆空白 + 把粘连在姓名/序号/其他数字中的 15 位编号拆出来 + 断行拼接。"""
    out = []
    for t in tokens:
        for piece in re.split(r'\s+', t):
            if not piece:
                continue
            m = re.search(r'(1\d{14})', piece)
            if m and piece != m.group(1):
                if piece[:m.start()]:
                    out.append(piece[:m.start()])
                out.append(m.group(1))
                if piece[m.end():]:
                    out.append(piece[m.end():])
            else:
                out.append(piece)
    # 编号断行拼接：'105046' + 9位数字 → 15位编号
    merged = []
    i = 0
    while i < len(out):
        if (re.fullmatch(r'10504\d', out[i]) and i + 1 < len(out)
                and re.fullmatch(r'\d{9}', out[i + 1])):
            merged.append(out[i] + out[i + 1])
            i += 2
        else:
            merged.append(out[i])
            i += 1
    return merged


def flat_tokens_pdf(path):
    return norm_tokens([ln for _, ln in pdf_text_lines(path)])


def flat_tokens_html(path):
    h = open(path, encoding='utf-8', errors='ignore').read()
    h = re.sub(r'<script[\s\S]*?</script>|<style[\s\S]*?</style>', ' ', h)
    h = re.sub(r'<br\s*/?>', ' ', h, flags=re.I)
    h = re.sub(r'</t[dh]>', ' ', h, flags=re.I)
    h = re.sub(r'<[^>]+>', ' ', h)
    h = h.replace('&nbsp;', ' ').replace('\xa0', ' ')
    return norm_tokens([t for t in re.split(r'[\s|]+', h) if t])


def scan_rows(tokens, code_set=None, name_map=None):
    """编号锚点扫描 → [{cand, code, major, direction, skip}]。窗口提取。
    code_set: 限定专业代码集合（防误配）；name_map: 名称→代码（无代码列的文件）。"""
    out = []
    n = len(tokens)
    last_code, last_major = '', ''   # 跨页断行丢失专业列时继承上一有效行
    for i, t in enumerate(tokens):
        if not CAND.match(t):
            continue
        win = tokens[max(0, i - 5): i + 14]
        # 缺考/未参加复试 → 不计
        joined = ''.join(win)
        skip = ('缺考' in joined or '未参加复试' in joined) and '待录取' not in joined and '拟录取' not in joined
        # 复试各项全 0（无录取标记）视为缺考
        if not skip and '待录取' not in joined and '拟录取' not in joined:
            zeros = [x for x in tokens[i + 1: i + 12] if re.fullmatch(r'0(\.0+)?', x)]
            if len(zeros) >= 4:
                skip = True
        direction = '非全日制' if '非全' in joined else '全日制'   # 非全必有"非全"字样, 缺省全日制
        code, major = '', ''
        for t2 in tokens[i + 1: i + 6]:
            if CODE6.match(t2) and (code_set is None or t2 in code_set):
                code = t2
                break
        if code:
            ci = tokens.index(code, i + 1, i + 6)
            for t3 in tokens[ci + 1: ci + 5]:
                if CJK.match(t3) and t3 not in MAJOR_STOP:
                    major = t3
                    break
        if not code and name_map:
            # 无代码列：窗口内匹配已知专业名（单 token 或双 token 拼接，先编号后再编号前）
            win_after = tokens[i + 1: i + 12]
            win_before = tokens[max(0, i - 4): i]
            for seq in (win_after, win_before):
                for j, t2 in enumerate(seq):
                    for cand_name in (t2, t2 + (seq[j + 1] if j + 1 < len(seq) else '')):
                        if cand_name in name_map:
                            code, major = name_map[cand_name], cand_name
                            break
                    if code:
                        break
                if code:
                    break
        if not code and last_code:
            code, major = last_code, last_major   # 跨页续行继承
        if code:
            last_code, last_major = code, major
        out.append({'cand': t, 'code': code, 'major': major,
                    'direction': direction, 'skip': skip})
    return out


def parse_ssnlq(path, college):
    """统考拟录取名单 → 拟录取行。布局: 序号|编号|姓名|代码|名称|类别|方式|备注"""
    toks = flat_tokens_pdf(path)
    code_set = set()
    toks2 = scan_rows(toks)
    rows = []
    for r in toks2:
        if not r['code']:
            continue
        d = r['direction'] or '全日制'
        rows.append({'college': college, 'code': r['code'], 'major': r['major'],
                     'direction': d, 'cand': r['cand'], 'kind': '拟录取', 'note': ''})
    return rows


# ---------- 1) 录取端：ssnlq ----------
luqu_rows = []
college_codes = {}   # college -> set(code)
name2code = {}       # college -> {major: code}
for c3, cname in COLLEGES.items():
    f = os.path.join(RAW, f'yjs_{c3}ssnlq2026.pdf')
    if not os.path.exists(f):
        problems.append(f'{cname}({c3}) 无统考拟录取名单文件')
        continue
    rows = parse_ssnlq(f, cname)
    luqu_rows.extend(rows)
    college_codes[cname] = {r['code'] for r in rows}
    m = {}
    for r in rows:
        if r['major']:
            m.setdefault(r['major'], r['code'])
    name2code[cname] = m
    notes.append(f'录取端 {cname}: {len(rows)} 人')

# ---------- 2) 复试端 ----------
fushi_rows, tiaoji_fushi = [], 0


def add_fushi(recs, college, src):
    global tiaoji_fushi
    code2major = {c: m for m, c in name2code.get(college, {}).items()}
    cnt = 0
    for r in recs:
        if r['skip']:
            continue
        if not r['code']:
            continue
        if r['cand'][:5] != CODE:
            tiaoji_fushi += 1
            continue
        # major 统一为录取端规范名称（方向后缀/断行/空白导致的分裂收敛）
        r['major'] = code2major.get(r['code'], r['major'])
        fushi_rows.append({'college': college, 'code': r['code'], 'major': r['major'],
                           'direction': r['direction'], 'cand': r['cand'],
                           'kind': '复试', 'note': ''})
        cnt += 1
    notes.append(f'复试端 {college} [{src}]: +{cnt}')


# 301 植科：全部 301_2*/y/z/j*.pdf（一志愿+调剂成绩公示，行内含代码）
for f in sorted(glob.glob(os.path.join(RAW, '301_2*.pdf')) + glob.glob(os.path.join(RAW, '301_y*.pdf'))
                + glob.glob(os.path.join(RAW, '301_z*.pdf')) + glob.glob(os.path.join(RAW, '301_j*.pdf'))):
    recs = scan_rows(flat_tokens_pdf(f), code_set=college_codes['植物科学技术学院'], name_map=name2code['植物科学技术学院'])
    add_fushi(recs, '植物科学技术学院', os.path.basename(f))
# 301 复试名单（学硕 fsmd + 专硕 fsmdzs，含未录取者与非全，dedup 补充）
for fn in ['301_fsmd.pdf', '301_fsmdzs.pdf']:
    recs = scan_rows(flat_tokens_pdf(os.path.join(RAW, fn)),
                     code_set=college_codes['植物科学技术学院'],
                     name_map=name2code['植物科学技术学院'])
    add_fushi(recs, '植物科学技术学院', fn)

# 302 动医：文本型 PDF + OCR 行（shouyi 兽医扫描件）
for f in sorted(glob.glob(os.path.join(RAW, '302_*.pdf'))):
    recs = scan_rows(flat_tokens_pdf(f), code_set=college_codes['动物科学技术学院、动物医学院'], name_map=name2code['动物科学技术学院、动物医学院'])
    add_fushi(recs, '动物科学技术学院、动物医学院', os.path.basename(f))
ocr_f = os.path.join(RAW, '302_shouyi_ocr_rows.json')
if os.path.exists(ocr_f):
    toks = []
    for _, line in json.load(open(ocr_f, encoding='utf-8')):
        toks.extend([t for t in re.split(r'\s*\|\s*|\s+', line) if t])
    toks = [t.replace(' ', '') for t in toks]
    recs = scan_rows(norm_tokens(toks), code_set=college_codes['动物科学技术学院、动物医学院'],
                     name_map=name2code['动物科学技术学院、动物医学院'])
    add_fushi(recs, '动物科学技术学院、动物医学院', '302_兽医_OCR')

# 303 资环：26zscj（一志愿成绩）+ bulu（补录，编号前5位校验自动剔除外校）
for fn in ['303_26zscj.pdf', '303_bulu.pdf']:
    recs = scan_rows(flat_tokens_pdf(os.path.join(RAW, fn)),
                     code_set=college_codes['资源与环境学院'], name_map=name2code['资源与环境学院'])
    add_fushi(recs, '资源与环境学院', fn)
# ZBTJ_MD 为调剂名单（全调剂），仅统计不进复试端
recs = scan_rows(flat_tokens_pdf(os.path.join(RAW, '303_ZBTJ_MD.pdf')),
                 code_set=college_codes['资源与环境学院'], name_map=name2code['资源与环境学院'])
notes.append(f'303 调剂名单 ZBTJ_MD: {len(recs)} 人（调剂，不进复试端口径）')

# 304 生科：名单页（无代码列，用 ssnlq 名称映射）
for fn in ['304_学硕名单_31691.html', '304_生物与医药名单_31701.html']:
    recs = scan_rows(flat_tokens_html(os.path.join(RAW, fn)),
                     name_map=name2code['生命科学技术学院'])
    add_fushi(recs, '生命科学技术学院', fn)

# 306 经管：一志愿结果 19243（缺考剔除）+ 追加 19493
for fn in ['306_一志愿复试结果_19243.html', '306_追加计划_19493.html']:
    recs = scan_rows(flat_tokens_html(os.path.join(RAW, fn)),
                     code_set=college_codes['经济管理学院'])
    add_fushi(recs, '经济管理学院', fn)
# 调剂结果 19393 全为校外调剂，剔除
recs = scan_rows(flat_tokens_html(os.path.join(RAW, '306_调剂复试结果_19393.html')),
                 code_set=college_codes['经济管理学院'])
add_fushi(recs, '经济管理学院', '306_调剂复试结果(编号校验剔除外校)')

# 307 工：综合成绩（章节标题含代码 + 名称→代码拼接匹配）
toks307 = flat_tokens_pdf(os.path.join(RAW, '307_一志愿综合成绩.pdf'))
SECHDR = re.compile(r'[（(](\d{6}|\d{4}Z\d)[）)]')
recs307 = []
i = 0
sec_code, sec_major = '', ''
while i < len(toks307):
    t = toks307[i]
    if '综合成绩' in t and SECHDR.search(t):
        sec_code = SECHDR.search(t).group(1)
        sec_major = re.sub(r'^[一二三四五六七八九十]+、', '', t)
        sec_major = SECHDR.sub('', sec_major)
        sec_major = re.sub(r'(一级学科|专硕|学硕|专业型硕士|综合成绩|开头|普通考试考生|非全日制)+', '', sec_major).strip('（）() ')
    if CAND.match(t):
        win = ''.join(toks307[max(0, i - 4): i + 14])
        skip = '放弃复试' in win or ('缺考' in win and '待录取' not in win)
        code, major = sec_code, sec_major
        # 行内名称优先（拼接匹配 name_map）
        for j in range(i + 1, min(len(toks307) - 1, i + 13)):
            nm = toks307[j] + toks307[j + 1]
            for cand_name in (toks307[j], nm):
                if cand_name in name2code['工学院']:
                    code, major = name2code['工学院'][cand_name], cand_name
                    break
            if major and code != sec_code:
                break
        d = '非全日制' if sec_code == '' and '非全日制' in ''.join(toks307[max(0, i - 30):i]) else ''
        recs307.append({'cand': t, 'code': code, 'major': major,
                        'direction': d, 'skip': skip})
    i += 1
add_fushi(recs307, '工学院', '307_一志愿综合成绩.pdf')

# 308 水产：3 个成绩 PDF（名称→代码）+ 26741方案页复试名单双表
for fn in ['308_水生生物学.pdf', '308_渔业发展.pdf', '308_水产.pdf']:
    recs = scan_rows(flat_tokens_pdf(os.path.join(RAW, fn)),
                     name_map=name2code['水产学院'])
    add_fushi(recs, '水产学院', fn)
# 26741 名单：表1=学硕(水产090800+水生生物学071004), 表2=渔业发展095134
ssnlq308 = {r['cand']: r for r in luqu_rows if r['college'] == '水产学院'}
tabs308 = [t for t in html_tables(open(os.path.join(RAW, '308_方案页_26741.html'),
                                       encoding='utf-8', errors='ignore').read()) if len(t) > 5]
for ti, tb in enumerate(tabs308[:2]):
    recs = []
    for row in tb:
        joined = ' '.join(row)
        m = re.search(r'(1\d{14})', joined.replace(' ', ''))
        if not m:
            continue
        cand = m.group(1)
        if ti == 1:
            code, major = '095134', '渔业发展'
        else:
            ref = ssnlq308.get(cand)
            if ref:
                code, major = ref['code'], ref['major']
            else:
                code, major = '090800', '水产'   # 未录取者无法区分学硕两专业, 归多数专业(水产:水生生物≈5:1)
        recs.append({'cand': cand, 'code': code, 'major': major,
                     'direction': '', 'skip': False})
    add_fushi(recs, '水产学院', f'308_名单表{ti + 1}')
notes.append('308 学硕名单表1未录取者归090800水产(无法区分071004水生生物学, 占比小)')

# 310 化学：复试成绩（姓名在编号前，代码在编号后）
recs = scan_rows(flat_tokens_pdf(os.path.join(RAW, '310_复试成绩.pdf')),
                 code_set=college_codes['化学学院'], name_map=name2code['化学学院'])
add_fushi(recs, '化学学院', '310_复试成绩.pdf')

# 311 文法：成绩公示按专业分页（文件级专业）
WF = {'311_法学成绩_19638.html': ('030100', '法学'),
      '311_社工成绩_19658.html': ('035200', '社会工作'),
      '311_社会学调剂成绩_19848.html': ('030301', '社会学')}
for fn, (code6, mname) in WF.items():
    toks = flat_tokens_html(os.path.join(RAW, fn))
    recs = scan_rows(toks)
    for r in recs:
        r['code'], r['major'] = code6, mname
    add_fushi(recs, '文法学院', fn)

# 314 马院：名单（名称→代码）
recs = scan_rows(flat_tokens_html(os.path.join(RAW, '314_方案名单_15348.html')),
                 name_map=name2code['马克思主义学院'])
add_fushi(recs, '马克思主义学院', '314_名单')

# 317 信息：综合成绩（小节标题含代码, 兼容全角括号; major 反查 ssnlq）
toks = flat_tokens_html(os.path.join(RAW, '317_综合成绩_61591.html'))
CODE317 = {c: m for m, c in name2code['信息学院'].items()}
cur_code, cur_major = '', ''
recs317 = []
HDR = re.compile(r'[（(]?(\d{6}|\d{4}[A-Z]\d)[）)]?$')
for i, t in enumerate(toks):
    hm = HDR.match(t)
    ctx = ''.join(toks[max(0, i - 3): i + 1])
    if hm and '公示' in ctx:
        cur_code = hm.group(1)
        cur_major = CODE317.get(cur_code, '')
        continue
    if CAND.match(t):
        win = ''.join(toks[max(0, i - 4): i + 12])
        skip = ('缺考' in win or '未参加' in win) and '顺延' not in win
        d = '非全日制' if '非全' in win else '全日制'
        recs317.append({'cand': t, 'code': cur_code, 'major': cur_major,
                        'direction': d, 'skip': skip})
add_fushi(recs317, '信息学院', '317_综合成绩_61591')

# 305/309/312/315 复试端缺失
problems.append('园艺林学学院(305): 复试名单/成绩为download.jsp需codeValue动态令牌, 无法下载, 该学院不产出')
problems.append('食品科学技术学院(309): 成绩公示附件同为download.jsp需codeValue, 无法下载, 该学院不产出')
problems.append('外国语学院(312): wgy.hzau.edu.cn 多次502不可达, 复试端缺失, 该学院不产出')
problems.append('公共管理学院(315): 行管/土管/农发成绩公示页正文已撤(公示期后删除), MPA一志愿成绩页404, 仅余MPA调剂页, 该学院不产出')

# ---------- 3) 聚合 ----------
agg = {}
seen = set()


def put(rows):
    for r in rows:
        key = (r['college'], r['code'], r['major'], r['direction'])
        a = agg.setdefault(key, {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0,
                                 'luqu_unknown_id': 0})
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


put(fushi_rows)
put(luqu_rows)

# direction='' 的复试行归并：同学院同 code 仅一个 direction 组时并入
by_cc = {}
for (c, code, m, d), a in agg.items():
    by_cc.setdefault((c, code), []).append(d)
for (c, code, m, d) in list(agg.keys()):
    if d == '' and len(by_cc.get((c, code), [])) > 1:
        ds = [x for x in by_cc[(c, code)] if x]
        if len(set(ds)) == 1:
            tgt = None
            for (c2, code2, m2, d2) in agg:
                if (c2, code2) == (c, code) and d2 == ds[0]:
                    tgt = (c2, code2, m2, d2)
                    break
            if tgt and tgt != (c, code, m, d):
                for k in agg[tgt]:
                    agg[tgt][k] += agg[(c, code, m, d)][k]
                del agg[(c, code, m, d)]
            notes.append(f'{c} {code}: direction空白复试行并入{ds[0]}组')

# 质量红线：统考录取 > 复试 → 该组不产出
drop = []
for key, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if a['fushi'] > 0 and tongkao > a['fushi']:
        drop.append(key)
        problems.append(f'红线 {key[0]} {key[1]}{key[2]}{key[3]}: 统考录取{tongkao}>复试{a["fushi"]}, '
                        f'复试端不全, 该组不产出')
    elif a['fushi'] == 0 and tongkao > 0:
        drop.append(key)
        problems.append(f'红线 {key[0]} {key[1]}{key[2]}{key[3]}: 统考录取{tongkao}>复试0, '
                        f'复试端缺失, 该组不产出')
for key in drop:
    del agg[key]

probs2, report = verify(agg, SCHOOL)
problems.extend(probs2)

path, nrows = emit_migration(SCHOOL, CODE, agg, {
    'site': '华中农业大学研究生院',
    'label': '华中农业大学2026年硕士研究生复试录取信息公开(学院复试成绩公示+研究生院统考拟录取名单)',
    'article_url': 'https://yjs.hzau.edu.cn/zsgz.htm',
    'title': '华中农业大学2026年硕士研究生复试录取信息公开',
    'file': '复录比管线/原始件/华中农业大学/',
}, MIG, scope_extra='录取端=研究生院各学院统考拟录取名单(ssnlq);复试端=学院复试成绩公示/名单,'
                     '已剔除可识别调剂(编号前5位!=10504)与缺考行,为一志愿复录比口径')

out_json(SCHOOL, {'notes': notes, 'problems': problems, 'report': report,
                  'tiaoji_fushi_excluded': tiaoji_fushi, 'rows': nrows,
                  'groups': {str(k): v for k, v in agg.items()}})
for ln in report + notes:
    print(ln)
for p in problems:
    print('PROBLEM:', p)
print('migration:', path, 'rows:', nrows)
log_source(SCHOOL, [f'[run] 0134 -> {nrows} rows'])
