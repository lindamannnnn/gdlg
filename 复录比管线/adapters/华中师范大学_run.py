# -*- coding: utf-8 -*-
"""华中师范大学(10511) 2026 复录比推算
路线 c：复试端=各学院2026复试名单PDF(28个,标题含"2026年硕士研究生招生复试名单")
       + 拟录取端=学校拟录取公示附件(28个学院PDF,公示页 gs.ccnu.edu.cn/info/1028/6263.htm,
         2026-05-06,不含推免)。按(单位代码,专业)配对。
配对：复试端专业串(序号后中文段,可能含方向) → 同单位拟录取专业名求最长包含匹配。
剔除：两端备注含「单独考试」的行(非统考)；少骨/士兵/立功军人等专项保留。
缺复试端单位：006公共管理/017音乐/026法学/037伍伦贡(上一agent被验证码拦截,
  本轮补抓未果:spa/law列表分页与附件均未暴露直链) → 相关组不出行,记problems。
文字流解析(pdf_text_lines+编号锚点),天然免疫跨页无表头。
"""
import sys, os, re, glob, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (pdf_text_lines, aggregate, verify, emit_migration,
                      out_json, log_source)

SCHOOL = '华中师范大学'
CODE = '10511'
MIG_NO = 262
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
CAND = re.compile(r'^1\d{14}$')
CODE6 = re.compile(r'\d{6}|\d{4,5}[A-Z]\d{1,2}', re.I)
URL_LQ = 'https://gs.ccnu.edu.cn/info/1028/6263.htm'
HDR_PAT = re.compile(r'华中师范大学|复试名单|序号|报考专业|考生编号|备注')


def parse_fushi():
    """复试名单: [序号][专业(可跨行)][方向][编号][姓名][5科成绩][备注?]"""
    out, stats = [], {}
    for path in sorted(glob.glob(os.path.join(RAW, '复试_*.pdf'))):
        fn = os.path.basename(path)
        m = re.match(r'复试_(\d{3})(.+?)(?:_一|_二)?\.pdf', fn)
        unit, uname = m.group(1), m.group(2)
        ls = [l for _, l in pdf_text_lines(path)]
        idx = [i for i, l in enumerate(ls) if CAND.fullmatch(l)]
        if not idx:
            # 体育学院(二): 立功军人免初试名单,无完整编号 → 按序号锚点计数
            n = 0
            for i, l in enumerate(ls):
                if re.fullmatch(r'\d{1,3}', l) and i + 1 < len(ls) \
                        and re.search(r'[\u4e00-\u9fff]', ls[i + 1]):
                    major = ls[i + 1].strip()
                    out.append({'college': unit, 'code': '', 'major': major,
                                'direction': '', 'cand': '', 'kind': '复试',
                                'note': f'免初试专项:{ls[i + 3] if i + 3 < len(ls) else ""}'})
                    n += 1
            stats[fn] = ('无编号名单', n)
            continue
        cnt = 0
        for k, i in enumerate(idx):
            # 专业串: 编号行向前收集中文行直至纯数字序号行
            frags = []
            j = i - 1
            while j >= 0 and not re.fullmatch(r'\d{1,4}', ls[j]):
                if not HDR_PAT.search(ls[j]):
                    frags.append(ls[j])
                j -= 1
            major_raw = ''.join(reversed(frags)).replace('不区分研究方向', '').strip('。')
            # 备注: 编号后第6行(姓名+5成绩)若为中文且非下一行标题 → 备注
            note = ''
            if i + 7 < len(ls) and re.search(r'[\u4e00-\u9fff]', ls[i + 7]) \
                    and not HDR_PAT.search(ls[i + 7]):
                note = ls[i + 7].strip('。')
            out.append({'college': unit, 'code': '', 'major': major_raw,
                        'direction': '', 'cand': ls[i], 'kind': '复试',
                        'note': note})
            cnt += 1
        stats[fn] = ('编号行', cnt)
    for fn, s in stats.items():
        print('  复试', fn, s)
    return out


def parse_luqu():
    """拟录取: [单位代码][单位名称(可跨行)][编号][姓名][专业代码][专业][方向][学习方式][类别][初试][复试][总成绩][备注?]"""
    out, stats = [], {}
    for path in sorted(glob.glob(os.path.join(RAW, '[0-9]*.pdf'))):
        fn = os.path.basename(path)
        m = re.match(r'(\d{3})\s*(.+?)\.pdf', fn)
        unit, uname = m.group(1), m.group(2)
        ls = [l for _, l in pdf_text_lines(path)]
        idx = [i for i, l in enumerate(ls) if CAND.fullmatch(l)]
        cnt = bad = 0
        for i in idx:
            code = major = ''
            # 编号后 2-4 行内找专业代码
            for j in range(i + 1, min(i + 5, len(ls))):
                if CODE6.fullmatch(ls[j]):
                    code = ls[j]
                    major = ls[j + 1] if j + 1 < len(ls) else ''
                    break
            if not code:
                bad += 1
                continue
            seg = ' '.join(ls[i:i + 13])
            note = '单独考试' if '单独考试' in seg else ''
            out.append({'college': unit, 'code': code, 'major': major.strip(),
                        'direction': '', 'cand': ls[i], 'kind': '拟录取',
                        'note': note, '_uname': uname})
            cnt += 1
        stats[fn] = (cnt, bad)
    for fn, s in stats.items():
        print('  拟录取', fn, s)
    return out


def main():
    fs = parse_fushi()
    lq = parse_luqu()
    print('复试原始行:', len(fs), '拟录取原始行:', len(lq))

    # 单位代码 → 显示名（取拟录取端文件名）
    uname = {}
    for r in lq:
        uname.setdefault(r['college'], r['_uname'])
    for r in fs + lq:
        r['college_name'] = uname.get(r['college'], r['college'])

    # 剔除单独考试
    fs1 = [r for r in fs if '单独考试' not in r['note']]
    lq1 = [r for r in lq if '单独考试' not in r['note']]
    print(f'剔除单独考试: 复试-{len(fs)-len(fs1)} 拟录取-{len(lq)-len(lq1)}')

    # 专业名配对：同单位内用拟录取专业名对复试专业串做最长包含匹配
    from collections import defaultdict
    adm_majors = defaultdict(set)
    for r in lq1:
        adm_majors[r['college']].add((r['code'], r['major']))
    unmatched = []
    for r in fs1:
        am = adm_majors.get(r['college'], set())
        # 优先级: 完全相等 > 拟录取专业名⊆复试串(取最长) > 复试串⊆拟录取专业名(取最长)
        exact = [(c, m) for c, m in am if m == r['major']]
        sub = [(c, m) for c, m in am if m and m in r['major'] and m != r['major']]
        sup = [(c, m) for c, m in am if m and r['major'] and r['major'] in m
               and not exact and not sub]
        cands = exact or sorted(sub, key=lambda x: -len(x[1])) \
                or sorted(sup, key=lambda x: -len(x[1]))
        if cands:
            r['code'], r['major'] = cands[0]
        else:
            unmatched.append((r['college'], r['major']))
            r['code'], r['major'] = '', r['major'] or '未知'
    from collections import Counter
    print('未匹配复试专业:', Counter(unmatched).most_common(15))

    # 未匹配的复试行无法定位专业代码 → 若该单位只有一个拟录取专业则归并,否则记problems并丢弃
    drop_fs = [r for r in fs1 if not r['code'] and len(adm_majors.get(r['college'], set())) != 1]
    for r in fs1:
        if not r['code'] and len(adm_majors.get(r['college'], set())) == 1:
            r['code'], r['major'] = next(iter(adm_majors[r['college']]))
    fs2 = [r for r in fs1 if r['code']]
    print(f'复试未匹配丢弃: {len(fs1)-len(fs2)} 行')

    rows = []
    for r in fs2 + lq1:
        rows.append({'college': r['college_name'], 'code': r['code'],
                     'major': r['major'], 'direction': '',
                     'cand': r['cand'], 'kind': r['kind'], 'note': r['note']})
    agg = aggregate(rows, CODE)
    problems, rep = verify(agg, SCHOOL)

    # 质量红线：复试<统考录取 的组剔除
    dropped = []
    for k in list(agg):
        a = agg[k]
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if 0 < a['fushi'] < tongkao:
            dropped.append((k, a['fushi'], a['luqu'], tongkao))
            del agg[k]
    for k, f, l, t in dropped:
        problems.append(f'复试({f})<统考录取({t})，组剔除: {k}')
    for u, nm in [('006', '公共管理学院'), ('017', '音乐学院'), ('026', '法学院'),
                  ('037', '伍伦贡联合研究院')]:
        problems.append(f'{nm}({u})复试名单缺失(gs主站验证码拦截/学院站附件无直链),'
                        '该单位拟录取组不出行')
    problems.append(f'复试专业名未匹配丢弃{len(fs1)-len(fs2)}行(详见聚合.json)')

    meta = {'site': 'gs.ccnu.edu.cn',
            'label': '华中师范大学2026年硕士研究生拟录取名单公示+各学院复试名单',
            'article_url': URL_LQ,
            'title': '华中师范大学2026年硕士研究生拟录取名单公示',
            'file': '原始件/华中师范大学/复试_*.pdf(28个学院);原始件/华中师范大学/0*.pdf(28个学院)'}
    scope_extra = ('复试端=各学院2026复试名单(一志愿,含少骨/士兵/立功军人专项,'
                   '剔除单独考试)；拟录取端=全校拟录取公示分学院附件(不含推免,'
                   '含少量调剂已按编号前5位剔除,剔除单独考试)；'
                   '全日制/非全日制合并统计；006/017/026/037单位复试名单缺失')
    path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG_NO, scope_extra)
    out_json(SCHOOL, {'agg': {str(k): v for k, v in agg.items()},
                      'problems': problems, 'report': rep,
                      'unmatched_fs': [list(x) for x in unmatched],
                      'dropped': [list(map(str, d)) for d in dropped]}, '聚合.json')
    log_source(SCHOOL, [
        '拟录取名单公示 2026-05-06: ' + URL_LQ + ' (28个学院PDF附件,标题与本地文件一致)',
        '复试名单: 各学院子站2026年硕士研究生招生复试名单PDF(28个,标题均含2026年字样)',
        '缺: 006公共管理/017音乐/026法学/037伍伦贡 复试名单(spa/law学院站有公示但附件无直链,gs主站验证码拦截)',
    ])
    print('\n'.join(rep))
    print(f'剔除组: {len(dropped)}')
    print('problems:'); [print(' -', p) for p in problems]
    print('migration:', path, '行数:', n)


if __name__ == '__main__':
    main()
