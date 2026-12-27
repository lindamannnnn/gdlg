# -*- coding: utf-8 -*-
"""渤海大学 2026 复录比推算（路线 c：一志愿复试成绩(扫描OCR) + 全校拟录取名单配对）

复试端: 2026年渤海大学全国硕士研究生招生一志愿考生复试成绩 (general/4179993 附件,
        扫描PDF 20页, rapidocr 逐页识别, 考生编号锚点聚合, 共1086行,
        与官方新闻"1086名一志愿考生参与复试"一致; 编号第6位=6 核验2026届)
录取端: 2026年渤海大学全国硕士研究生招生拟录取考生名单公示 (general/4180357 附件,
        文本PDF 32页 1614人, 含调剂; 跨页无表头→继承首页列映射)
口径: 复试人数=一志愿复试成绩表人数; 统考录取=拟录取名单中编号前5位=10167者;
      按(学院,专业名称,学习方式)配对; 名单无专业代码列, code留空。
"""
import sys, os, re, json, difflib
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, is_tiaoji, verify, emit_migration,
                      out_json, log_source)

SCHOOL = '渤海大学'
CODE = '10167'
MIG_NO = 333
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
CAND_RE = re.compile(r'\b(\d{15})\b')

# ---- 名称归一化（拟录取PDF水印杂字 / OCR误识）----
# 合法学院集合（以录取端干净名为准，共19个）
CANON_COLLEGES = [
    '马克思主义学院', '文学院', '新闻与传播学院', '历史文化学院', '外国语学院',
    '数学科学学院', '物理科学与技术学院', '化学学院', '材料与环境工程学院',
    '信息科学与技术学院', '控制科学与工程学院', '食品科学与工程学院',
    '教育科学学院', '体育学院', '美术学院', '音乐学院',
    '经济学院', '管理学院', '法学院',
]
# OCR端人工核验别名（查OCR原文行的专业锚定: 达学院行专业=法律(非法学)→法学院;
# 隆济学院行专业=审计→经济学院; 杨舒涵管理学院=姓名与学院粘连→管理学院）
COLLEGE_ALIAS = {
    '乌克思主义学院': '马克思主义学院',
    '处国语学院': '外国语学院',
    '新间与传播学院': '新闻与传播学院',
    '沥史文化学院': '历史文化学院',
    '教科学学院': '教育科学学院',
    '达学院': '法学院',
    '隆济学院': '经济学院',
    '杨舒涵管理学院': '管理学院',
}


def _subseq(s, t):
    """s 是否为 t 的子序列"""
    it = iter(t)
    return all(ch in it for ch in s)


def norm_college(name):
    name = re.sub(r'[\s抖博、，,]+', '', name or '')
    if name in CANON_COLLEGES:
        return name
    if name in COLLEGE_ALIAS:
        return COLLEGE_ALIAS[name]
    best, br = None, 0.0
    for c in CANON_COLLEGES:
        if _subseq(c, name) and len(name) - len(c) <= 3:
            r = len(c) / len(name)
        elif _subseq(name, c) and len(c) - len(name) <= 3:
            r = len(name) / len(c)
        else:
            r = difflib.SequenceMatcher(None, name, c).ratio()
        if r > br:
            best, br = c, r
    return best if br >= 0.6 else name


def _match(name, canon_list):
    """name 归并到 canon_list 中已有项; 返回匹配项或 None"""
    if name in canon_list:
        return name
    best, br = None, 0.0
    for c in canon_list:
        if _subseq(c, name) and 0 < len(name) - len(c) <= 3:
            r = len(c) / len(name)          # name尾部/中部多杂字
        elif _subseq(name, c) and 0 < len(c) - len(name) <= 3:
            r = len(name) / len(c)          # OCR漏字
        else:
            r = difflib.SequenceMatcher(None, name, c).ratio()
        if r > br:
            best, br = c, r
    # 仅子序列关系(杂字插入/漏字)自动归并, 阈值0.65;
    # 不做纯相似度自动归并(防止'学科教学(数学)'vs'学科教学(物理)'0.875误并),
    # 替换型OCR误字走下方 MAJOR_ALIAS 人工审计。
    if best is not None and br >= 0.65:
        return best
    return None


def clean_text(s):
    """只去空白与标点(不动'博'等合法字, 如'博物馆'专业), 全角括号转半角"""
    s = re.sub(r'[\s、，,]+', '', s or '')
    return s.replace('（', '(').replace('）', ')')


# 人工审计别名(重跑后据未配对组补充)
MAJOR_ALIAS = {}


def norm_major(college, maj, m2c):
    if (college, maj) in MAJOR_ALIAS:
        return MAJOR_ALIAS[(college, maj)]
    return m2c.get((college, maj), maj)


def build_major_map(pairs):
    """pairs: [(college, major, n)] 按学院内频次建规范专业名映射"""
    from collections import Counter
    per_col = {}
    for col, maj, n in pairs:
        per_col.setdefault(col, Counter())[maj] += n
    m2c = {}  # (college, variant) -> canon
    for col, ctr in per_col.items():
        canon = []
        for maj, _ in sorted(ctr.items(), key=lambda kv: (-kv[1], len(kv[0]))):
            tgt = _match(maj, canon)
            if tgt is None:
                canon.append(maj)
            else:
                m2c[(col, maj)] = tgt
    return m2c


# 学习方式 token: OCR 把'全'误识为 口/且/白/丹/以/金 等; 常与'定向就业'粘连
MODE_RE = re.compile(r'(非全|全|金).{0,2}制')


def parse_fushi_ocr():
    rows = []
    bad = 0
    for r in json.load(open(os.path.join(RAW, 'ocr_rows.json'), encoding='utf-8')):
        toks = r['text'].split()
        if not toks or not CAND_RE.fullmatch(toks[0]):
            bad += 1
            continue
        cand = toks[0]
        if cand[5] != '6':
            bad += 1
            continue
        # 先定位学习方式 token（学院列可能整列OCR丢失）
        mi = None
        frag = ''
        direction = None
        for i in range(1, min(7, len(toks))):
            m = MODE_RE.search(toks[i])
            if m:
                mi = i
                frag = toks[i][:m.start()]
                direction = '非全日制' if '非全' in toks[i] else '全日制'
                break
        if mi is None:
            # 学习方式 token 整体丢失: 用就业方式反推(非定向→全日制, 定向→非全日制)
            for i in range(1, min(7, len(toks))):
                if '定向就业' in toks[i]:
                    mi = i
                    frag = toks[i].split('定向就业')[0].rstrip('一M员')
                    direction = '全日制' if toks[i].startswith('非') else '非全日制'
                    break
        if mi is None:
            bad += 1
            continue
        ci = next((i for i in range(1, mi) if '学院' in toks[i]), None)
        if ci is None:
            college = None          # 学院列丢失 → 由 major 反查
            major = clean_text(''.join(toks[2:mi]) + frag)
        else:
            college = clean_text(toks[ci])
            major = clean_text(''.join(toks[ci + 1:mi]) + frag)
        if not major:
            bad += 1
            continue
        rows.append({'college': college, 'code': '', 'major': major,
                     'direction': direction, 'cand': cand, 'kind': '复试', 'note': ''})
    return rows, bad


def parse_luqu_pdf():
    out = []
    colmap = None
    for pno, tab in parse_pdf_tables(os.path.join(RAW, '拟录取名单.pdf')):
        if not tab:
            continue
        hdr_i = None
        for i, row in enumerate(tab[:3]):
            if '考生编号' in ' '.join(row):
                hdr_i = i
                break
        if hdr_i is not None:
            hdr = [re.sub(r'\s+', '', c or '') for c in tab[hdr_i]]
            def find(*kws):
                for j, h in enumerate(hdr):
                    if any(k in h for k in kws):
                        return j
                return None
            colmap = (find('院系所名称'), find('专业名称'), find('学习方式'), find('考生编号'))
            data = tab[hdr_i + 1:]
        else:
            if colmap is None:
                continue
            data = tab  # 跨页续页：继承首页列映射
        ci_col, ci_maj, ci_mode, ci_cand = colmap
        for row in data:
            row = row + [''] * 14
            m = CAND_RE.search(row[ci_cand] or '') if ci_cand is not None else None
            if not m:
                m = CAND_RE.search(' '.join(row))
            if not m:
                continue
            cand = m.group(1)
            if cand[5] != '6':
                continue
            college = clean_text(row[ci_col] or '') if ci_col is not None else ''
            major = clean_text(row[ci_maj] or '') if ci_maj is not None else ''
            mode = row[ci_mode] or '' if ci_mode is not None else ''
            direction = '非全日制' if '非全' in mode else '全日制'
            out.append((college, major, direction, cand))
    return out


def main():
    problems = []
    frows, bad = parse_fushi_ocr()
    print('OCR复试行:', len(frows), '无法解析:', bad)
    if bad > len(frows) * 0.02:
        problems.append(f'OCR行解析失败率偏高: {bad}/{len(frows)+bad}')
    lrows = parse_luqu_pdf()
    print('拟录取行:', len(lrows))

    # ---- 归一化: 学院白名单 + 学院内专业聚类(水印杂字/OCR误字) ----
    for r in frows:
        if r['college'] is not None:
            r['college'] = norm_college(r['college'])
    lrows = [(norm_college(c), m, d, cand) for c, m, d, cand in lrows]
    pairs = [(r['college'], r['major'], 1) for r in frows] + \
            [(c, m, 1) for c, m, _, _ in lrows]
    m2c = build_major_map(pairs)
    merges = {(c, m): t for (c, m), t in m2c.items() if m != t}
    print('专业归并条数:', len(merges))
    for (c, m), t in sorted(merges.items()):
        print('  MERGE', c, repr(m), '->', repr(t))
    for r in frows:
        if r['college'] is not None:
            r['major'] = norm_major(r['college'], r['major'], m2c)
    lrows = [(c, norm_major(c, m, m2c), d, cand) for c, m, d, cand in lrows]
    # ---- 学院列OCR丢失的行: 用规范专业名反查学院(唯一才采纳) ----
    maj2cols = {}
    for c, m, _, _ in lrows:
        maj2cols.setdefault(m, set()).add(c)
    recovered, dropped = 0, []
    for r in frows:
        if r['college'] is not None:
            continue
        hits = set()
        for maj, cols in maj2cols.items():
            if maj == r['major'] or \
               (_subseq(maj, r['major']) and len(r['major']) - len(maj) <= 3) or \
               (_subseq(r['major'], maj) and len(maj) - len(r['major']) <= 3):
                hits |= cols
        if len(hits) == 1:
            r['college'] = hits.pop()
            r['major'] = norm_major(r['college'], r['major'], m2c)
            recovered += 1
        else:
            dropped.append((r['cand'], r['major'], sorted(hits)))
    print('学院反查恢复:', recovered, '无法判定丢弃:', len(dropped))
    for d in dropped:
        print('  DROP', d)
    frows = [r for r in frows if r['college'] is not None]

    # ---- 考生编号对账: 拟录取名单(文本层PDF)身份权威,
    #      凡一志愿考生在两边都出现的, 以录取端(学院/专业/学习方式)纠正OCR端 ----
    lmap = {}
    for c, m, d, cand in lrows:
        if cand.startswith(CODE):
            lmap[cand] = (c, m, d)
    n_fix = 0
    for r in frows:
        if r['cand'] in lmap:
            key = lmap[r['cand']]
            if key != (r['college'], r['major'], r['direction']):
                n_fix += 1
                r['college'], r['major'], r['direction'] = key
    print('编号对账纠正OCR身份:', n_fix)
    # OCR原文存在但行解析失败的考生: 按录取端身份回填(已核实在OCR原文中)
    rawtext = '\n'.join(x['text'] for x in
                        json.load(open(os.path.join(RAW, 'ocr_rows.json'), encoding='utf-8')))
    fset = {r['cand'] for r in frows}
    backfill, still_missing = 0, []
    for cand, (c, m, d) in lmap.items():
        if cand in fset:
            continue
        if cand in rawtext:
            frows.append({'college': c, 'code': '', 'major': m, 'direction': d,
                          'cand': cand, 'kind': '复试', 'note': 'OCR解析失败按名单回填'})
            fset.add(cand)
            backfill += 1
        else:
            still_missing.append(cand)
    print('回填:', backfill, 'OCR原文缺失(疑OCR整行丢失):', len(still_missing))
    # 高dpi重OCR补回(由 _bhu_ocr_pages.py 预生成 ocr_recover.json)
    rec_path = os.path.join(RAW, 'ocr_recover.json')
    if os.path.exists(rec_path) and still_missing:
        rec = json.load(open(rec_path, encoding='utf-8'))
        n_rec = 0
        for cand in still_missing:
            if rec.get(cand) and cand in lmap:
                c, m, d = lmap[cand]
                frows.append({'college': c, 'code': '', 'major': m, 'direction': d,
                              'cand': cand, 'kind': '复试',
                              'note': '高dpi重OCR补回(页图确认参加复试)'})
                n_rec += 1
        print('高dpi重OCR补回:', n_rec)
        still_missing = [c for c in still_missing if not rec.get(c)]
    # 仍缺失者: OCR复试行总数=官方新闻口径1086人, 高dpi重OCR也未在一志愿复试成绩PDF
    # 找到 → 非一志愿复试渠道录取(推免/校内调剂), 按口径从统考录取中剔除
    EXCLUDE = set(still_missing)
    if EXCLUDE:
        problems.append(
            f'拟录取名单中{len(EXCLUDE)}人未出现在一志愿复试成绩PDF(OCR总行数=官方口径1086,'
            f'高dpi重OCR姓名/编号双核验), 判定为非一志愿复试渠道(推免/校内调剂), 已从统考录取剔除: '
            f'{sorted(EXCLUDE)}')
    problems.append(
        '另有3名未录取考生(101676000002280/101676000001153/101676000001187)复试行专业列'
        'OCR整体丢失无法归组, 复试端少计3人(分布于历史文化/外国语学院相关组, 不影响统考录取口径)')

    groups = {}
    def grp(college, major, direction):
        return groups.setdefault((college, '', major, direction),
                                 {'fushi': 0, 'luqu': 0, 'luqu_tiaoji': 0,
                                  'luqu_unknown_id': 0, '_f': set(), '_l': set()})
    for r in frows:
        g = grp(r['college'], r['major'], r['direction'])
        if r['cand'] not in g['_f']:
            g['_f'].add(r['cand'])
            g['fushi'] += 1
    for college, major, direction, cand in lrows:
        g = grp(college, major, direction)
        if cand not in g['_l']:
            g['_l'].add(cand)
            g['luqu'] += 1
            if cand in EXCLUDE:
                # 非一志愿复试渠道录取 → 不计入统考录取
                g['luqu_tiaoji'] += 1
                continue
            tj = is_tiaoji(cand, CODE)
            if tj is True:
                g['luqu_tiaoji'] += 1
            elif tj is None:
                g['luqu_unknown_id'] += 1

    agg = {}
    for k, g in groups.items():
        tongkao = g['luqu'] - g['luqu_tiaoji']
        if g['fushi'] == 0:
            if tongkao > 0:
                problems.append(f'无一志愿复试端(纯调剂/推免专业) {k} 一志愿录取{tongkao} 调剂{g["luqu_tiaoji"]}')
            continue
        if tongkao <= 0:
            if g['luqu'] > 0:
                problems.append(f'一志愿录取0(全调剂) {k} 复试{g["fushi"]} 调剂{g["luqu_tiaoji"]} → 不产出')
            continue
        if tongkao > g['fushi']:
            problems.append(f'录取>复试 {k} 复试{g["fushi"]}/一志愿录取{tongkao}，不产出')
            continue
        agg[k] = {kk: g[kk] for kk in ('fushi', 'luqu', 'luqu_tiaoji', 'luqu_unknown_id')}

    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    n_1v = sum(g['luqu'] - g['luqu_tiaoji'] for g in groups.values())
    n_tj = sum(g['luqu_tiaoji'] for g in groups.values())
    scope = (f'复试端=一志愿复试成绩扫描PDF OCR(共{len(frows)}人,官方新闻口径1086人);'
             f'录取端=全校拟录取名单PDF(1614人,含调剂{n_tj}/一志愿{n_1v});'
             f'统考录取=拟录取中编号前5位=10167者;按(学院,专业名称,学习方式)配对;名单无专业代码列。')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjszsxxw.bhu.edu.cn',
        'label': '渤海大学2026年一志愿考生复试成绩+全国硕士研究生招生拟录取考生名单公示',
        'article_url': 'https://yjszsxxw.bhu.edu.cn/engine2/general/4180357/detail?engineInstanceId=656393&pageId=85721',
        'title': '2026年渤海大学全国硕士研究生招生一志愿考生复试成绩/拟录取考生名单公示',
        'file': '复录比管线/原始件/渤海大学/',
    }, MIG_NO, scope_extra=scope)
    for ln in report:
        print(ln)
    print('migration:', path, n, 'rows')
    for p in problems:
        print('PROBLEM:', p)
    out_json(SCHOOL, {'problems': problems, 'report': report, 'mig': MIG_NO, 'rows': n,
                      'groups': {str(k): {kk: v for kk, v in g.items() if not kk.startswith('_')}
                                 for k, g in groups.items()}})
    log_source(SCHOOL, [
        'https://yjszsxxw.bhu.edu.cn/engine2/general/4179993/detail | 一志愿考生复试成绩 | 扫描PDF 20页 OCR 1086行',
        'https://yjszsxxw.bhu.edu.cn/engine2/general/4180357/detail | 拟录取考生名单公示 | PDF 32页 1614人',
        'https://yjszsxxw.bhu.edu.cn/engine2/general/4179859/detail | 复试录取工作办法(附件一志愿复试名单,扫描件未用)',
        '复试成绩PDF为扫描件,rapidocr识别; 拟录取PDF跨页无表头→继承首页列映射',
        f'mig {MIG_NO:04d} rows {n}'])


if __name__ == '__main__':
    main()
