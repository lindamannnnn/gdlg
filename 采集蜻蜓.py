# -*- coding: utf-8 -*-
"""
蜻蜓好工作(qinggk.com)考研数据采集器
数据源: https://www.qinggk.com/job/api/kaoyan/* (登录后 JSON 接口)
数据集: schools 院校库 / majors 专业库 / plans 招生计划 / scores 分数线
特性: 限速、重试、断点续传(进度存 sqlite)、额度检测(触发即停工)
用法:
  python 采集蜻蜓.py schools           # 院校库 (~23页)
  python 采集蜻蜓.py majors            # 专业库 (~53页)
  python 采集蜻蜓.py plans             # 招生计划 2027 (~2497页)
  python 采集蜻蜓.py plans all         # 招生计划 全部年份 (~5651页)
  python 采集蜻蜓.py scores            # 分数线 2026 (~888页)
  python 采集蜻蜓.py scores all        # 分数线 全部年份 (~3934页)
  python 采集蜻蜓.py core              # schools+majors (先跑这个, 当天额度内)
"""
import sys, os, json, time, random, sqlite3, ssl, urllib.request, urllib.parse, urllib.error

_SSL_CTX = ssl._create_unverified_context()  # 本机证书链有代理拦截, 只读公开数据, 跳过校验

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "数据", "qing.sqlite")
HOST = "https://www.qinggk.com"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
DELAY = 1.2           # 基础间隔秒(免费账号, 别太猛)
RETRY = 4
SIZE = 50             # 接口每页上限(实测 50)

class QuotaHit(Exception):
    """当日额度用完 / 登录失效, 触发换号"""


# 多号轮换: .qing_cookie.txt, .qing_cookie_2.txt ... 依次读取
COOKIES = []
for _i in range(1, 9):
    _f = os.path.join(BASE, ".qing_cookie%s.txt" % ("" if _i == 1 else "_%d" % _i))
    if os.path.exists(_f):
        with open(_f, encoding="utf-8") as f:
            _c = f.read().strip()
        if _c:
            COOKIES.append(_c)
if not COOKIES:
    print("[致命] 未找到 .qing_cookie*.txt，先登录导出 Cookie。", flush=True)
    sys.exit(1)
CK_IDX = 0


def COOKIE():
    return COOKIES[CK_IDX]

os.makedirs(os.path.join(BASE, "数据"), exist_ok=True)
db = sqlite3.connect(DB)
db.execute("PRAGMA journal_mode=WAL")
db.executescript("""
CREATE TABLE IF NOT EXISTS progress(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS schools(
  id INTEGER PRIMARY KEY, school_id INTEGER, school_name TEXT, province TEXT,
  region_ab TEXT, unit_type TEXT, school_type TEXT,
  is_985 TEXT, is_211 TEXT, is_doublfirst TEXT, is_zihuaxian TEXT, has_tuimian TEXT,
  rank_alumni TEXT, rank_ruanke TEXT, doctor_points INTEGER, master_points INTEGER,
  enroll_major_count INTEGER, enroll_student_count INTEGER, tiaoji_count INTEGER,
  logo_url TEXT, raw TEXT);
CREATE TABLE IF NOT EXISTS majors(
  id INTEGER PRIMARY KEY, spe_id INTEGER, major_name TEXT, major_code TEXT,
  fd_code TEXT, first_discipline TEXT, category TEXT, category_code TEXT,
  degree_type TEXT, xs_zs TEXT, school_count INTEGER, enroll_count INTEGER, raw TEXT);
CREATE TABLE IF NOT EXISTS plans(
  id INTEGER PRIMARY KEY, sid INTEGER, school_id INTEGER, school_name TEXT,
  major_code TEXT, major_name TEXT, fd_code TEXT, fd_name TEXT,
  degree_type TEXT, category_code TEXT, category_name TEXT,
  department TEXT, study_mode TEXT, exam_mode TEXT,
  enroll_count INTEGER, year TEXT, remark TEXT, logo_url TEXT, raw TEXT);
CREATE TABLE IF NOT EXISTS scores(
  id INTEGER PRIMARY KEY, sid INTEGER, school_id INTEGER, school_name TEXT,
  major_code TEXT, major_name TEXT, degree_type TEXT,
  department TEXT, direction TEXT, year TEXT,
  total TEXT, politics TEXT, english TEXT, course1 TEXT, course2 TEXT,
  gap_to_national TEXT, remark TEXT, logo_url TEXT, raw TEXT);
CREATE INDEX IF NOT EXISTS idx_plans_school ON plans(school_id);
CREATE INDEX IF NOT EXISTS idx_plans_major ON plans(major_code);
CREATE INDEX IF NOT EXISTS idx_scores_school ON scores(school_id);
CREATE INDEX IF NOT EXISTS idx_scores_major ON scores(major_code);
CREATE TABLE IF NOT EXISTS school_detail(
  id INTEGER PRIMARY KEY, school_id INTEGER, school_name TEXT, province TEXT,
  region_ab TEXT, unit_type TEXT, school_type TEXT, department TEXT,
  found_year TEXT, area TEXT, address TEXT, phone TEXT, email TEXT, website TEXT,
  intro TEXT, first_disciplines TEXT, key_labs TEXT,
  rank_qs TEXT, rank_us TEXT, rank_the TEXT, rank_alumni TEXT, rank_ruanke TEXT, rank_overall TEXT,
  raw TEXT);
CREATE TABLE IF NOT EXISTS d_articles(
  school_id INTEGER, content_id INTEGER, art_type TEXT, title TEXT, pub_date TEXT,
  UNIQUE(content_id));
""")
# 注: d_plans/d_scores/d_retests 详情子表已作废(接口张冠李戴), 旧表保留为 *_作废; 2026-12-09 起不再创建/采集
db.commit()


def get_prog(k, default="1"):
    r = db.execute("SELECT v FROM progress WHERE k=?", (k,)).fetchone()
    return r[0] if r else default


def set_prog(k, v):
    db.execute("INSERT OR REPLACE INTO progress(k,v) VALUES(?,?)", (k, str(v)))
    db.commit()


def req(path):
    """GET JSON, 带重试; 触发额度/登录失效立即停工"""
    url = HOST + path
    for i in range(RETRY):
        try:
            r = urllib.request.Request(url, headers={
                "User-Agent": UA, "Referer": HOST + "/job/kaoyan/schools",
                "X-Requested-With": "XMLHttpRequest", "Cookie": COOKIE(),
                "Accept": "application/json",
            })
            with urllib.request.urlopen(r, timeout=30, context=_SSL_CTX) as resp:
                raw = resp.read().decode("utf-8", "ignore")
            d = json.loads(raw)
            if not isinstance(d, dict) or not d.get("success", True) or d.get("data") is None:
                msg = (d.get("message") if isinstance(d, dict) else None) or str(d)[:100]
                if any(w in msg for w in ("登录", "额度", "次数", "限制", "频繁")):
                    raise QuotaHit(msg)
                raise ValueError("异常返回: " + msg)
            return d["data"]
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "ignore")[:150]
            if e.code in (401, 403, 429):
                raise QuotaHit("HTTP %d: %s" % (e.code, body))
            wait = (i + 1) * 3 + random.random() * 2
            print("    [重试%d/%d] HTTP %d 等%.0fs" % (i + 1, RETRY, e.code, wait), flush=True)
            time.sleep(wait)
        except Exception as e:
            wait = (i + 1) * 3 + random.random() * 2
            print("    [重试%d/%d] %s: %s 等%.0fs" % (i + 1, RETRY, type(e).__name__, str(e)[:80], wait), flush=True)
            time.sleep(wait)
    print("    [放弃] " + path, flush=True)
    return None


def sleep():
    time.sleep(DELAY + random.random() * 0.6)


INSERT = {
    "schools": ("INSERT OR REPLACE INTO schools VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                lambda x: (x.get("id"), x.get("school_id"), x.get("school_name"), x.get("province"),
                           x.get("region_ab"), x.get("unit_type"), x.get("school_type"),
                           x.get("is_985"), x.get("is_211"), x.get("is_doublfirst"), x.get("is_zihuaxian"),
                           x.get("has_tuimian"), str(x.get("rank_alumni") or ""), str(x.get("rank_ruanke") or ""),
                           x.get("doctor_points"), x.get("master_points"),
                           x.get("enroll_major_count"), x.get("enroll_student_count"), x.get("tiaoji_count"),
                           x.get("logo_url"), json.dumps(x, ensure_ascii=False))),
    "majors": ("INSERT OR REPLACE INTO majors VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
               lambda x: (x.get("id"), x.get("spe_id"), x.get("major_name"), x.get("major_code"),
                          x.get("fd_code"), x.get("first_discipline"), x.get("category"), x.get("category_code"),
                          x.get("degree_type"), x.get("xs_zs"), x.get("school_count"), x.get("enroll_count"),
                          json.dumps(x, ensure_ascii=False))),
    "plans": ("INSERT OR REPLACE INTO plans VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              lambda x: (x.get("id"), x.get("sid"), x.get("school_id"), x.get("school_name"),
                         x.get("major_code"), x.get("major_name"), x.get("fd_code"), x.get("fd_name"),
                         x.get("degree_type"), x.get("category_code"), x.get("category_name"),
                         x.get("department"), x.get("study_mode"), x.get("exam_mode"),
                         x.get("enroll_count"), str(x.get("year") or ""), x.get("remark"),
                         x.get("logo_url"), json.dumps(x, ensure_ascii=False))),
    "scores": ("INSERT OR REPLACE INTO scores VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
               lambda x: (x.get("id"), x.get("sid"), x.get("school_id"), x.get("school_name"),
                          x.get("major_code"), x.get("major_name"), x.get("degree_type"),
                          x.get("department"), x.get("direction"), str(x.get("year") or ""),
                          str(x.get("total") or ""), str(x.get("politics") or ""), str(x.get("english") or ""),
                          str(x.get("course1") or ""), str(x.get("course2") or ""),
                          str(x.get("gap_to_national") or ""), x.get("remark"),
                          x.get("logo_url"), json.dumps(x, ensure_ascii=False))),
}


def crawl(name, extra=""):
    sql, row = INSERT[name]
    pkey = "page_" + name + ("_" + extra if extra else "")
    page = int(get_prog(pkey, "1"))
    params = {"page": page, "size": SIZE}
    if name == "plans":
        params.update({"school": "", "major": "", "degree_type": "", "study_mode": "", "province": ""})
        params["year"] = "" if extra == "all" else "2027"
    elif name == "scores":
        params["year"] = "" if extra == "all" else "2026"
    else:
        params.update({"keyword": "", "province": "", "level": "", "region_ab": "",
                       "unit_type": "", "has_tuimian": "", "sort": "default"})
    label = name + ("(" + extra + ")" if extra else "")
    total = None
    while True:
        params["page"] = page
        qs = urllib.parse.urlencode(params)
        data = req("/job/api/kaoyan/%s?%s" % (name, qs))
        if data is None:
            print("[中断] %s 第 %d 页失败，已保存断点，重跑可续。" % (label, page), flush=True)
            return False
        if total is None:
            total = data.get("total", 0)
            print("== %s 共 %d 条, 约 %d 页, 从第 %d 页开始 ==" % (label, total, -(-total // SIZE), page), flush=True)
        rows = data.get("rows") or []
        for x in rows:
            db.execute(sql, row(x))
        db.commit()
        if page % 10 == 0 or len(rows) < SIZE:
            print("  %s 第 %d 页 +%d (累计断点已存)" % (label, page, len(rows)), flush=True)
        if not rows or len(rows) < SIZE or page * SIZE >= total:
            set_prog(pkey, "DONE")
            print("[完成] %s 共 %d 页" % (label, page), flush=True)
            return True
        set_prog(pkey, page + 1)
        page += 1
        sleep()


def crawl_details():
    """主路线: 逐校详情接口, 1 次请求 = 详情+该校计划+分数线+复试+公告"""
    global CK_IDX
    last = int(get_prog("detail_last_idx", "0"))
    schools = db.execute("SELECT id, school_name FROM schools ORDER BY id").fetchall()
    total = len(schools)
    print("== 学校详情 共 %d 所, 从第 %d 所开始 (可用账号 %d 个) ==" % (total, last + 1, len(COOKIES)), flush=True)
    for idx in range(last, total):
        sid, sname = schools[idx]
        while True:
            try:
                o = req("/job/api/kaoyan/school/%d" % sid)
                break
            except QuotaHit as e:
                if CK_IDX + 1 < len(COOKIES):
                    CK_IDX += 1
                    print("\n[换号] 额度/登录问题(%s)，切到第 %d 个号继续" % (str(e)[:40], CK_IDX + 1), flush=True)
                    continue
                print("\n[停工] %d 个号额度全部用尽: %s。明天重置后重跑 `python 采集蜻蜓.py details` 即可续采。" % (len(COOKIES), str(e)[:50]), flush=True)
                return False
        if o is None:
            print("[中断] 第 %d 所 %s 失败，断点已存，重跑可续。" % (idx + 1, sname), flush=True)
            return False
        # 只采详情头部标量; area 字段为垃圾值("7000"),直接丢弃
        # 子表 plans/score_lines/retest_lines 接口数据张冠李戴,一律不采;
        # articles 用户定案不要。官方数据补齐见 字段侦察/数据方案_官方补齐.md
        db.execute("""INSERT OR REPLACE INTO school_detail VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                   (o.get("id"), o.get("school_id"), o.get("school_name"), o.get("province"),
                    o.get("region_ab"), o.get("unit_type"), o.get("school_type"), o.get("department"),
                    str(o.get("found_year") or ""), "", o.get("address"),
                    o.get("phone"), o.get("email"), o.get("website"), o.get("intro"),
                    str(o.get("first_disciplines") or ""), str(o.get("key_labs") or ""),
                    str(o.get("rank_qs") or ""), str(o.get("rank_us") or ""), str(o.get("rank_the") or ""),
                    str(o.get("rank_alumni") or ""), str(o.get("rank_ruanke") or ""), str(o.get("rank_overall") or ""),
                    json.dumps(o, ensure_ascii=False)))
        db.commit()
        set_prog("detail_last_idx", idx + 1)
        if (idx + 1) % 10 == 0 or idx + 1 == total:
            print("  详情 %d/%d %s" % (idx + 1, total, sname), flush=True)
        sleep()
    print("[完成] 学校详情 %d 所全部采完" % total, flush=True)
    return True


def main():
    args = sys.argv[1:] or ["core"]
    what = args[0]
    extra = args[1] if len(args) > 1 else ""
    if what == "core":
        if crawl("schools"):
            crawl("majors")
    elif what == "details":
        crawl_details()
    elif what in INSERT:
        crawl(what, extra)
    else:
        print(__doc__)
        sys.exit(1)
    n = {t: db.execute("SELECT COUNT(*) FROM " + t).fetchone()[0]
         for t in ("schools", "majors", "plans", "scores", "school_detail", "d_articles")}
    print("当前库存:", json.dumps(n, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
