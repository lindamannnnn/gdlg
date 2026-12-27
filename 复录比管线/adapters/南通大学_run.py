#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""南通大学 2026 复录比推算 adapter（迁移号 0174）。

路线：研招网汇总页(yjszs.ntu.edu.cn c7623a287434 复试 / c7623a288559 拟录取)
      → 27 个学院各自的「一志愿复试名单/成绩公示」+「一志愿拟录取公示」。
解析：文本流编号锚点（PDF/xlsx/xls/HTML 统一转 token 序列），跨页免疫。
      专业代码=窗口内首个 ^\\d{6}$ 或后跟专业名的 ^\\d{4}$ token；
      旷考/缺考/放弃行剔除；调剂按考生编号前5位!=10304剔除。
红线：统考录取>复试的组不产出，记 problems。
"""
import os, re, sys, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_xlsx_rows, pdf_text_lines, is_tiaoji, verify,
                      emit_migration, out_json, log_source)

SCHOOL, CODE, MIG = '南通大学', '10304', 174
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

CAND = re.compile(r'^(1\d{14})$')
CODE6 = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')
CODE4 = re.compile(r'^\d{4}$')
CJK = re.compile(r'^[\u4e00-\u9fff·、（）()\-—]+$')
BAD = ('旷考', '缺考', '放弃', '未参加')
STOP = {'非定向', '定向', '全日制', '非全日制', '定向就业', '非定向就业', '备注'}
BAD_MAJOR = {'拟录取类型', '录取类型', '专业名称', '专业', '备注', '姓名', '学院'}  # 表头词误抓
problems, notes = [], []


def tokens_of(path):
    low = path.lower()
    if low.endswith('.pdf'):
        toks = []
        for _, ln in pdf_text_lines(path):
            toks.extend(re.split(r'\s+', ln.strip()))  # 同行多列布局(编号 代码 专业)需再切分
        return [t for t in toks if t]
    if low.endswith('.xlsx'):
        toks = []
        for r in parse_xlsx_rows(path):
            for c in r:
                if c:
                    toks.extend(re.split(r'\s+', c.strip()))
        return [t for t in toks if t]
    if low.endswith('.xls'):
        import xlrd
        wb = xlrd.open_workbook(path)
        toks = []
        for sh in wb.sheets():
            for i in range(sh.nrows):
                for j in range(sh.ncols):
                    v = str(sh.cell_value(i, j)).strip()
                    if v and v != '0.0':
                        v = re.sub(r'\.0$', '', v)
                        toks.extend(re.split(r'\s+', v))
        return [t for t in toks if t]
    if low.endswith('.html'):
        h = open(path, encoding='utf-8', errors='ignore').read()
        h = re.sub(r'<script[\s\S]*?</script>|<style[\s\S]*?</style>', ' ', h)
        h = re.sub(r'<[^>]+>', ' ', h)
        h = h.replace('&nbsp;', ' ').replace('\xa0', ' ')
        return [t for t in re.split(r'\s+', h) if t]
    return []


def scan(toks, college):
    """编号锚点 → [{cand, code, major, skip}]"""
    out = []
    last = ('', '')  # 合并单元格沿用: (code, major)
    for i, t in enumerate(toks):
        if not CAND.match(t):
            continue
        win = toks[i + 1: i + 13]
        joined = ''.join(win)
        skip = any(b in joined for b in BAD)
        code = major = ''
        # 代码: 6位 或 (4位且紧邻CJK专业名)
        for j, x in enumerate(win):
            cand_code = None
            if CODE6.match(x):
                cand_code = x
            elif CODE4.match(x) and j + 1 < len(win) and CJK.match(win[j + 1]) \
                    and win[j + 1] not in STOP and not re.match(r'^\d', win[j + 1]):
                cand_code = x
            if cand_code:
                # major = 代码后第1个CJK(排除STOP/方向词)，可拼接括注
                mj = j + 1
                parts = []
                while mj < len(win) and len(parts) < 3:
                    w2 = win[mj]
                    if CJK.match(w2) and w2 not in STOP and not re.search(r'定向|全日制', w2):
                        parts.append(w2)
                        mj += 1
                    else:
                        break
                # 若代码前紧邻的才是专业名（code在major后布局）
                if not parts and j > 0 and CJK.match(win[j - 1]):
                    parts = [win[j - 1]]
                if parts:
                    code = cand_code
                    major = ''.join(parts).strip('（）()、')
                    break
        if code and len(code) == 4:
            code += '00'   # 名单常截断为4位(1007药学/1352音乐等)→补齐6位
        # 专业名归一化: 去括注(方向差异,如 小学教育(语文) vs 小学教育)、去尾缀符号
        major = re.sub(r'[（(].*$', '', re.sub(r'\s+', '', major)).strip('-—·、')
        if major in BAD_MAJOR:
            code, major = '', ''
        if not code and last[0]:
            code, major = last  # 合并单元格: 专业代码/名称仅组内首行出现, 沿用上组
        if code:
            last = (code, major)
        out.append({'cand': t, 'college': college, 'code': code,
                    'major': major, 'skip': skip})
    return out


def parse_source(files, college, kind):
    """附件优先；附件无编号则退回页面。"""
    atts = [f for f in files if not f.endswith('.html')]
    pages = [f for f in files if f.endswith('.html')]
    recs = []
    used = []
    for f in atts:
        rs = scan(tokens_of(os.path.join(RAW, f)), college)
        if rs:
            recs.extend(rs)
            used.append(f)
    if not recs:
        for f in pages:
            rs = scan(tokens_of(os.path.join(RAW, f)), college)
            if rs:
                recs.extend(rs)
                used.append(f)
    n_skip = sum(1 for r in recs if r['skip'])
    n_nocode = sum(1 for r in recs if not r['code'])
    rows = []
    for r in recs:
        if r['skip'] or not r['code']:
            continue
        rows.append({'college': r['college'], 'code': r['code'], 'major': r['major'],
                     'direction': '', 'cand': r['cand'], 'kind': kind, 'note': ''})
    notes.append(f'{kind} {college}: {len(recs)}条(剔除缺考{n_skip}/无代码{n_nocode}) 来源={used}')
    return rows


manifest = json.load(open(os.path.join(RAW, 'manifest.json'), encoding='utf-8'))
all_rows = []
for college, ent in manifest.items():
    if college in ('图书馆', '神经再生重点实验室'):
        problems.append(f'{college}: 页面为图片/空页，无法解析，该学院不产出')
        continue
    if college == '医学院':
        problems.append('医学院: 一志愿复试名单为9.3MB扫描件PDF(无文本层), 无法解析, 该院各专业组按红线不产出')
        continue
    if ent.get('fushi_error'):
        problems.append(f'{college}: 复试页抓取失败 {ent["fushi_error"]}')
        continue
    if ent.get('luqu_error'):
        problems.append(f'{college}: 拟录取页抓取失败 {ent["luqu_error"]}')
        continue
    all_rows.extend(parse_source(ent.get('fushi', []), college, '复试'))
    all_rows.extend(parse_source(ent.get('luqu', []), college, '拟录取'))

# ---------- 聚合 ----------
agg, seen = {}, set()
for r in all_rows:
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

# major 空名组并同学院同代码唯一组
by_cc = {}
for (c, code, m, d) in agg:
    by_cc.setdefault((c, code), set()).add(m)
for key in list(agg.keys()):
    c, code, m, d = key
    if m == '' and len(by_cc.get((c, code), set())) > 1:
        ms = [x for x in by_cc[(c, code)] if x]
        if len(ms) == 1:
            tgt = (c, code, ms[0], d)
            if tgt in agg and tgt != key:
                for k2 in agg[tgt]:
                    agg[tgt][k2] += agg[key][k2]
                del agg[key]
                notes.append(f'{c} {code}: 空专业名组并入 {ms[0]}')

# 红线
drop = []
for key, a in agg.items():
    tongkao = a['luqu'] - a['luqu_tiaoji']
    if tongkao > a['fushi']:
        drop.append(key)
        problems.append(f'红线 {key}: 统考录取{tongkao}>复试{a["fushi"]}, 该组不产出')
for key in drop:
    del agg[key]

probs2, report = verify(agg, SCHOOL)
problems.extend(probs2)
path, nrows = emit_migration(SCHOOL, CODE, agg, {
    'site': '南通大学研究生招生网',
    'label': '南通大学2026年各学院一志愿复试名单+拟录取名单(研招网汇总页)',
    'article_url': 'https://yjszs.ntu.edu.cn/2026/0318/c7623a287434/page.htm',
    'title': '南通大学2026年各学院硕士研究生一志愿具有复试资格名单',
    'file': '复录比管线/原始件/南通大学/',
}, MIG, scope_extra='复试端=各学院一志愿复试名单/成绩公示(研招网汇总页27学院,图书馆与神经再生实验室为图片名单未覆盖);'
                    '录取端=各学院一志愿拟录取公示,调剂按考生编号前5位!=10304剔除;'
                    '缺考/旷考行已剔除;名单不区分全日制/非全')
out_json(SCHOOL, {'notes': notes, 'problems': problems, 'report': report, 'rows': nrows,
                  'groups': {str(k): v for k, v in agg.items()}})
for ln in report:
    print(ln)
for p in problems:
    print('PROBLEM:', p)
print('migration:', path, 'rows:', nrows)
log_source(SCHOOL, [
    'https://yjszs.ntu.edu.cn/2026/0318/c7623a287434/page.htm | 各学院一志愿复试资格名单汇总页',
    'https://yjszs.ntu.edu.cn/2026/0402/c7623a288559/page.htm | 各学院一志愿拟录取名单公示汇总页',
    'https://jttm.ntu.edu.cn/2026/0327/c5262a288138/page.htm | 交通土木一志愿复试成绩公示(替代502页)',
    'https://tzyx.ntu.edu.cn/2026/0507/c2277a290505/page.htm | 特种医学研究院拟录取名册(含一志愿xlsx)',
    f'[run] 0174 -> {nrows} rows'])
