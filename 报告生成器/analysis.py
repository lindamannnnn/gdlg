# -*- coding: utf-8 -*-
"""
L2 分析引擎（纯规则，零 AI，结果可复算）
输入：L1 JSON + 学生信息卡；输出：L2 分析 JSON（out/L2_analysis.json）
铁律（2026-12-12 复核修正版）：
  差值 = 预估分 - 近3年均线；≥+10 保 / -10~+10 稳 / -25~-10 冲 / <-25 不入池
  池构造：稳+保 ≥ 2/3，按学生水平居中取样，严禁按分数线排行从高到低取
"""
import json, os, sqlite3, sys
from datetime import date
import examstruct

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, '..', '数据')
OUT = os.path.join(BASE, 'out')

POOL_SIZE = 18
BAND_TARGET = {'冲': 4, '稳': 7, '保': 7}     # 稳+保 = 14 ≥ 18*2/3


def band_of(diff):
    if diff >= 10: return '保'
    if diff >= -10: return '稳'
    if diff >= -25: return '冲'
    return None


def _pin_target(chosen, pool, est, target_school):
    """目标院校置顶入池：命中校名（双向包含）→ 已入选则打标，未入选则补录并标 pinned"""
    ts = (target_school or '').strip()
    if not ts:
        return chosen
    hits = [p for p in pool if p.get('school') == ts]
    if not hits:
        hits = [p for p in pool
                if p.get('school') and (ts in p['school'] or p['school'] in ts)]
    if not hits:
        return chosen
    h = hits[0]
    for p in chosen:
        if p['dwdm'] == h['dwdm']:
            p['pinned'] = True
            break
    else:
        p2 = dict(h)
        if p2.get('avg_line'):
            d = round(est - p2['avg_line'], 1)
        else:
            d = 0.0
        p2['diff'] = d
        p2['safety'] = round(est - float(p2['lines'].get('2026', p2.get('avg_line') or est)), 1)
        b = band_of(d) if p2.get('avg_line') else None
        if not b:  # 差值越界时钳制到最近档，保证必展示
            b = '保' if d >= 0 else '冲'
        p2['band'] = b
        p2['pinned'] = True
        chosen.append(p2)
    chosen.sort(key=lambda p: 0 if p.get('pinned') else 1)  # 稳定排序，置顶校浮顶
    return chosen


def build_pool(pool, est, region_pref_prov='广东', target_school='', region_ab='不限'):
    """冲稳保分档 + 居中取样；贴国家线的待核实校隔离展示，禁入三档；
    region_ab 为 A区/B区 时只保留对应区院校（目标院校置顶不受此过滤）"""
    pool_ab = [p for p in pool if p.get('region_ab') == region_ab] \
        if region_ab in ('A区', 'B区') else pool
    elig, unverified = [], []
    for p in pool_ab:
        if not p['avg_line']:
            continue
        if not p['seats_2027']:
            continue  # 2027 无招生计划数，不推荐
        d = round(est - p['avg_line'], 1)
        p2 = dict(p); p2['diff'] = d
        p2['safety'] = round(est - float(p['lines'].get('2026', p['avg_line'])), 1)
        if p.get('line_suspect'):
            unverified.append(p2)       # 待核实组：线与国家线一致，真假未定
            continue
        b = band_of(d)
        if not b:
            continue
        p2['band'] = b
        elig.append(p2)
    # 待核实组只保留分数意义相关的（|差值|≤30），广东优先、离学生水平近优先
    unverified = [p for p in unverified if abs(p['diff']) <= 30]
    unverified.sort(key=lambda p: (p['prov'] != region_pref_prov, abs(p['diff'])))
    chosen = []
    for band, target in BAND_TARGET.items():
        cands = [p for p in elig if p['band'] == band]
        # 广东优先，其余按差值绝对值居中（离学生水平越近越优先）
        cands.sort(key=lambda p: (p['prov'] != region_pref_prov, abs(p['diff'])))
        chosen.extend(cands[:target])
    # 不足 18 时从邻近档补
    if len(chosen) < POOL_SIZE:
        picked = {p['dwdm'] for p in chosen}
        rest = [p for p in elig if p['dwdm'] not in picked]
        rest.sort(key=lambda p: (p['prov'] != region_pref_prov, abs(p['diff'])))
        chosen.extend(rest[:POOL_SIZE - len(chosen)])
    # 目标院校置顶入池（在统计前；用未过滤的全量池，用户指定校不受 A/B 区过滤影响）
    chosen = _pin_target(chosen, pool, est, target_school)
    # 统计
    n = {'冲': 0, '稳': 0, '保': 0}
    for p in chosen:
        n[p['band']] += 1
    band_avg = {}
    for b in n:
        xs = [p['avg_line'] for p in chosen if p['band'] == b]
        band_avg[b] = round(sum(xs) / len(xs), 1) if xs else None
    return chosen, n, band_avg, len(elig), unverified


def positioning(student, national26):
    """定位评级：本科层次 × 专业匹配 × 目标难度"""
    ug = student['ug_school']
    qg = sqlite3.connect(f"file:{DATA}/qing.sqlite?mode=ro", uri=True)
    r = qg.execute(
        "SELECT is_985, is_211, is_doublfirst, has_tuimian FROM schools WHERE school_name=?",
        (ug,)).fetchone()
    qg.close()
    lvl = '双非'
    if r:
        if r[0] == '1': lvl = '985'
        elif r[1] == '1': lvl = '211'
        elif r[2] == '1': lvl = '双一流'
    tuimian = bool(r and r[3] == '1')
    match = '对口' if student['ug_major'].replace('学', '') in student['target_name'] else '跨考'
    over_national = student['est_total'] - national26
    if over_national >= 30: difficulty = '稳健'
    elif over_national >= 15: difficulty = '中规中矩'
    else: difficulty = '偏紧'
    return {'ug_level': lvl, 'major_match': match, 'over_national': over_national,
            'difficulty': difficulty, 'has_tuimian': tuimian}


def timeline(period_months, subj_names=None):
    """以 2028 级入学为锚（初试 2027 年 12 月下旬）。
    备考节奏按该专业真实科目组合生成，不写死管综。"""
    anchor = [
        ('2027-12-25', '初试（2028 级全国统考，12 月第四个周末）'),
        ('2028-02-24', '初试成绩公布（各省 2 月下旬）'),
        ('2028-03-15', '国家线公布（3 月中旬）'),
        ('2028-03-20', '34 所自划线校线密集公布'),
        ('2028-03-25', '各校复试启动（3 月下旬-4 月）'),
        ('2028-04-08', '调剂系统开放（4 月上旬）'),
        ('2028-06-15', '录取通知书发放'),
        ('2028-09-01', '入学报到'),
    ]
    subj_names = subj_names or []
    biz = '、'.join(subj_names[2:]) if len(subj_names) > 2 else '、'.join(subj_names[:1]) or '业务课'
    lang = subj_names[1] if len(subj_names) > 1 else '外国语'
    if period_months <= 2:
        prep = [('第 1-2 周', f'真题套卷隔日一练（{biz}），写作/主观题模板定型'),
                ('第 3-4 周', '高频错题回顾 + 全真模考 3 次，调整作息对齐考试时间')]
    else:
        prep = [('2027-01 ~ 2027-03', f'基础期：{biz}一轮、{lang}词汇+长难句'),
                ('2027-04 ~ 2027-06', f'强化期：{biz}题型归类、{lang}阅读真题一轮'),
                ('2027-07 ~ 2027-09', '真题期：近 10 年真题两轮，主观题框架搭建'),
                ('2027-10 ~ 2027-11', '模考期：每周全真模考，查漏补缺'),
                ('2027-12', '冲刺期：错题回顾 + 主观题素材 + 考场节奏')]
    return {'anchor': anchor, 'prep': prep, 'exam_year': 2028, 'exam_label': '2027 年 12 月下旬'}


def main():
    bundle = json.load(open(f'{OUT}/L1_dashboard.json', encoding='utf-8'))
    pool = json.load(open(f'{OUT}/L1_pool.json', encoding='utf-8'))
    student = bundle['student']; dash = bundle['dashboard']
    est = student['est_total']
    n26 = dash['national_trend'][-1]  # 最近一年国家线（个别门类数据滞后，年份以实际为准）

    # 地区偏好提取（信息卡自由文本里的省份名），居中取样时优先
    provs = ['北京', '天津', '河北', '山西', '内蒙古', '辽宁', '吉林', '黑龙江', '上海',
             '江苏', '浙江', '安徽', '福建', '江西', '山东', '河南', '湖北', '湖南',
             '广东', '广西', '海南', '重庆', '四川', '贵州', '云南', '西藏', '陕西',
             '甘肃', '青海', '宁夏', '新疆']
    pref = next((p for p in provs if p in (student.get('region_pref') or '')), '')
    chosen, band_n, band_avg, elig_n, unverified = build_pool(
        pool, est, region_pref_prov=pref or '广东',
        target_school=student.get('target_school') or '',
        region_ab=student.get('region_ab') or '不限')

    # 单科跛脚检测（全专业通用）：科目与满分来自 L1 考试结构，
    # 国家线单科线只有两档——满分=100 科目看 a_100，满分>100 科目看 a_150
    est_map = {x['name']: x.get('est') for x in student.get('est_subjects', [])}
    # 旧信息卡（est_eng/est_gz）兼容
    if not est_map and 'est_eng' in student:
        for x in dash['exam_struct']['subjects']:
            x2 = dict(x)
            x2['est'] = student['est_gz'] if x['full'] == 200 else student['est_eng']
            est_map[x['name']] = x2['est']
    items = []
    for x in dash['exam_struct']['subjects']:
        line = n26['a_100'] if x['full'] == 100 else n26['a_150']
        e = est_map.get(x['name'])
        items.append({'name': x['name'], 'full': x['full'], 'est': e,
                      'line': line, 'pass': (None if e is None else e >= line)})
    single = {'items': items,
              'msg': '；'.join('%s 预估 %s vs 线 %s（%s）' % (
                  it['name'], it['est'] if it['est'] is not None else '未填',
                  it['line'], '未填' if it['pass'] is None else (
                      '过线' if it['pass'] else '贴线风险')) for it in items)}
    # 报录比（数据稀缺，有就附上）
    qg = sqlite3.connect(f"file:{DATA}/qing.sqlite?mode=ro", uri=True)
    bl = {r[0]: {'year': r[1], 'ratio': r[2], 'apply': r[3], 'admit': r[4], 'url': r[5]}
          for r in qg.execute(
              "SELECT school, ky_year, ratio, apply_cnt, admit_total, article_url"
              " FROM baolu_ratio WHERE code=? AND ratio!=''", (student['target_code'],))}
    qg.close()
    for p in chosen:
        p['baolu'] = bl.get(p['school'])

    # 学硕/专硕倾向校验：与所选专业学位类型不符时给提示（同一代码下类型固定，无法筛选）
    deg_note = ''
    dp = student.get('deg_pref') or '不限'
    if dp in ('学硕', '专硕'):
        _nat = json.load(open(f'{DATA}/国家线.json', encoding='utf-8'))
        actual = '专硕' if examstruct.is_zs(_nat, student['target_code']) else '学硕'
        if dp != actual:
            deg_note = (f"你倾向{dp}，但所选专业 {student['target_code']} "
                        f"{student.get('target_name', '')} 为{actual}；"
                        f"同一专业代码下学位类型固定，倾向未参与筛选。")

    out = {
        'student': student, 'dashboard': dash,
        'pool': chosen, 'band_count': band_n, 'band_avg': band_avg,
        'elig_count': elig_n,
        'unverified': unverified[:6],
        'unverified_total': len(unverified),
        'reachable': sum(1 for p in chosen if p['diff'] >= 0),
        'deg_note': deg_note,
        'region_ab': student.get('region_ab') or '不限',
        'positioning': positioning(student, n26['a']),
        'single_check': single,
        'timeline': timeline(student['period_months'], dash.get('exam_subjects')),
        'score_target': {  # 留安全垫的目标：总分 +5，各科等比上浮（不超满分）
            'total': est + 5,
            'subjects': {it['name']: (min(it['full'], it['est'] + 5) if it['est'] is not None else it['line'])
                         for it in items}},
    }
    json.dump(out, open(f'{OUT}/L2_analysis.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)

    print(f"入池 {len(chosen)} 校（可参与分档的候选 {elig_n} 校，待核实隔离 {len(unverified)} 校）")
    print(f"待核实组: {[(p['school'], p['avg_line']) for p in unverified[:6]]}")
    print(f"分档: {band_n} | 各档均线: {band_avg}")
    print(f"预估 {est} 可达（差值≥0）: {out['reachable']}/{len(chosen)}")
    print(f"定位: {out['positioning']}")
    print('单科: ' + ' | '.join('%s %sv线%s' % (it['name'], it['est'], it['line']) for it in single['items']))
    print(f"有报录比: {sum(1 for p in chosen if p['baolu'])} 校")
    print('--- 池子明细 ---')
    for p in chosen:
        print(f"  [{p['band']}] {p['school']}({p['prov']}) 均线{p['avg_line']} 差值{p['diff']:+} "
              f"26线{p['lines'].get('2026','—')} 27招{p['seats_2027']} 评估{p['eval_rate'] or '—'} "
              f"报录比{p['baolu']['ratio'] if p['baolu'] else '—'}")


if __name__ == '__main__':
    main()
