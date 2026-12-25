# -*- coding: utf-8 -*-
"""
L1 取数引擎（纯 SQL，零 AI）
输入：学生信息卡 dict；输出：结构化中间 JSON（out/L1_*.json）
所有数字可追溯：每校数据附来源表。
"""
import json, os, re, sqlite3, sys
from collections import defaultdict

sys.stdout.reconfigure(encoding='utf-8')
BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)
from examstruct import exam_structure, national_cat, trend_of, is_zs

DATA = os.path.join(BASE, '..', '数据')
OUT = os.path.join(BASE, 'out')

ZYDM = '125300'          # 会计专硕
EVAL_CODE = '1253'       # 学科评估类别代码（专硕 degree_type=1）

# 近年更名高校：fenshu 历史数据记在旧名下
OLD_NAMES = {
    "赤峰大学": "赤峰学院", "皖南医科大学": "皖南医学院", "河南医药大学": "新乡医学院",
    "桂林医科大学": "桂林医学院", "山东医药大学": "潍坊医学院", "吉林化工大学": "吉林化工学院",
    "西藏农牧大学": "西藏农牧学院", "榆林大学": "榆林学院", "闽江大学": "闽江学院",
    "湖州师范大学": "湖州师范学院", "湖南理工大学": "湖南理工学院", "天水师范大学": "天水师范学院",
    "绍兴大学": "绍兴文理学院", "重庆三峡科技大学": "重庆三峡学院",
    "淮安大学": "淮阴工学院", "江西水利电力大学": "南昌工程学院", "安徽科技工程大学": "安徽科技学院",
}


def group_seats(rows):
    """(nzsrsstr, nzsrs) 列表 → 专业级人数：专业级取众数/研究方向级求和/nzsrs 兜底"""
    prof = [int(m.group(1)) for s, _ in rows if s for m in [re.search(r'专业：(\d+)', s)] if m]
    if prof:
        return max(set(prof), key=prof.count)
    dire = [int(m.group(1)) for s, _ in rows if s for m in [re.search(r'研究方向：(\d+)', s)] if m]
    if dire:
        return sum(dire)
    nums = [n for _, n in rows if n]
    return max(nums) if nums else 0


class L1:
    def __init__(self):
        self.yzw = sqlite3.connect(f"file:{DATA}/yzw.sqlite?mode=ro", uri=True)
        self.yzw.row_factory = sqlite3.Row
        self.fs = sqlite3.connect(f"file:{DATA}/fenshu.sqlite?mode=ro", uri=True)
        self.fs.row_factory = sqlite3.Row
        self.ky = sqlite3.connect(f"file:{DATA}/ky2026.sqlite?mode=ro", uri=True)
        self.ky.row_factory = sqlite3.Row
        self.qg = sqlite3.connect(f"file:{DATA}/qing.sqlite?mode=ro", uri=True)
        self.qg.row_factory = sqlite3.Row
        self.national = json.load(open(f'{DATA}/国家线.json', encoding='utf-8'))

    # ---------- 仪表盘 ----------
    def dashboard(self):
        d = {}
        d['school_count'] = self.yzw.execute(
            "SELECT COUNT(DISTINCT dwdm) FROM plans WHERE zydm=?", (ZYDM,)).fetchone()[0]
        # 2027 拟招总数（专业级口径）
        groups = defaultdict(list)
        for dwdm, yxsdm, xxfs, sstr, n in self.yzw.execute(
                "SELECT dwdm, yxsdm, xxfs, nzsrsstr, nzsrs FROM plans WHERE zydm=?", (ZYDM,)):
            groups[(dwdm, yxsdm, xxfs)].append((sstr, n))
        d['seats_total'] = sum(group_seats(v) for v in groups.values())
        d['plan_rows'] = self.yzw.execute(
            "SELECT COUNT(*) FROM plans WHERE zydm=?", (ZYDM,)).fetchone()[0]
        # 国家线趋势（按专业代码映射类别：专硕 4 位 / 学硕门类，全专业通用）
        cat = national_cat(self.national, ZYDM)
        d['national_trend'] = trend_of(cat)
        # 2027 拟招 TOP5（全校合计）
        per_school = defaultdict(int); names = {}
        for (dwdm, yxsdm, xxfs), rows in groups.items():
            n = group_seats(rows)
            per_school[dwdm] += n
        for dwdm, n in per_school.items():
            names[dwdm] = self.yzw.execute(
                "SELECT MAX(dwmc) FROM plans WHERE dwdm=?", (dwdm,)).fetchone()[0]
        d['top5'] = [{'school': names[k], 'seats': v}
                     for k, v in sorted(per_school.items(), key=lambda x: -x[1])[:5]]
        # 初试科目（出现频率最高的一组）
        freq = self.yzw.execute(
            "SELECT kskm, COUNT(*) n FROM plans WHERE zydm=? AND kskm!=''"
            " GROUP BY kskm ORDER BY n DESC LIMIT 1", (ZYDM,)).fetchone()
        subjects = []
        if freq:
            pos = {}
            for obj in json.loads(freq['kskm']):
                for key in ('km1Vo', 'km2Vo', 'km3Vo', 'km4Vo'):
                    km = obj.get(key) or {}
                    nm = km.get('kskmmc') or ''
                    if nm and nm not in ('无', '(-)无', '(--)无'):
                        pos.setdefault(key, [])
                        if nm not in pos[key]:
                            pos[key].append(nm)
            subjects = ['/'.join(pos[k]) for k in ('km1Vo', 'km2Vo', 'km3Vo', 'km4Vo') if pos.get(k)]
        d['exam_subjects'] = subjects
        # 考试结构（满分制/各科目满分），L2 单科检测与 L4 渲染共用
        d['exam_struct'] = exam_structure(ZYDM, subjects)
        return d

    # ---------- 候选池 ----------
    def pool(self):
        # 1) 2027 目录里招 125300 的全部学校
        groups = defaultdict(list); meta = {}
        for r in self.yzw.execute(
                "SELECT dwdm, MAX(dwmc) dwmc, MAX(szss) prov, yxsdm, xxfs, nzsrsstr, nzsrs,"
                " MAX(zhx) zhx, MAX(b985) b985, MAX(b211) b211, MAX(syl) syl"
                " FROM plans WHERE zydm=? GROUP BY dwdm, yxsdm, xxfs", (ZYDM,)):
            groups[(r['dwdm'], r['yxsdm'], r['xxfs'])].append((r['nzsrsstr'], r['nzsrs']))
            meta[r['dwdm']] = r
        schools = {}
        for (dwdm, yxsdm, xxfs), rows in groups.items():
            s = schools.setdefault(dwdm, {'seats_2027': 0, 'xxfs': set()})
            s['seats_2027'] += group_seats(rows)
            s['xxfs'].add('全日制' if xxfs == '1' else '非全日制')

        # 2) 历年校线：fenshu 2023-2025（同校多年多院取 MIN = 门槛线）
        lines = defaultdict(dict)
        for r in self.fs.execute(
                "SELECT year, school, MIN(total) t, COUNT(DISTINCT college) nc"
                " FROM lines WHERE code=? AND year IN (2023,2024,2025) GROUP BY year, school", (ZYDM,)):
            lines[r['school']][r['year']] = {'total': r['t'], 'colleges': r['nc']}
        # 更名映射：把旧名数据并到新名下
        for new, old in OLD_NAMES.items():
            if old in lines:
                for y, v in lines[old].items():
                    lines[new].setdefault(y, v)

        # 3) 2026 校线：ky2026
        for r in self.ky.execute(
                "SELECT school_name, MIN(total) t, COUNT(DISTINCT depart_name) nd"
                " FROM ky_scores_2026 WHERE code=? GROUP BY school_name", (ZYDM,)):
            lines[r['school_name']][2026] = {'total': r['t'], 'colleges': r['nd']}

        # 4) 三年招生趋势：ky_plan_detail.research_area_data（2025/2026/2027）
        trend = defaultdict(dict)
        for sid, rad in self.ky.execute(
                "SELECT p.school_id, d.research_area_data FROM ky_plans p"
                " JOIN ky_plan_detail d ON d.plan_id=p.plan_id WHERE p.special_code=?", (ZYDM,)):
            try:
                obj = json.loads(rad)
                for year in ('2025', '2026', '2027'):
                    nums = {x.get('recruit_number') or 0 for x in obj.get(year, [])}
                    if nums:
                        trend[sid][year] = trend[sid].get(year, 0) + max(nums)
            except Exception:
                pass
        sid2name = {r[0]: r[1] for r in self.qg.execute("SELECT school_id, school_name FROM school_info")}
        trend_by_name = {sid2name.get(sid, ''): v for sid, v in trend.items()}

        # 5) 学科评估（专硕 degree_type=1 / 学硕 degree_type=2）
        eval_by_dwdm = {}
        id2dwdm = {r['school_id']: (r['id_code'] or '')[-5:]
                   for r in self.qg.execute("SELECT school_id, id_code FROM schools WHERE id_code!=''")}
        for r in self.qg.execute(
                "SELECT school_id, rate FROM school_eval WHERE code=? AND degree_type=? AND rate!=''",
                (EVAL_CODE, 1 if is_zs(self.national, ZYDM) else 2)):
            d = id2dwdm.get(r['school_id'])
            if d:
                eval_by_dwdm[d] = r['rate']

        # 6) 学费（yzw school_fees，schId 在 yzw.schools 上）
        fee_by_dwdm = {}
        for r in self.yzw.execute(
                "SELECT DISTINCT s.dwdm, f.fee_text FROM schools s"
                " JOIN school_fees f ON f.schId=s.schId WHERE f.fee_text!=''"):
            fee_by_dwdm.setdefault(r['dwdm'], r['fee_text'])

        # 7) 汇总
        # 防线（2026-12-12）：数据源会把「执行国家线」回填成院线且无标记（华师 2023-2025
        # 被错录为国家线 197/201/194，真值 251/237/223）。凡记录线 == 当年国家线即记 suspect，
        # 全部年份都 suspect 的学校标 line_suspect=True，L2 分档时隔离为「待核实」组。
        nat = {int(y): v[0] for y, v in national_cat(self.national, ZYDM).items()}
        # G19 真值修正表（linefix.sqlite，第三方逐省核验）：真值年覆盖/补录，
        # 被修正的年份摘除 suspect 标记；均值只采信「非 suspect」年份。
        fix = defaultdict(dict)
        try:
            lf = sqlite3.connect(f"file:{DATA}/linefix.sqlite?mode=ro", uri=True)
            lf.row_factory = sqlite3.Row
            _rk = {'全日制': 0, '': 1, '非全日制': 2}
            for r in lf.execute("SELECT * FROM line_fix WHERE code IS NULL OR code = '125300'"):  # T1起line_fix多专业共存，MPAcc报告只取125300
                old = fix[r['school']].get(r['year'])
                # 同校同年多条时：全日制 > 主口径(空,G20公告) > 非全日制
                if old is None or _rk.get(r['xxfs'], 3) < _rk.get(old['xxfs'], 3):
                    fix[r['school']][r['year']] = dict(r)
            lf.close()
        except sqlite3.OperationalError:
            pass  # linefix 不存在时按无修正处理
        # 学校更名别名（2026-12-12）：line_fix 里是旧名，招生目录/池子用新名，
        # 不映射会导致核验记录挂不上（绍兴大学/湖南理工大学/淮安大学一度因此误判待核实）
        for new_name, old_name in {'绍兴大学': '绍兴文理学院',
                                   '湖南理工大学': '湖南理工学院',
                                   '淮安大学': '淮阴工学院'}.items():
            for y, rec in fix.get(old_name, {}).items():
                fix[new_name].setdefault(y, rec)
        pool = []
        for dwdm, s in schools.items():
            m = meta[dwdm]
            name = m['dwmc']
            ln = lines.get(name, {})
            tags = []
            if m['b985'] == '1': tags.append('985')
            if m['b211'] == '1': tags.append('211')
            if m['syl'] == '1': tags.append('双一流')
            if m['zhx'] == '1': tags.append('自划线')
            # G19 覆盖/补录
            g19info = {}
            fixed = set()
            for y, rec in fix.get(name, {}).items():
                if y in (2023, 2024, 2025, 2026):
                    ln[y] = {'total': rec['line_total'], 'colleges': None}
                    fixed.add(y)
                    g19info[str(y)] = {'admit_min': rec['admit_min'],
                                       'retest_cnt': rec['retest_cnt'],
                                       'admit_cnt': rec['admit_cnt']}
            years = [y for y in (2023, 2024, 2025, 2026) if y in ln]
            suspect_years = [y for y in years
                             if ln[y]['total'] == nat.get(y) and y not in fixed]
            good_years = [y for y in years if y not in suspect_years]
            base_years = good_years or years
            avg = round(sum(ln[y]['total'] for y in base_years) / len(base_years), 1) \
                if base_years else None
            line_suspect = bool(years) and not good_years
            fee = fee_by_dwdm.get(dwdm, '')
            mfee = re.findall(r'(\d+(?:\.\d+)?)\s*万?元/?(?:年|生)', fee)
            pool.append({
                'dwdm': dwdm, 'school': name, 'prov': m['prov'],
                'region_ab': 'B区' if m['prov'] in (
                    '内蒙古','广西','海南','贵州','云南','西藏','甘肃','青海','宁夏','新疆') else 'A区',
                'tags': tags, 'eval_rate': eval_by_dwdm.get(dwdm, ''),
                'seats_2027': s['seats_2027'],
                'xxfs': '、'.join(sorted(s['xxfs'])),
                'lines': {str(y): ln[y]['total'] for y in years},
                'avg_line': avg,
                'line_suspect': line_suspect,
                'suspect_years': suspect_years,
                'fixed_years': sorted(fixed),
                'g19': g19info,
                'trend': trend_by_name.get(name, {}),
                'fee_brief': ('、'.join(dict.fromkeys(mfee)) + ' 元/年') if mfee else '',
                'has_2026_line': '2026' in ln,
            })
        return pool


def main():
    student = {
        'name': '陈同学', 'grade': '大四',
        'ug_school': '广东财经大学', 'ug_major': '会计学',
        'target_code': '125300', 'target_name': '会计（专业学位）',
        'region_pref': '广东优先，全国可调剂',
        'profile': '英语四级 500+，数学基础一般，管综逻辑较强',
        'period_months': 12, 'est_total': 220, 'est_eng': 55, 'est_gz': 135,
    }
    l1 = L1()
    dash = l1.dashboard()
    pool = l1.pool()
    json.dump({'student': student, 'dashboard': dash},
              open(f'{OUT}/L1_dashboard.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(pool, open(f'{OUT}/L1_pool.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f"仪表盘: {dash['school_count']}校 / {dash['seats_total']}人 / 科目{dash['exam_subjects']}")
    print(f"TOP5: {[(t['school'], t['seats']) for t in dash['top5']]}")
    have_line = sum(1 for p in pool if p['avg_line'])
    print(f"候选池原始: {len(pool)} 校, 其中有历年线的 {have_line} 校")
    gd = [p for p in pool if p['prov'] == '广东']
    print(f"广东: {len(gd)} 校 → {[(p['school'], p['avg_line'], p['seats_2027']) for p in gd]}")


if __name__ == '__main__':
    main()
