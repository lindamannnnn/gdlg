# -*- coding: utf-8 -*-
"""round12 结构性修复实测：trend 锁定/兜底、fam 过滤、kw 约束、mlonly、school 参数、
5 位原始码前缀变体、school 拆卡方向编号归并"""
import json, os, re, urllib.request, urllib.parse

BASE = os.environ.get("BASE", "http://127.0.0.1:8766")
def get(path, **kw):
    qs = urllib.parse.urlencode(kw)
    with urllib.request.urlopen(BASE + path + ("?" + qs if qs else ""), timeout=20) as r:
        return json.loads(r.read().decode("utf-8"))

ok = bad = 0
def check(name, cond, detail=""):
    global ok, bad
    if cond: ok += 1; print("  PASS %s %s" % (name, detail))
    else: bad += 1; print("  FAIL %s %s" % (name, detail))

print("== A. trend major 锁定（R1-P0/R5-P0/R2）==")
d = get("/api/fenshu/trend", school="昆明理工大学", major="机械工程", code="0855")
ys = {p["year"]: p["total"] for p in d.get("series", [])}
check("昆工0855机械 2022=303/2023=263/2024=263",
      ys.get(2022) == 303 and ys.get(2023) == 263 and ys.get(2024) == 263, ys)
check("昆工0855 approx=False", d.get("approx") is False, d.get("approx"))
d = get("/api/fenshu/trend", school="武汉理工大学", major="机械工程", code="0855")
ys = {p["year"]: p["total"] for p in d.get("series", [])}
# max 语义：主线 2023=340/2024=333/2025=357/2026=369（均为 085501 本族行，不再串车辆/工业设计）
check("武理0855机械 锁定085501族 2023=340/2024=333/2025=357/2026=369",
      ys.get(2023) == 340 and ys.get(2024) == 333 and ys.get(2025) == 357
      and ys.get(2026) == 369, ys)
check("武理0855 approx=False", d.get("approx") is False, d.get("approx"))
d = get("/api/fenshu/trend", school="清华大学", major="计算机科学与技术", code="0812")
ys = {p["year"]: (p["total"], bool(p.get("ml"))) for p in d.get("series", [])}
check("清华0812 带code与不带code一致（锁定计科行）",
      2017 in ys and ys.get(2020, (0,))[0] == 359, ys)
d2 = get("/api/fenshu/trend", school="清华大学", major="计算机科学与技术")
ys2 = {p["year"]: p["total"] for p in d2.get("series", [])}
check("清华0812 两次调用结果一致", {y: v[0] for y, v in ys.items() if not v[1]} ==
      {y: v for y, v in ys2.items() if y in (2017, 2019, 2020)}, (list(ys), ys2))
ml26 = [p for p in d.get("series", []) if p.get("ml")]
check("清华0812 含2023-2026门类行兜底且标ml", any(p["year"] == 2026 for p in ml26),
      [(p["year"], p["total"]) for p in ml26])
d = get("/api/fenshu/trend", school="西南政法大学", major="法律（非法学）", code="0351")
ys = {p["year"]: (p["total"], p.get("college"), p.get("low"), p.get("high")) for p in d.get("series", [])}
check("西政035101 2025取主线329而非涉外律师338", ys.get(2025, (0,))[0] == 329, ys.get(2025))
check("西政035101 2025带区间含338", ys.get(2025, (0,))[3] == 338, ys.get(2025))

print("== B. trend 门类行兜底（R4）+ approx（R1-P1）==")
d = get("/api/fenshu/trend", school="厦门大学", major="会计学", code="1202")
ys = {p["year"]: (p["total"], bool(p.get("ml"))) for p in d.get("series", [])}
check("厦大1202 含2024=375(ml)+2025=340", ys.get(2024) == (375, True) and ys.get(2025) == (340, False), ys)
d = get("/api/fenshu/trend", school="上海财经大学", major="会计学", code="1202")
ys = {p["year"]: (p["total"], bool(p.get("ml"))) for p in d.get("series", [])}
check("上财1202 含2025=333(ml)+2024=347", ys.get(2025) == (333, True) and ys.get(2024) == (347, False), ys)
d = get("/api/fenshu/trend", school="贵州大学", major="机械工程", code="0855")
check("贵大0855无机械工程行→approx=True+hints", d.get("approx") is True and d.get("hints"),
      (d.get("approx"), d.get("hints")))

print("== C. trend 保护旧案（回归保护）==")
d = get("/api/fenshu/trend", school="杭州电子科技大学", major="电子信息", code="0854")
check("杭电0854 college=中外合作中心 不变", d.get("college") == "电子信息中外合作教育中心", d.get("college"))
d = get("/api/fenshu/trend", school="华南师范大学", major="教育学", code="0401")
ys = {p["year"]: p["total"] for p in d.get("series", [])}
check("华南师大0401 2025=341/2026=347 不变", ys.get(2025) == 341 and ys.get(2026) == 347, ys)
d = get("/api/fenshu/trend", school="重庆邮电大学", major="电子信息", code="0854")
check("重邮0854 series非空 不变", len(d.get("series", [])) > 0, d.get("code"))

print("== D. recommend fam 过滤 + 0351 提示（R2-P0）==")
r = get("/api/kaoyan/recommend", code="0351", score=340, size=200)
fams = set()
for k in ("chong", "wen", "bao"):
    fams.update(it["fam"] for it in r.get("bands", {}).get(k, []))
check("0351 无过滤时混排（现状记录）", "035102" in fams, sorted(fams))
r2 = get("/api/kaoyan/recommend", code="0351", score=340, size=200, fam="035101")
fams2 = set()
for k in ("chong", "wen", "bao"):
    fams2.update(it["fam"] for it in r2.get("bands", {}).get(k, []))
check("fam=035101 过滤后无035102", fams2 and "035102" not in fams2, sorted(fams2))
check("0351 hints含资格提示", any("035101" in h and "fam" in h for h in r.get("hints", [])), r.get("hints"))
check("响应含bands_rule", "bands_rule" in r, "")

print("== E. kw 代码约束 + 别名（R3/R2/R5）==")
d = get("/api/fenshu/query", kw="应用心理", year=2025, size=300)
codes = sorted(set(r["code"][:4] for r in d.get("items", [])))
check("kw=应用心理 只剩0454族", codes == ["0454"], (d.get("total"), codes))
d = get("/api/fenshu/query", kw="法律硕士", year=2025, size=300)
codes = sorted(set(r["code"][:4] for r in d.get("items", [])))
check("kw=法律硕士 只剩0351族", codes == ["0351"], (d.get("total"), codes))
d = get("/api/fenshu/query", kw="计算机", year=2025, size=1500)
codes = sorted(set(r["code"][:4] for r in d.get("items", [])))
check("kw=计算机 只含CS代码族", set(codes) <= {"0812", "0835", "0839", "0854"}, (d.get("total"), codes[:8]))
d = get("/api/fenshu/query", kw="教育学", year=2025, size=500)
bad_rows = [r for r in d.get("items", []) if "教育" not in r["major"]]
check("kw=教育学 零学院名串入保持", not bad_rows and d.get("total", 0) > 0, d.get("total"))

print("== F. mlonly/major 口径（R5/R4）==")
r = get("/api/kaoyan/recommend", code="120201", score=370, size=300)
items = []
for k in ("chong", "wen", "bao"):
    items += r.get("bands", {}).get(k, [])
mix = [it for it in items if it.get("major") == "管理学" and not it.get("mlonly")]
check("120201 无 major=管理学且mlonly=false 矛盾条目", not mix,
      [(it["school"], it["line"]) for it in mix[:5]])
r = get("/api/kaoyan/recommend", code="0812", score=315, size=500)
items = []
for k in ("chong", "wen", "bao"):
    items += r.get("bands", {}).get(k, [])
ml_unmarked = [it for it in items if it.get("major") == "工学（不含工学照顾专业）"
               and not it.get("mlonly")
               and not any("门类校线" in x for x in it.get("risks", []))]
check("0812 门类行全有口径标注", not ml_unmarked,
      [(it["school"], it["line"]) for it in ml_unmarked[:5]])

print("== G. query school 参数 + below hints + seats 提示 ==")
d = get("/api/fenshu/query", kw="120201", year=2025, size=200, school="厦门大学")
check("school=厦门大学 过滤生效", d.get("total") == 2 and
      all(r["school"] == "厦门大学" for r in d.get("items", [])), d.get("total"))
r = get("/api/kaoyan/recommend", code="0351", score=315, size=10)
check("below_a 时 hints 非空", r.get("below_a") and len(r.get("hints", [])) > 0, r.get("hints"))
r = get("/api/kaoyan/recommend", code="0351", score=300, size=10)
check("below_line 时 hints 非空", r.get("below_line") and len(r.get("hints", [])) > 0, r.get("hints"))
r = get("/api/kaoyan/recommend", code="0351", score=340, size=50, kw="北京大学")
bj = []
for k in ("chong", "wen", "bao"):
    bj += [it for it in r.get("bands", {}).get(k, []) if "北京大学" in it.get("school", "")]
check("北大035101 seats合计提示", any("合计" in x for it in bj for x in it.get("risks", [])),
      [(it.get("seats"), it.get("line")) for it in bj])

print("== H. 前缀剥零变体（5 位原始码）+ school 拆卡方向归并 ==")
d = get("/api/fenshu/query", kw="北京大学 法律", size=200)
y2020 = sorted((r["college"], r["total"]) for r in d.get("items", [])
               if r["school"] == "北京大学" and r["year"] == 2020
               and r["code"].replace("35101", "035101").startswith("035101"))
check("kw双闸不漏5位原始码（北大35101 法学院386/STL365）",
      ("法学院", 386) in y2020 and ("深圳研究生院", 365) in y2020, y2020)
d = get("/api/fenshu/query", kw="法律硕士", year=2020, size=2000, school="北京大学")
y2 = sorted((r["college"], r["total"]) for r in d.get("items", []) if r["year"] == 2020)
check("kw=法律硕士(别名纯前缀)也不漏5位原始码",
      ("法学院", 386) in y2 and ("深圳研究生院", 365) in y2, y2)
d = get("/api/kaoyan/school", school="北京师范大学", code="0454")
cols = d.get("colleges", [])
dirs = {}
for c in cols:
    m = re.search(r"（(\d{1,2})）", c.get("major") or "")
    if m:
        dirs.setdefault((c.get("college"), m.group(1)), []).append(c.get("major"))
dup = {k: v for k, v in dirs.items() if len(v) > 1}
check("北师大0454 同方向编号不再拆双卡", not dup, dup)
ux = [c for c in cols if "用户体验" in (c.get("major") or "")]
ys = {p["year"]: p["total"] for c in ux for p in c.get("series", [])}
check("北师大0454（01）用户体验 2023-2026 连续",
      len(ux) == 1 and ys.get(2023) == 370 and ys.get(2026) == 347, ys)

print("\n总计: PASS=%d FAIL=%d" % (ok, bad))
