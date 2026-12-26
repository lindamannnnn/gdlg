# -*- coding: utf-8 -*-
# -- db: qing（写入 数据/qing.sqlite 的 competition_score 表）
"""L3 竞争度代理分 · 全量 (code, school) 粒度

信号分层（与 任务分配.md #133 设计一致）：
  1. 线溢价（全量）：fenshu.lines 2023-2025 年 MIN(total) − 当年国家线，加权 0.5/0.3/0.2
     - 排除 len<=2 门类校线行（校基本线，非专业院线）
     - 排除 note 含「非全」行（非全低线会拖低溢价，V4-P0 案）
     - 国家线：code → 门类/线组（_nat_cat，与 AI代理.py 同口径）→ national(year, category, ab)
     - ab 分区：qing.schools.region_ab 优先，BZONE_A 四校强制 B 区，兜底 lines.ab
  2. 报录比/复录比真值（80+ 校）：qing.baolu_ratio 最新 ky_year，ratio 字段优先，
     空则 apply_cnt/admit_tongkao；只用已核实 data_kind（官方/官方名单推算/第三方转载已核对）
  3. 招生规模：fenshu.seats 2025 SUM（规模越大竞争相对越低，反向计分）
  4. 学校层级：qing.schools 985=1.0 / 211=0.8 / 双一流=0.65 / 其他=0.4

归一：专业（code）内分位归一 → 加权合成 0-100 分 → 分档。
缺失信号：该信号权重按比例分给其余可用信号（不报缺失，不硬填中性值）。

用法：
  python L3_竞争度代理分.py --code 125300     # 试点：只算会计专硕并打印明细
  python L3_竞争度代理分.py                    # 全量写库
"""
import argparse
import os
import sqlite3
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FENSHU = os.path.join(ROOT, "数据", "fenshu.sqlite")
QING = os.path.join(ROOT, "数据", "qing.sqlite")

YEARS = (2023, 2024, 2025)
YEAR_W = {2025: 0.5, 2024: 0.3, 2023: 0.2}

# ---- 国家线门类映射（与 AI代理.py _nat_cat 同口径，勿单边改）----
_XS_CAT = {"01": "哲学", "02": "经济学", "03": "法学", "04": "教育学", "05": "文学",
           "06": "历史学", "07": "理学", "08": "工学", "09": "农学", "10": "医学",
           "12": "管理学", "13": "艺术学", "14": "交叉学科"}
_CARE = {"0801", "0806", "0807", "0815", "0818", "0819",
         "0824", "0825", "0826", "0827", "0828"}
_ZS_PREFIX = ("0251", "0252", "0253", "0254", "0255", "0256", "0258",
              "0351", "0352", "0353", "0451", "0452", "0453", "0454",
              "0551", "0552", "0553", "0651", "0951", "0952", "0953",
              "0954", "1151", "1251", "1252", "1253", "1254", "1255",
              "1256", "1257")
BZONE_A_SCHOOLS = {"延边大学", "吉首大学", "湖北民族大学", "西藏民族大学"}
_B_PROV2 = {"内蒙", "广西", "海南", "贵州", "云南", "西藏", "甘肃", "青海", "宁夏", "新疆"}


def nat_cat(code, deg):
    """专业代码 -> 国家线门类名（对应 fenshu.national.category）。"""
    cd = (code or "").strip()
    if not cd:
        return ""
    p4, p2 = cd[:4], cd[:2]
    dt = str(deg or "")
    zs = ("专" in dt) or (dt == "1") or (not dt and p4 in _ZS_PREFIX)
    if zs:
        if p4 in ("0251", "0252", "0253", "0254", "0255", "0256", "0258"):
            return "金融/应用统计/税务/国际商务/保险/资产评估"
        if p4 in ("0351", "0352", "0353", "0354", "0355"):
            return "法律/社会工作/警务"
        if p4 in ("0451", "0453"):
            return "教育/国际中文教育"
        if p4 == "0452":
            return "体育"
        if p4 == "0454":
            return "应用心理"
        if p4 in ("0551", "0552", "0553"):
            return "翻译/新闻与传播/出版"
        if p4 == "0651":
            return "文物与博物馆"
        if p2 == "08":
            return "工程类(建筑学/电子信息/机械等)"
        if p4 in ("0951", "0952", "0953", "0954", "0955"):
            return "农业/兽医/风景园林/林业"
        if p4 in ("1057", "1059"):
            return "中医"
        if p2 == "10":
            return "临床医学/口腔/公卫/护理/药学/中药学"
        if p4 == "1151":
            return "军事"
        m125 = {"1251": "工商管理(MBA)", "1252": "公共管理(MPA)", "1253": "会计(MPAcc)",
                "1254": "旅游管理(MTA)", "1255": "图书情报(MLIS)",
                "1256": "工程管理(MEM)", "1257": "审计", "0257": "审计"}
        if p4 in m125:
            return m125[p4]
        if p2 == "13":
            return "艺术"
        if p2 == "14":
            return "交叉学科"
        return _XS_CAT.get(p2, "")
    if p4 in _CARE:
        return "工学照顾专业"
    if p4 == "0403":
        return "体育学"
    if p4 in ("1005", "1006"):
        return "中医类照顾专业"
    if p2 == "11":
        return "军事学"
    return _XS_CAT.get(p2, "")


def eff_ab(name, ab, prov):
    if name in BZONE_A_SCHOOLS:
        return "B区"
    if ab in ("A区", "B区"):
        return ab
    return "B区" if (prov or "")[:2] in _B_PROV2 else "A区"


import re


def is_nonfull(note, major=""):
    """判定本行分数线是否为「非全日制口径」行（与 AI代理.py _is_nonfull 同口径）：
    A 类（本条就是非全线）→ True；B 类（全日制线附带非全参考值，
    如「全日制A组249/B组231;非全201」上财 1253 案）→ False。"""
    t = note or ""
    m = major or ""
    if re.search(r"该专业非全|非全日制的[^，。；;]{0,8}(?:分数线|总分|分数)|"
                 r"全日制与非全同线|该专业全日制总分|^全日制[ABC]组", t):
        if re.search(r"（[^（）]{0,12}非全[^（）]{0,12}）", m) \
                or t.startswith(("非全", "仅非全", "（非全")):
            return True
        return False
    return ("非全" in t) or ("非全" in m)


def norm_code(code):
    """专业码归一：专硕类别「整族码」（6 位以 00 结尾，如 125300/025100）归到
    4 位类别码（1253/0251），与库里混写的 4 位写法合并；领域码（035101/085404）
    保持 6 位不动。len<4 的门类行返回空（不评分）。"""
    c = (code or "").strip()
    if len(c) < 4:
        return ""
    if len(c) == 6 and c[4:] == "00" and c[:4] in _ZS_PREFIX:
        return c[:4]
    return c


def load_national(fdb):
    """{(year, category, ab): total}"""
    m = {}
    for y, cat, ab, tot in fdb.execute(
            "SELECT year, category, ab, total FROM national"):
        m[(y, cat, ab)] = tot
    return m


def load_school_meta(qdb):
    """校名 -> {ab, prov, tier}"""
    m = {}
    for r in qdb.execute(
            "SELECT school_name, province, region_ab, is_985, is_211,"
            " is_doublfirst, is_zihuaxian FROM schools"):
        name, prov, ab, t985, t211, dbl, _zx = r
        tier = 1.0 if t985 == "1" else 0.8 if t211 == "1" else 0.65 if dbl == "1" else 0.4
        m[name] = {"ab": ab or "", "prov": prov or "", "tier": tier}
    return m


def pct_rank(vals):
    """[v 或 None] -> [0..1 分位 或 None]。缺失值不参与排序（不参与 = 不拖分位），
    分位只在有值的条目之间计算；并列取平均。单值组给 0.5 中性分位。"""
    idx = [i for i, v in enumerate(vals) if v is not None]
    out = [None] * len(vals)
    n = len(idx)
    if n == 1:
        out[idx[0]] = 0.5
        return out
    if n == 0:
        return out
    order = sorted(idx, key=lambda i: vals[i])
    k = 0
    while k < n:
        j = k
        while j + 1 < n and vals[order[j + 1]] == vals[order[k]]:
            j += 1
        r = (k + j) / 2.0 / (n - 1)
        for t in range(k, j + 1):
            out[order[t]] = r
        k = j + 1
    return out


def band_of(score):
    """分档阈值按全量分布校准（2026-12 全量 40888 行实测分位）：
    极热 ≥75（约前 15%）、热 55-75、中 37-55、温和 29-37、冷 <29（约后 5%）。"""
    if score >= 75:
        return "极热"
    if score >= 55:
        return "热"
    if score >= 37:
        return "中"
    if score >= 29:
        return "温和"
    return "冷"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--code", default="", help="只算指定专业代码（试点）")
    args = ap.parse_args()

    fdb = sqlite3.connect("file:%s?mode=ro" % FENSHU, uri=True, timeout=30)
    qdb = sqlite3.connect(QING, timeout=30)
    national = load_national(fdb)
    smeta = load_school_meta(qdb)

    # ---------- 信号 1：线溢价 ----------
    # (code, school) -> {year: premium}；同时记录最新一年的代表专业名
    # 试点过滤按 4 位族前缀（库里同一专业混写 1253 / 125300 两种码，等长前缀会漏）
    prem = defaultdict(dict)
    major_name = {}
    p4 = args.code[:4] if args.code else ""
    # 非全过滤在 Python 端按 is_nonfull 精确判定：SQL 粗筛会把
    # 「全日制线附带非全参考值」的行整条误杀（上财 1253 案）
    q = ("SELECT year, school, code, degree_type, total, ab, major, note"
         " FROM lines WHERE year IN (2023,2024,2025) AND LENGTH(code)>=4")
    if p4:
        q += " AND code LIKE '%s%%'" % p4
    n_skip_nat = 0
    # 先按 (year, school, ncode) 聚合取全日制行的 MIN(total)
    agg = {}
    meta_deg, meta_ab, meta_major = {}, {}, {}
    for y, sch, code, deg, tot, ab, major, note in fdb.execute(q):
        if tot is None or is_nonfull(note, major):
            continue
        nc = norm_code(code)
        if not nc:
            continue
        k = (y, sch, nc)
        if k not in agg or tot < agg[k]:
            agg[k] = tot
        meta_deg[k] = deg
        meta_ab[k] = ab
        meta_major[k] = major
    for (y, sch, nc), tot in agg.items():
        deg, ab, major = meta_deg[(y, sch, nc)], meta_ab[(y, sch, nc)], meta_major[(y, sch, nc)]
        cat = nat_cat(nc, deg)
        sm = smeta.get(sch, {})
        zone = eff_ab(sch, sm.get("ab") or ab, sm.get("prov", ""))
        nat = national.get((y, cat, zone))
        if nat is None:
            n_skip_nat += 1
            continue
        prem[(nc, sch)][y] = tot - nat
        if nc not in major_name or y >= major_name[nc][0]:
            major_name[nc] = (y, major or "")
    print("[L3] 线溢价组合 %d 个；缺国家线跳过 %d 行" % (len(prem), n_skip_nat))

    def w_premium(yd):
        ws = [(YEAR_W[y], v) for y, v in yd.items() if y in YEAR_W]
        if not ws:
            return None
        s = sum(w for w, _ in ws)
        return sum(w * v for w, v in ws) / s

    # ---------- 信号 2：报录比/复录比真值 ----------
    # (code, school) -> (ratio, kind, ky_year)。kind 区分口径：
    #   复录比 = 官方名单推算（复试/统考录取，典型 1.0~2.0）
    #   报录比 = 官方/第三方转载已核对（报名/录取，典型 3~20）
    # 两者量纲不同，必须分开做专业内分位，否则复录比 1.3 会被误读成「冷」。
    ratio = {}
    q = ("SELECT school, code, ky_year, ratio, apply_cnt, admit_tongkao, admit_total,"
         " data_kind FROM baolu_ratio"
         " WHERE data_kind IN ('官方','官方名单推算','第三方转载已核对')")
    if p4:
        q += " AND code LIKE '%s%%'" % p4
    rows = []
    for sch, code, ky, r, ac, atk, att, dk in qdb.execute(q):
        nc = norm_code(code)
        if not nc:
            continue
        val = None
        try:
            if r:
                val = float(r)
        except ValueError:
            val = None
        if val is None:
            try:
                a, t = float(ac or 0), float(atk or 0) or float(att or 0)
                if a > 0 and t > 0:
                    val = a / t
            except ValueError:
                val = None
        if val is None or not (1.0 <= val <= 60):
            continue
        kind = "复录比" if dk == "官方名单推算" else "报录比"
        rows.append((nc, sch, ky, val, kind))
    rows.sort(key=lambda x: x[2], reverse=True)
    for nc, sch, ky, val, kind in rows:
        if (nc, sch) not in ratio:
            ratio[(nc, sch)] = (val, kind, ky)
    print("[L3] 报录比真值组合 %d 个" % len(ratio))

    # ---------- 信号 3：招生规模（seats 2025） ----------
    seats = {}
    q = ("SELECT school, code, SUM(seats) FROM seats WHERE year=2025")
    if p4:
        q += " AND code LIKE '%s%%'" % p4
    q += " GROUP BY school, code"
    for sch, code, s in fdb.execute(q):
        nc = norm_code(code)
        if nc and s:
            seats[(nc, sch)] = seats.get((nc, sch), 0) + s
    print("[L3] seats 组合 %d 个" % len(seats))

    # ---------- 合并键集 ----------
    keys = set(prem) | set(ratio) | set(seats)
    if not keys:
        print("[L3] 无数据，退出")
        return
    by_code = defaultdict(list)
    for k in keys:
        by_code[k[0]].append(k)

    # ---------- 专业内分位归一 + 合成 ----------
    out = []
    n_skip_nocore = 0
    for nc, ks in sorted(by_code.items()):
        if len(ks) < 3 and not args.code:
            continue  # 学校数太少的专业分位不稳定，全量时跳过
        vp, vr, vk, vy, vs, vt = [], [], [], [], [], []
        meta = []
        for nc_, sch in ks:
            p = w_premium(prem.get((nc_, sch), {}))
            rv = ratio.get((nc_, sch))
            sv = seats.get((nc_, sch))
            tv = smeta.get(sch, {}).get("tier", 0.4)
            vp.append(p)
            vr.append(rv[0] if rv else None)
            vk.append(rv[1] if rv else "")
            vy.append(rv[2] if rv else None)
            vs.append(sv)
            vt.append(tv)
            meta.append(sch)
        pp = pct_rank(vp)
        ps = pct_rank(vs)
        # 报录比/复录比分开做专业内分位
        pr = [None] * len(meta)
        for kind in ("报录比", "复录比"):
            idxs = [i for i in range(len(meta)) if vk[i] == kind]
            sub = pct_rank([vr[i] for i in idxs])
            for j, i in enumerate(idxs):
                pr[i] = sub[j]
        for i, sch in enumerate(meta):
            # 核心信号门：线溢价与报录比至少要有其一；都没有的组合
            # （只有规模/层级）无法判断竞争度，不产出（防止「985+小名额」虚高案）
            if vp[i] is None and pr[i] is None:
                n_skip_nocore += 1
                continue
            parts = []
            if pp[i] is not None:
                parts.append((0.45, pp[i]))
            if pr[i] is not None:
                parts.append((0.30, pr[i]))
            if ps[i] is not None:
                parts.append((0.10, 1.0 - ps[i]))
            parts.append((0.15, vt[i]))
            s = sum(w for w, _ in parts)
            comp = sum(w * v for w, v in parts) / s
            score = round(comp * 100, 1)
            out.append({
                "code": nc, "school": sch,
                "major": major_name.get(nc, (0, ""))[1],
                "premium": None if vp[i] is None else round(vp[i], 1),
                "ratio": None if vr[i] is None else round(vr[i], 2),
                "ratio_kind": vk[i] or None,
                "ratio_year": vy[i],
                "seats": vs[i], "tier": vt[i],
                "score": score, "band": band_of(score),
            })
    if n_skip_nocore:
        print("[L3] 无核心信号（无线且无报录比）跳过 %d 组合" % n_skip_nocore)

    out.sort(key=lambda d: (-d["score"], d["school"]))
    print("[L3] 产出 %d 行 / %d 个专业" % (len(out), len(by_code)))

    if args.code:
        print("\n==== %s 试点明细（按分数降序，前 30 + 后 10）====" % args.code)
        hdr = "%-14s %-8s %-10s %-5s %-5s %-6s %s" % (
            "学校", "溢价", "报录比", "规模", "层级", "分数", "分档")
        print(hdr)
        show = out[:30] + ([None] + out[-10:] if len(out) > 40 else [])
        for d in show:
            if d is None:
                print("  ...")
                continue
            rk = ("-%s" % d["ratio_kind"][:1]) if d["ratio"] is not None else ""
            print("%-14s %-8s %-10s %-5s %-5s %-6s %s" % (
                d["school"][:14],
                "-" if d["premium"] is None else d["premium"],
                "-" if d["ratio"] is None else "%s%s" % (d["ratio"], rk),
                "-" if d["seats"] is None else d["seats"],
                d["tier"], d["score"], d["band"]))
        return

    # ---------- 写库（幂等：清表重插） ----------
    qdb.execute("""
        CREATE TABLE IF NOT EXISTS competition_score (
            code TEXT NOT NULL,
            school TEXT NOT NULL,
            major TEXT,
            premium REAL,
            ratio REAL,
            ratio_kind TEXT,
            ratio_year INT,
            seats INT,
            tier REAL,
            score REAL NOT NULL,
            band TEXT NOT NULL,
            computed_at TEXT DEFAULT (datetime('now','localtime')),
            PRIMARY KEY (code, school)
        )""")
    qdb.execute("DELETE FROM competition_score")
    qdb.executemany(
        "INSERT INTO competition_score (code, school, major, premium, ratio,"
        " ratio_kind, ratio_year, seats, tier, score, band)"
        " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
        [(d["code"], d["school"], d["major"], d["premium"], d["ratio"],
          d["ratio_kind"], d["ratio_year"], d["seats"], d["tier"],
          d["score"], d["band"])
         for d in out])
    qdb.commit()
    print("[L3] 已写入 qing.competition_score：%d 行" % len(out))
    # 分档统计
    from collections import Counter
    print("[L3] 分档分布:", dict(Counter(d["band"] for d in out)))
    qdb.close()
    fdb.close()


if __name__ == "__main__":
    sys.exit(main())
