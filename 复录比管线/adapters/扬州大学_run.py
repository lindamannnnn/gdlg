# -*- coding: utf-8 -*-
"""扬州大学 2026 复录比推算（校级拟录取 PDF + 20 个学院复试件，文本行解析）
来源: yjsc.yzu.edu.cn + 各学院站（__local 直链，瑞数 WAF 拦截 download.jsp）
  - 录取端: 2026 拟录取名单（不含推免）校级 PDF 60 页，4543 人/30 单位
    行结构: 院系代码 院系名称 姓名 考生编号 专业代码 专业名称 学习方式 录取类别 成绩×3
    （含 1 条姓名+编号粘连行）
  - 复试端: 20 个学院一志愿复试名单/成绩件（多模板，逐件适配）
缺失单位（复试端附件被 WAF 拦截或无公开一志愿件，迁移中 fushi=0 自动跳过）:
  001文学院 002社会发展学院 008数学学院(仅查获2021旧件已剔除) 009物理科学与技术学院
  017环境科学与工程学院 022兽医学院 024医学部第一批(仅第二批临床) 026旅游烹饪学院
  027食品科学与工程学院 029美术与设计学院 030碳中和技术研究院
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import aggregate, verify, emit_migration, out_json, log_source
import pymupdf

SCHOOL = '扬州大学'
CODE = '11117'
MIG_NO = 153
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)

CAND = re.compile(r'^1\d{14}$')
CAND_S = re.compile(r'(1\d{14})')
CODE6 = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)$')
MODES = ('全日制', '非全日制')

# 复试端专业名→代码映射（仅专业名无代码的件）
MAP007 = {'英语语言文学': '050201', '日语语言文学': '050205', '阿拉伯语语言文学': '050208',
          '外国语言学及应用语言学': '050211', '英语笔译': '055101', '英语口译': '055102',
          '学科教学（英语）': '045108'}
MAP019 = {'植物保护': '090400', '资源利用与植物保护': '095132'}
MAP021 = [('畜牧学', '090500', '畜牧学'), ('畜牧', '095133', '畜牧'), ('草学', '090900', '草学'),
          ('水产', '090800', '水产'), ('农艺与种业', '095131', '农艺与种业'),
          ('渔业发展', '095134', '渔业发展')]
MAP023 = {'学科教学（生物）': '045107', '生物学': '071000', '生物技术与工程': '086001'}


def lines_of(path):
    doc = pymupdf.open(path)
    return [l.strip() for p in doc for l in p.get_text().splitlines() if l.strip()]


def norm_major(s):
    return re.sub(r'\s+', '', s or '').replace('(', '（').replace(')', '）')


# ---------------- 拟录取端 ----------------
def parse_luqu():
    lines = lines_of(os.path.join(RAW, '拟录取名单_不含推免.pdf'))
    rows, college_map, modes_map, major_set = [], {}, {}, set()
    sticky = 0
    for i, l in enumerate(lines):
        if CAND.match(l) and i >= 3:
            cc, cn, name, cand = lines[i-3], lines[i-2], lines[i-1], l
            code, major, mode = lines[i+1], lines[i+2], lines[i+3]
        else:
            m = CAND_S.search(l)
            if not m or i < 2:
                continue
            # 姓名+编号粘连行: 院系代码 院系名称 [姓名+编号] 专业代码 ...
            sticky += 1
            cc, cn, name, cand = lines[i-2], lines[i-1], l[:m.start()], m.group(1)
            code, major, mode = lines[i+1], lines[i+2], lines[i+3]
        if mode not in MODES:  # 专业名与学习方式粘连的修复
            if major.endswith('非全日制'):
                major, mode = major[:-4], '非全日制'
            elif major.endswith('全日制'):
                major, mode = major[:-3], '全日制'
            else:
                mode = ''
        college_map[cc] = cn
        major = norm_major(major)
        modes_map.setdefault((cc, code), set()).add(mode)
        major_set.add((cc, code, major))
        rows.append({'college': cn, 'code': code, 'major': major, 'direction': mode,
                     'cand': cand, 'name': name, 'kind': '拟录取', 'note': ''})
    return rows, college_map, modes_map, major_set, sticky


# ---------------- 复试端逐件解析 ----------------
def _row(cc, cmap, code, major, mode, cand, name=''):
    return {'college': cmap.get(cc, cc), 'code': code, 'major': norm_major(major),
            'direction': mode, 'cand': cand, 'name': name, 'kind': '复试', 'note': ''}


MAJ003 = sorted({'马克思主义基本原理', '马克思主义发展史', '马克思主义中国化研究',
                 '中国近现代史基本问题研究', '思想政治教育', '党的建设', '学科教学（思政）'},
                key=len, reverse=True)


def p003(lines, cc, cmap):  # 名单: 序号 [代码+专业名(可跨1-2行,可粘序号/姓名)] 姓名 编号
    # 拟录取端 0305xx 方向归并为 030500 马克思主义理论 → 重映射
    out, mode = [], '全日制'
    for i, l in enumerate(lines):
        if '非全日制硕士研究生拟复试' in l:
            mode = '非全日制'
        elif '全日制硕士研究生拟复试' in l and '非' not in l:
            mode = '全日制'
        if not CAND.match(l):
            continue
        code, major = '', ''
        for k in (1, 2, 3, 4):
            if i - k < 0 or CAND.match(lines[i-k]):
                break
            m = re.search(r'(\d{6})\s*(.*)', lines[i-k])
            if m:
                code = m.group(1)
                tail = re.sub(r'\s+', '', m.group(2) + ''.join(lines[i-k+1:i]))
                major = next((mj for mj in MAJ003 if tail.startswith(mj)), tail)
                break
        if not code:
            continue
        if code.startswith('0305'):
            code, major = '030500', '马克思主义理论'
        out.append(_row(cc, cmap, code, major, mode, l, lines[i-1]))
    return out


def p004(lines, cc, cmap):  # 序号 代码 专业 学习方式 方向代码 方向名 编号 姓名
    return [_row(cc, cmap, lines[i-5], lines[i-4], lines[i-3], l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i-5])]


def p005(lines, cc, cmap):  # 序号 代码 专业 编号 姓名 学习方式
    return [_row(cc, cmap, lines[i-2], lines[i-1], lines[i+2], l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i-2])]


def p006(lines, cc, cmap):  # 代码 专业名 编号 姓名
    return [_row(cc, cmap, lines[i-2], lines[i-1], '', l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i-2])]


def p007(lines, cc, cmap):  # 序号 学习方式 学科名(可跨行) 编号 姓名
    out = []
    for i, l in enumerate(lines):
        if not CAND.match(l):
            continue
        j = i - 1
        while j >= 0 and lines[j] not in MODES:
            j -= 1
        if j < 0:
            continue
        major = norm_major(''.join(lines[j+1:i]))
        code = MAP007.get(major, '')
        out.append(_row(cc, cmap, code, major, lines[j], l, lines[i+1]))
    return out


def p010(lines, cc, cmap):  # 报考专业(代码粘连,可跨行) 学习方式 面试序号 编号 姓名
    out = []
    for i, l in enumerate(lines):
        if not CAND.match(l):
            continue
        j, parts = i - 3, []
        while j >= 0 and not re.match(r'^\d{6}', lines[j]):
            parts.append(lines[j]); j -= 1
        text = (lines[j] if j >= 0 else '') + ''.join(reversed(parts))
        m = re.match(r'(\d{6})(.*)', text)
        out.append(_row(cc, cmap, m.group(1), m.group(2), lines[i-2], l, lines[i+1]))
    return out


def p011(lines, cc, cmap):  # 序号 编号 代码 专业 姓名 学习方式
    return [_row(cc, cmap, lines[i+1], lines[i+2], lines[i+4], l, lines[i+3])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i+1])]


def p012(lines, cc, cmap):  # 姓名 编号 代码 专业 学习方式
    return [_row(cc, cmap, lines[i+1], lines[i+2], lines[i+3], l, lines[i-1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i+1])]


def p013(lines, cc, cmap):  # 编号 姓名 代码 专业
    return [_row(cc, cmap, lines[i+2], lines[i+3], '', l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i+2])]


def p014(lines, cc, cmap):  # 序号 代码 专业 编号 姓名 学习方式(1/2)
    return [_row(cc, cmap, lines[i-2], lines[i-1],
                 '全日制' if lines[i+2] == '1' else '非全日制', l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i-2])
            and lines[i+2] in ('1', '2')]


def p015(lines, cc, cmap):  # 序号 编号 姓名 学习方式 代码 专业
    return [_row(cc, cmap, lines[i+3], lines[i+4], lines[i+2], l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i+3] or '')]


def p016(lines, cc, cmap):  # 序号 代码 专业 编号 姓名（无学习方式列）
    return [_row(cc, cmap, lines[i-2], lines[i-1], '', l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i-2])]


SEC018 = re.compile(r'（(\d{6}|\d{4}[A-Z]\d)\s*([^_（）]+?)(?:_(全日制|非全日制))?）')


def p018(lines, cc, cmap):  # 分节标题含代码+专业+学习方式; 行: 序号 编号 姓名
    out, cur = [], ('', '', '')
    for i, l in enumerate(lines):
        m = SEC018.search(l)
        if m and '综合成绩' in l:
            cur = (m.group(1), m.group(2), m.group(3) or '')
        elif CAND.match(l) and cur[0]:
            out.append(_row(cc, cmap, cur[0], cur[1], cur[2], l,
                            lines[i+1] if i + 1 < len(lines) else ''))
    return out


def p019(lines, cc, cmap):  # 序号 编号 姓名 专业名 学习方式
    out = []
    for i, l in enumerate(lines):
        if CAND.match(l):
            major = norm_major(lines[i+2])
            out.append(_row(cc, cmap, MAP019.get(major, ''), major, lines[i+3], l, lines[i+1]))
    return out


SEC020 = re.compile(r'^(\d{6})(.+)（(全日制|非全日制)一志愿）')


def p020(lines, cc, cmap):  # 分节标题 '086200风景园林（全日制一志愿）'; 行: 序号 编号 姓名
    out, cur = [], ('', '', '')
    for i, l in enumerate(lines):
        m = SEC020.match(l)
        if m:
            cur = (m.group(1), m.group(2), m.group(3))
        elif CAND.match(l) and cur[0]:
            out.append(_row(cc, cmap, cur[0], cur[1], cur[2], l,
                            lines[i+1] if i + 1 < len(lines) else ''))
    return out


def p021(lines, cc, cmap):  # 序号 编号 姓名 报考专业(含方向) 成绩… 学习方式(位置不定)
    out = []
    for i, l in enumerate(lines):
        if not CAND.match(l):
            continue
        win = lines[i+2:i+13]
        major = next((w for w in win if any(k in w for k, _, _ in MAP021)), '')
        mode = next((w for w in win if w in MODES), '')
        code, mname = '', major
        for k, c, mn in MAP021:
            if k in major:
                code, mname = c, mn
                break
        out.append(_row(cc, cmap, code, mname, mode, l, lines[i+1]))
    return out


def p023(lines, cc, cmap):  # 编号 姓名 专业名 学习方式
    out = []
    for i, l in enumerate(lines):
        if CAND.match(l):
            major = norm_major(lines[i+2])
            out.append(_row(cc, cmap, MAP023.get(major, ''), major, lines[i+3], l, lines[i+1]))
    return out


def p024(lines, cc, cmap):  # 序号 代码 专业 方向代码 方向名(跨行且与学习方式1/2粘连) 编号 姓名
    out = []
    for i, l in enumerate(lines):
        if not CAND.match(l):
            continue
        j, cm = i - 1, None
        while j >= 0:
            cm = re.search(r'\b(\d{6})$', lines[j])  # 代码行可能与前序号粘连('100 105101')
            if cm:
                break
            j -= 1
        if j < 0 or i - j > 11:
            continue
        major = re.sub(r'\d{2}$', '', lines[j+1])  # 专业名可能粘连方向代码(2位)
        tail = lines[i-1]
        mode = '非全日制' if tail.endswith('2') else '全日制'
        out.append(_row(cc, cmap, cm.group(1), major, mode, l,
                        lines[i+1] if i + 1 < len(lines) else ''))
    return out


def p025(lines, cc, cmap):  # [专业类别] 代码 专业 编号 姓名（无学习方式列）
    return [_row(cc, cmap, lines[i-2], lines[i-1], '', l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i-2])]


def p028(lines, cc, cmap):  # 序号 编号 姓名 学习方式 代码 专业
    return [_row(cc, cmap, lines[i+3], lines[i+4], lines[i+2], l, lines[i+1])
            for i, l in enumerate(lines) if CAND.match(l) and CODE6.match(lines[i+3] or '')]


FUSHI_FILES = [
    ('003_马克思主义学院_复试名单.pdf', '003', p003),
    ('004_法学院_一志愿成绩.pdf', '004', p004),
    ('005_教育学院_一志愿成绩.pdf', '005', p005),
    ('006_新闻与传媒学院_复试名单.pdf', '006', p006),
    ('007_外国语学院_一志愿成绩.pdf', '007', p007),
    ('010_化学与材料学院_一志愿成绩.pdf', '010', p010),
    ('011_体育学院_一志愿成绩.pdf', '011', p011),
    ('012_机械工程学院_一志愿成绩.pdf', '012', p012),
    ('013_信息与人工智能学院_一志愿成绩.pdf', '013', p013),
    ('014_土木与交通学院_一志愿成绩.pdf', '014', p014),
    ('015_水利科学与工程学院_一志愿成绩.pdf', '015', p015),
    ('016_电气与能源动力工程学院_一志愿成绩.pdf', '016', p016),
    ('018_农学院_一志愿综合成绩.pdf', '018', p018),
    ('019_植物保护学院_一志愿成绩.pdf', '019', p019),
    ('020_园艺园林学院_一志愿成绩.pdf', '020', p020),
    ('021_动物科学与技术学院_一志愿成绩.pdf', '021', p021),
    ('023_生物科学与技术学院_一志愿成绩.pdf', '023', p023),
    ('024_医学部_一志愿成绩_第二批.pdf', '024', p024),
    ('025_商学院_一志愿成绩.pdf', '025', p025),
    ('028_音乐学院_一志愿成绩.pdf', '028', p028),
]

MISSING = ('001文学院/002社会发展学院/008数学学院(仅查获2021旧件已剔除)/009物理科学与技术学院/'
           '017环境科学与工程学院/022兽医学院/024医学部第一批(仅有第二批临床)/026旅游烹饪学院/'
           '027食品科学与工程学院/029美术与设计学院/030碳中和技术研究院:'
           '复试端附件被瑞数WAF拦截(download.jsp)且搜索引擎无__local直链或未公开')


def main():
    luqu, cmap, modes_map, major_set, sticky = parse_luqu()
    print(f'拟录取 {len(luqu)} (粘连行{sticky})')

    fushi, problems = [], []
    per_file = {}
    for fname, cc, fn in FUSHI_FILES:
        rows = fn(lines_of(os.path.join(RAW, fname)), cc, cmap)
        per_file[fname] = len(rows)
        fushi += rows
    print('复试', len(fushi), per_file)

    # 方向回填：缺失时按拟录取端 (院系,专业代码) 唯一学习方式回填，多值默认全日制
    n_fill = 0
    for r in fushi:
        if r['direction'] not in MODES:
            ms = {m for m in modes_map.get((r['college'] and
                  [k for k, v in cmap.items() if v == r['college']][0], r['code']), set()) if m}
            r['direction'] = ms.pop() if len(ms) == 1 else '全日制'
            n_fill += 1
    # 校验：复试端 (院系代码, 专业代码, 专业名) 是否都在拟录取端出现
    cc_by_name = {v: k for k, v in cmap.items()}
    # 模糊修复：同院系同代码下专业名互为前缀时采用拟录取端写法(如 精神病与精神卫生→…学)
    for r in fushi:
        cc = cc_by_name.get(r['college'], '')
        if (cc, r['code'], r['major']) not in major_set:
            cands = [mj for (c2, cd, mj) in major_set
                     if c2 == cc and cd == r['code'] and (mj.startswith(r['major']) or r['major'].startswith(mj))]
            if len(cands) == 1:
                r['major'] = cands[0]
    unmatched = {}
    for r in fushi:
        key = (cc_by_name.get(r['college'], ''), r['code'], r['major'])
        if key not in major_set:
            k2 = '|'.join(key)
            unmatched[k2] = unmatched.get(k2, 0) + 1
    if unmatched:
        problems.append(f'复试端专业未匹配拟录取端: {unmatched}')
        print('UNMATCHED:', unmatched)
    print(f'方向回填 {n_fill} 行')

    agg = aggregate(fushi + luqu, CODE)
    probs2, report = verify(agg, SCHOOL)
    problems += probs2
    for ln in report:
        print(ln)
    scope_extra = ('复试端=20个学院一志愿复试名单/成绩公示件(含未参加/放弃/不合格行);'
                   '录取端=校级拟录取名单(不含推免,4543人),调剂按考生编号前5位!=11117剔除;'
                   '003马院为名单件(标题注明全日制);缺学习方式列的件按拟录取端同专业唯一学习方式回填;'
                   f'缺失单位: {MISSING}')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': 'yjsc.yzu.edu.cn',
        'label': '扬州大学2026年拟录取名单(不含推免)+各学院一志愿复试名单/成绩公示',
        'article_url': 'https://yjsc.yzu.edu.cn/info/1041/4734.htm',
        'title': '扬州大学2026年硕士研究生拟录取名单公示(不含推免)及各学院复试公示',
        'file': '复录比管线/原始件/扬州大学/',
    }, MIG_NO, scope_extra=scope_extra)
    out_json(SCHOOL, {'stats': {'复试': len(fushi), '拟录取': len(luqu), 'per_file': per_file,
                                'dir_fill': n_fill, 'unmatched': unmatched},
                      'problems': problems, 'report': report, 'mig': MIG_NO, 'rows': n})
    log_source(SCHOOL, [
        'https://yjsc.yzu.edu.cn/info/1041/4734.htm | 校级拟录取名单(不含推免)+学院索引 | 2026-05',
        f'复试{len(fushi)}/拟录取{len(luqu)}; mig {MIG_NO:04d} -> {n} rows; 缺失: {MISSING}'])
    print('migration:', path, 'rows:', n)
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
