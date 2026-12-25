# -*- coding: utf-8 -*-
"""
研招网专业目录全量采集器
数据源: https://yz.chsi.com.cn/zsml/ (教育部官方招生专业目录)
层级: 门类/专业学位类别 -> 专业 -> 招生单位 -> 研究方向(招生计划)
特性: 限速、重试、断点续传(进度存 sqlite)
用法:
  python 采集研招网.py majors    # 第1层: 专业目录 (快, ~几百请求)
  python 采集研招网.py schools   # 第2层: 每个专业的招生单位 (~1小时)
  python 采集研招网.py plans     # 第3层: 每个单位的研究方向/招生人数 (~数小时, 可中断续跑)
  python 采集研招网.py all       # 依次跑三层
"""
import sys, os, json, time, random, sqlite3, urllib.request, urllib.parse, urllib.error

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, "数据", "yzw.sqlite")
HOST = "https://yz.chsi.com.cn"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
DELAY = 0.55          # 基础间隔秒
RETRY = 4             # 单请求最大重试

# 登录态: 从 .yzw_cookie.txt 读取 ( playwright 登录后导出的完整 Cookie )
_CK_FILE = os.path.join(BASE, ".yzw_cookie.txt")
COOKIE = ""
if os.path.exists(_CK_FILE):
    with open(_CK_FILE, encoding="utf-8") as _f:
        COOKIE = _f.read().strip()
if not COOKIE:
    print("[警告] 未找到 .yzw_cookie.txt，免登录模式每个查询只能拿前 10 条！", flush=True)

os.makedirs(os.path.join(BASE, "数据"), exist_ok=True)
db = sqlite3.connect(DB)
db.execute("PRAGMA journal_mode=WAL")
db.executescript("""
CREATE TABLE IF NOT EXISTS progress(k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS ml(dm TEXT PRIMARY KEY, mc TEXT);
CREATE TABLE IF NOT EXISTS yjxk(dm TEXT, mc TEXT, mldm TEXT, xwlx TEXT, PRIMARY KEY(dm, xwlx));
CREATE TABLE IF NOT EXISTS majors(
  zydm TEXT, zymc TEXT, mldm TEXT, mlmc TEXT, yjxkdm TEXT, yjxkmc TEXT,
  xwlx TEXT, sign TEXT, sign2 TEXT, done_schools INTEGER DEFAULT 0,
  PRIMARY KEY(zydm, xwlx));
CREATE TABLE IF NOT EXISTS schools(
  schId TEXT, dwdm TEXT, dwmc TEXT, szssm TEXT, szss TEXT,
  zhx TEXT, bs TEXT, syl TEXT,
  zydm TEXT, zymc TEXT, xwlx TEXT, sign TEXT, sign2 TEXT,
  done_plans INTEGER DEFAULT 0,
  PRIMARY KEY(zydm, dwdm, xwlx));
CREATE TABLE IF NOT EXISTS plans(
  id TEXT PRIMARY KEY, schId TEXT, dwdm TEXT, dwmc TEXT, szssm TEXT, szss TEXT,
  zhx TEXT, bs TEXT, syl TEXT, b985 TEXT, b211 TEXT, yjsy TEXT,
  ksfsdm TEXT, ksfsmc TEXT, yxsdm TEXT, yxsmc TEXT,
  zydm TEXT, zymc TEXT, mldm TEXT, mlmc TEXT, yjxkdm TEXT, yjxkmc TEXT, xwlx TEXT,
  yjfxdm TEXT, yjfxmc TEXT, zdjs TEXT,
  nzsrs INTEGER, nzsrsstr TEXT, xxfs TEXT, gbfs TEXT,
  tydxs TEXT, jsggjh TEXT, jsxbjh TEXT, ssjstmrs INTEGER, ssncszjh INTEGER,
  kskm TEXT);
CREATE INDEX IF NOT EXISTS idx_plans_zydm ON plans(zydm);
CREATE INDEX IF NOT EXISTS idx_plans_dwdm ON plans(dwdm);
CREATE INDEX IF NOT EXISTS idx_schools_dwdm ON schools(dwdm);
""")
db.commit()

def get_prog(k, default="0"):
    r = db.execute("SELECT v FROM progress WHERE k=?", (k,)).fetchone()
    return r[0] if r else default

def set_prog(k, v):
    db.execute("INSERT OR REPLACE INTO progress(k,v) VALUES(?,?)", (k, str(v)))
    db.commit()

def req(path, data=None, referer=HOST + "/zsml/"):
    """带重试的请求, 返回解析后的 JSON 或 None"""
    url = HOST + path
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode("utf-8")
    for i in range(RETRY):
        try:
            r = urllib.request.Request(url, data=body, headers={
                "User-Agent": UA, "Referer": referer,
                "X-Requested-With": "XMLHttpRequest",
                "Content-Type": "application/x-www-form-urlencoded;charset=utf-8",
                "Cookie": COOKIE,
            })
            with urllib.request.urlopen(r, timeout=30) as resp:
                raw = resp.read().decode("utf-8", "ignore")
            parsed = json.loads(raw)
            # 登录态失效检测: msg 为字符串且含「请登录」说明 Cookie 过期, 立即停工避免采到残缺数据
            if isinstance(parsed, dict) and isinstance(parsed.get("msg"), str) and "请登录" in parsed["msg"]:
                print(f"\n[调试] 触发「请登录」的请求: {path} data={data}", flush=True)
                print("\n[致命] 登录态已失效（返回「请登录」）。请重新登录研招网并更新 .yzw_cookie.txt 后再跑。", flush=True)
                sys.exit(2)
            return parsed
        except Exception as e:
            wait = (i + 1) * 3 + random.random() * 2
            print(f"    [重试{i+1}/{RETRY}] {path} {type(e).__name__}: {e} 等{wait:.0f}s", flush=True)
            time.sleep(wait)
    print(f"    [放弃] {path}", flush=True)
    return None

def sleep():
    time.sleep(DELAY + random.random() * 0.4)

# ============ 第1层: 专业目录 ============
def crawl_majors():
    print("== 第1层: 专业目录 ==", flush=True)
    # 学硕: 门类 -> 一级学科 -> 专业
    res = req("/zsml/code/ml.json")
    mls = res["dms"]
    for m in mls:
        db.execute("INSERT OR REPLACE INTO ml(dm,mc) VALUES(?,?)", (m["dm"], m["mc"]))
    db.commit()
    for m in mls:
        sleep()
        res = req(f"/zsml/code/yjxk/{m['dm']}.json")
        if not res:
            continue
        for x in res["dms"]:
            if not x["mc"]:
                continue
            db.execute("INSERT OR REPLACE INTO yjxk(dm,mc,mldm,xwlx) VALUES(?,?,?,?)",
                       (x["dm"], x["mc"], m["dm"], "xs"))
        db.commit()
    # 专硕: 专业学位类别
    sleep()
    res = req("/zsml/code/zyly.json")
    for x in res["dms"]:
        db.execute("INSERT OR REPLACE INTO yjxk(dm,mc,mldm,xwlx) VALUES(?,?,?,?)",
                   (x["dm"], x["mc"], "", "zyxw"))
    db.commit()

    # 逐一级学科/类别抓专业列表
    rows = db.execute("SELECT dm, mc, mldm, xwlx FROM yjxk ORDER BY xwlx, dm").fetchall()
    start_at = get_prog("majors_yjxk_idx", "0")
    for idx, (dm, mc, mldm, xwlx) in enumerate(rows):
        if idx < int(start_at):
            continue
        # 已有该学科专业的跳过（软失败漏采补救: 只重抓空学科）
        if db.execute("SELECT COUNT(*) FROM majors WHERE yjxkdm=? AND xwlx=?", (dm, xwlx)).fetchone()[0] > 0:
            continue
        start = 0
        soft_fail = 0
        while True:
            sleep()
            res = req("/zsml/rs/zys.do", {
                "zydm": "", "zymc": "", "xwlx": xwlx, "mldm": mldm, "yjxkdm": dm,
                "xxfs": "", "tydxs": "", "jsggjh": "", "jsxbjh": "",
                "start": start, "curPage": start // 10 + 1, "pageSize": 20,
            })
            if not res or not res.get("flag"):
                soft_fail += 1
                if soft_fail <= 3:
                    fg = res.get("flag") if isinstance(res, dict) else None
                    print(f"    [软失败] 学科{dm}{mc} start={start} flag={fg} 退避重试{soft_fail}/3", flush=True)
                    time.sleep(8 + random.random() * 5)
                    continue
                break
            soft_fail = 0
            msg = res["msg"]
            for it in msg["list"]:
                db.execute("""INSERT OR REPLACE INTO majors
                    (zydm,zymc,mldm,mlmc,yjxkdm,yjxkmc,xwlx,sign,sign2,done_schools)
                    VALUES(?,?,?,?,?,?,?,?,?,COALESCE((SELECT done_schools FROM majors WHERE zydm=? AND xwlx=?),0))""",
                    (it["zydm"], it["zymc"], it["mldm"], it["mlmc"], it["yjxkdm"],
                     it["yjxkmc"], it["xwlx"], it.get("sign"), it.get("sign2"),
                     it["zydm"], it["xwlx"]))
            db.commit()
            total = msg["totalCount"]
            start += msg["size"]
            if start >= total:
                break
        set_prog("majors_yjxk_idx", idx + 1)
        n = db.execute("SELECT COUNT(*) FROM majors").fetchone()[0]
        print(f"  [{idx+1}/{len(rows)}] {xwlx} {dm}{mc} 完成, 累计专业 {n}", flush=True)
    set_prog("majors_done", "1")
    print(f"专业目录完成: {db.execute('SELECT COUNT(*) FROM majors').fetchone()[0]} 个专业", flush=True)

# ============ 第2层: 招生单位 ============
def crawl_schools(only_zydm=None):
    print("== 第2层: 招生单位 ==", flush=True)
    sql = "SELECT zydm, zymc, xwlx, sign FROM majors WHERE done_schools=0"
    args = []
    if only_zydm:
        sql += " AND zydm=?"; args.append(only_zydm)
    rows = db.execute(sql + " ORDER BY zydm", args).fetchall()
    total = len(rows)
    for i, (zydm, zymc, xwlx, sign) in enumerate(rows):
        start = 0
        ok = True
        soft_fail = 0
        while True:
            sleep()
            res = req("/zsml/rs/zydws.do", {
                "zydm": zydm, "zymc": zymc, "dwmc": "", "dwdm": "", "ssdm": "",
                "xxfs": "", "dwlxs": "all", "tydxs": "", "jsggjh": "", "jsxbjh": "",
                "start": start, "curPage": start // 10 + 1, "pageSize": 20, "sign": sign or "",
            }, referer=f"{HOST}/zsml/zydetail.do?zydm={zydm}")
            if not res or not res.get("flag"):
                # 软失败(疑似限流): 退避重试同页, 最多3次, 仍失败才放弃本专业
                soft_fail += 1
                if soft_fail <= 3:
                    fg = res.get("flag") if isinstance(res, dict) else None
                    print(f"    [软失败] {zydm}{zymc} start={start} flag={fg} 退避重试{soft_fail}/3", flush=True)
                    time.sleep(8 + random.random() * 5)
                    continue
                ok = False
                break
            soft_fail = 0
            msg = res["msg"]
            for it in msg["list"]:
                db.execute("""INSERT OR REPLACE INTO schools
                    (schId,dwdm,dwmc,szssm,szss,zhx,bs,syl,zydm,zymc,xwlx,sign,sign2,done_plans)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,
                    COALESCE((SELECT done_plans FROM schools WHERE zydm=? AND dwdm=? AND xwlx=?),0))""",
                    (it["schId"], it["dwdm"], it["dwmc"], it["szssm"], it["szss"],
                     it.get("zhx"), it.get("bs"), it.get("syl"),
                     it["zydm"], it["zymc"], it["xwlx"],
                     it.get("sign"), it.get("sign2"),
                     it["zydm"], it["dwdm"], it["xwlx"]))
            db.commit()
            t = msg["totalCount"]
            start += msg["size"]
            if start >= t:
                break
        if ok:
            db.execute("UPDATE majors SET done_schools=1 WHERE zydm=? AND xwlx=?", (zydm, xwlx))
            db.commit()
        if (i + 1) % 20 == 0 or i == total - 1:
            n = db.execute("SELECT COUNT(*) FROM schools").fetchone()[0]
            print(f"  [{i+1}/{total}] {zydm}{zymc} 完成, 累计单位关系 {n}", flush=True)
    set_prog("schools_done", "1")
    print(f"招生单位完成: {db.execute('SELECT COUNT(*) FROM schools').fetchone()[0]} 条", flush=True)

# ============ 第3层: 研究方向/招生计划 ============
def crawl_plans(only_zydm=None):
    print("== 第3层: 招生计划详情 ==", flush=True)
    sql = "SELECT zydm, zymc, xwlx, dwdm, dwmc, szssm, sign, sign2 FROM schools WHERE done_plans=0"
    args = []
    if only_zydm:
        sql += " AND zydm=?"; args.append(only_zydm)
    rows = db.execute(sql + " ORDER BY zydm, dwdm", args).fetchall()
    total = len(rows)
    for i, (zydm, zymc, xwlx, dwdm, dwmc, szssm, sign, sign2) in enumerate(rows):
        start = 0
        ok = True
        soft_fail = 0
        while True:
            sleep()
            res = req("/zsml/rs/yjfxs.do", {
                "zydm": zydm, "zymc": zymc, "dwdm": dwdm, "dwmc": dwmc, "ssdm": szssm,
                "xxfs": "", "start": start, "curPage": start // 10 + 1, "pageSize": 20,
                "sign": sign or "", "sign2": sign2 or "",
            }, referer=f"{HOST}/zsml/zydetail.do?zydm={zydm}")
            if not res or not res.get("flag"):
                soft_fail += 1
                if soft_fail <= 3:
                    fg = res.get("flag") if isinstance(res, dict) else None
                    print(f"    [软失败] {dwmc}-{zymc} start={start} flag={fg} 退避重试{soft_fail}/3", flush=True)
                    time.sleep(8 + random.random() * 5)
                    continue
                ok = False
                break
            soft_fail = 0
            msg = res["msg"]
            for it in msg["list"]:
                kskm = it.get("kskmz")
                db.execute("""INSERT OR REPLACE INTO plans
                    (id,schId,dwdm,dwmc,szssm,szss,zhx,bs,syl,b985,b211,yjsy,ksfsdm,ksfsmc,
                     yxsdm,yxsmc,zydm,zymc,mldm,mlmc,yjxkdm,yjxkmc,xwlx,yjfxdm,yjfxmc,zdjs,
                     nzsrs,nzsrsstr,xxfs,gbfs,tydxs,jsggjh,jsxbjh,ssjstmrs,ssncszjh,kskm)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (it.get("id"), it.get("schId"), it.get("dwdm"), it.get("dwmc"),
                     it.get("szssm"), it.get("szss"), it.get("zhx"), it.get("bs"), it.get("syl"),
                     it.get("b985"), it.get("b211"), it.get("yjsy"),
                     it.get("ksfsdm"), it.get("ksfsmc"), it.get("yxsdm"), it.get("yxsmc"),
                     it.get("zydm"), it.get("zymc"), it.get("mldm"), it.get("mlmc"),
                     it.get("yjxkdm"), it.get("yjxkmc"), it.get("xwlx"),
                     it.get("yjfxdm"), it.get("yjfxmc"), it.get("zdjs"),
                     it.get("nzsrs"), it.get("nzsrsstr"), it.get("xxfs"), it.get("gbfs"),
                     it.get("tydxs"), it.get("jsggjh"), it.get("jsxbjh"),
                     it.get("ssjstmrs"), it.get("ssncszjh"),
                     json.dumps(kskm, ensure_ascii=False) if kskm else None))
            db.commit()
            t = msg["totalCount"]
            start += msg["size"]
            if start >= t:
                break
        if ok:
            db.execute("UPDATE schools SET done_plans=1 WHERE zydm=? AND dwdm=? AND xwlx=?",
                       (zydm, dwdm, xwlx))
            db.commit()
        if (i + 1) % 50 == 0 or i == total - 1:
            n = db.execute("SELECT COUNT(*) FROM plans").fetchone()[0]
            print(f"  [{i+1}/{total}] {dwmc}-{zymc} 完成, 累计计划 {n}", flush=True)
    set_prog("plans_done", "1")
    print(f"招生计划完成: {db.execute('SELECT COUNT(*) FROM plans').fetchone()[0]} 条", flush=True)

if __name__ == "__main__":
    which = sys.argv[1] if len(sys.argv) > 1 else "all"
    only = sys.argv[2] if len(sys.argv) > 2 else ""   # 可选: 只采某个专业代码, 如 125300
    try:
        if which in ("majors", "all"):
            if get_prog("majors_done") != "1":
                crawl_majors()
            else:
                print("majors 已完成, 跳过", flush=True)
        if which in ("schools", "all"):
            crawl_schools(only or None)
        if which in ("plans", "all"):
            crawl_plans(only or None)
    except KeyboardInterrupt:
        print("\n中断, 进度已保存, 重新运行可续传", flush=True)
    db.close()
