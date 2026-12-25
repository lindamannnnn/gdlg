# -*- coding: utf-8 -*-
"""考研工作台 · 可选本机 AI 代理

用途：解决「双击 file:// 打开时，部分上游（实测 SenseNova）不处理 CORS 预检」
      导致的 Failed to fetch。以本机 127.0.0.1:8766 同时提供静态页面与
      /api/chat 转发，页面同源调用，不再触发浏览器跨域预检。

      /api/save-schools 供「院校 AI 检索自动回填」写盘（自动备份原文件）；
      /api/health 的 saveSchools 字段告诉前端当前是否具备写盘能力。
      检索本身走浏览器直连（DeepSeek Search/Fetch 的 CORS 预检实测通过），
      不经过本代理。

启动：双击 启动学习台_联网AI.bat，或直接 python AI代理.py
依赖：仅 Python 标准库；不写日志、不落盘任何密钥；只监听回环地址。
说明：不启动本代理、直接双击 考研学习台.html 仍然可用（默认 DeepSeek 直连）。
"""

import json
import os
import re
import sqlite3
import socket
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from urllib.parse import urlparse, parse_qs
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

ROOT = os.path.dirname(os.path.abspath(__file__))
FENSHU_DB = os.path.join(ROOT, "数据", "fenshu.sqlite")
YZW_DB = os.path.join(ROOT, "数据", "yzw.sqlite")
LOGO_DB = os.path.join(ROOT, "数据", "logo.sqlite")
QING_DB = os.path.join(ROOT, "数据", "qing.sqlite")  # 院校卡片库（1110 所：软科排名/硕博点/招生人数/A区B区/院校类型）
KY2026_DB = os.path.join(ROOT, "数据", "ky2026.sqlite")  # 掌上 2026 分数线/招生计划
YZW_YEAR = 2027  # 研招网官方目录年份（2026-12 全量采集：1391专业/36479单位关系/120720计划）

# 院校 logo：校名 → 本地文件名（数据/school_logos/{id}.jpg），首次用时加载
_LOGO_MAP = None

def _logo_map():
    global _LOGO_MAP
    if _LOGO_MAP is None:
        _LOGO_MAP = {}
        try:
            db = sqlite3.connect("file:%s?mode=ro" % LOGO_DB, uri=True, timeout=10)
            for name, fn in db.execute("SELECT school_name, file FROM school_logos WHERE file!=''"):
                _LOGO_MAP[name] = fn
            db.close()
        except Exception:
            pass
    return _LOGO_MAP

def _logo_url(dwmc):
    fn = _logo_map().get(dwmc)
    return ("数据/school_logos/" + fn) if fn else ""

# 校名 → 掌上 school_id（行内跳院校详情用），首次用时加载
_SID_BY_NAME = None

def _group_seats(rows):
    """同一（校+院系+学习方式）下所有方向行的拟招数聚合：
    - 有「专业：N」→ 专业级口径，取众数（各专业方向行重复同一总数）
    - 只有「研究方向：N」→ 方向级口径，求和
    - 都没有 → 取 nzsrs 最大值"""
    nums_zy = []
    nums_fx = []
    fallback = 0
    for sstr, n in rows:
        if n and n > fallback:
            fallback = n
        m = re.search(r"(\d+)", sstr or "")
        if not m:
            continue
        if sstr.startswith("专业"):
            nums_zy.append(int(m.group(1)))
        elif sstr.startswith("研究方向"):
            nums_fx.append(int(m.group(1)))
    if nums_zy:
        return max(set(nums_zy), key=nums_zy.count)
    if nums_fx:
        return sum(nums_fx)
    return fallback

def _sid_by_name():
    global _SID_BY_NAME
    if _SID_BY_NAME is None:
        _SID_BY_NAME = {}
        try:
            if os.path.exists(QING_DB):
                q = sqlite3.connect("file:%s?mode=ro" % QING_DB, uri=True, timeout=10)
                for sid, nm in q.execute("SELECT school_id, school_name FROM schools"):
                    _SID_BY_NAME[nm] = sid
                q.close()
        except Exception:
            pass
    return _SID_BY_NAME

# 卡片页用：掌上 school_id → logo 文件名；qing 校名 → yzw 单位代码（点卡片跳详情用）
_LOGO_BY_ID = None
_YZW_DWDM = None  # (dwdm 集合, 校名→dwdm)

def _logo_by_id():
    global _LOGO_BY_ID
    if _LOGO_BY_ID is None:
        _LOGO_BY_ID = {}
        try:
            db = sqlite3.connect("file:%s?mode=ro" % LOGO_DB, uri=True, timeout=10)
            for sid, fn in db.execute("SELECT school_id, file FROM school_logos WHERE file!=''"):
                _LOGO_BY_ID[str(sid)] = fn
            db.close()
        except Exception:
            pass
    return _LOGO_BY_ID

def _yzw_dwdm():
    """yzw 单位代码集合 + 校名→代码映射（用于 qing 卡片跳 2027 目录详情）。"""
    global _YZW_DWDM
    if _YZW_DWDM is None:
        codes, byname = set(), {}
        try:
            db = sqlite3.connect("file:%s?mode=ro" % YZW_DB, uri=True, timeout=10)
            for dwmc, dwdm in db.execute("SELECT dwmc, MIN(dwdm) FROM schools GROUP BY dwmc"):
                codes.add(dwdm); byname[dwmc] = dwdm
            db.close()
        except Exception:
            pass
        _YZW_DWDM = (codes, byname)
    return _YZW_DWDM
NATLINE_JSON = os.path.join(ROOT, "数据", "国家线.json")
PORT = int(os.environ.get("PORT") or 8766)
BIND = "0.0.0.0" if os.environ.get("PORT") else "127.0.0.1"
PAGE = "首页.html"
PAGE_URL = "http://127.0.0.1:%d/%s" % (PORT, urllib.parse.quote(PAGE))

# ---------------- 择校：专业代码归一化 ----------------
# 库里有 3928 种专业名写法、2348 种代码写法，同一专业会写成
# 「会计 / (专业学位)会计 / 会计硕士 / 125300 / 1253」等多种形态。
# 择校必须先把它们归并成稳定的专业键，否则「所有考研学生」搜不到自己的专业。
MENLEI = {"01": "哲学", "02": "经济学", "03": "法学", "04": "教育学", "05": "文学",
          "06": "历史学", "07": "理学", "08": "工学", "09": "农学", "10": "医学",
          "11": "军事学", "12": "管理学", "13": "艺术学", "14": "交叉学科"}
XUESHUO_MENLEI = {"01", "03", "04", "05", "06", "07", "08", "09", "10", "11", "13"}
_CACHE = {}

# A区地域但执行B区国家线的四校（比较国家线必须按B区，否则误判「低于国家线」）
BZONE_A_SCHOOLS = {"延边大学", "吉首大学", "湖北民族大学", "西藏民族大学"}
_B_PROV2 = {"内蒙", "广西", "海南", "贵州", "云南", "西藏", "甘肃", "青海", "宁夏", "新疆"}

# 4 位专业类别代码里属于「专硕类别」的：6 位领域码（035101/085404 等）要归并到
# 类别一起查，否则搜 0351 找不到法律（非法学）、搜 0854 漏掉电子信息各方向。
# 学硕 6 位码是独立二级学科（120201 会计学 ≠ 1202 工商管理），绝不归并。
_ZS_EXPAND4 = set(
    "0251 0252 0253 0254 0255 0256 0257 0258 0351 0352 0353 0354 0355 "
    "0451 0452 0453 0454 0551 0552 0553 0651 "
    "0851 0852 0853 0854 0855 0856 0857 0858 0859 0860 0861 0862 "
    "0951 0952 0953 0954 0955 1051 1052 1053 1054 1055 1056 1057 1151 "
    "1251 1252 1253 1254 1255 1256 1257".split())

# ---- 国家线门类映射（与 字段侦察 扫描/回写脚本同口径）----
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


def _nat_cat(code, deg):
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
        # 1057 中医 / 1059 针灸 是中医类专硕，国家线走「中医」而非临床医学（差 1-2 分）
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
    # 学硕 1005 中医学 / 1006 中西医结合 走「中医类照顾专业」，不是「医学」
    if p4 in ("1005", "1006"):
        return "中医类照顾专业"
    if p2 == "11":
        return "军事学"
    return _XS_CAT.get(p2, "")


def _school_meta():
    """qing.schools 院校属性缓存：校名 -> {region, ab, t985, t211, dbl, self, type}。
    ky2026 库只有校名，地区/AB/标签都要从这里补。"""
    m = _CACHE.get("school_meta")
    if m is not None:
        return m
    m = {}
    if os.path.exists(QING_DB):
        try:
            qdb = sqlite3.connect("file:%s?mode=ro" % QING_DB, uri=True, timeout=10)
            try:
                for r in qdb.execute(
                        "SELECT school_name, province, region_ab, is_985, is_211,"
                        " is_doublfirst, is_zihuaxian, school_type FROM schools"):
                    m[r[0]] = {"region": r[1] or "", "ab": r[2] or "",
                               "t985": 1 if r[3] == "1" else 0,
                               "t211": 1 if r[4] == "1" else 0,
                               "dbl": 1 if r[5] == "1" else 0,
                               "self": 1 if r[6] == "1" else 0,
                               "type": r[7] or ""}
            finally:
                qdb.close()
        except sqlite3.Error:
            pass
    _CACHE["school_meta"] = m
    return m


def _eff_ab(name, ab, prov):
    """院校实际执行的国家线分区：四所 BZONE_A 学校地理在 A 区但执行 B 区线。"""
    if name in BZONE_A_SCHOOLS:
        return "B区"
    if ab:
        return ab
    return "B区" if (prov or "")[:2] in _B_PROV2 else "A区"


def _is_nonfull(note, major=""):
    """判定本行分数线是否为「非全日制口径」行（V4-P0-1 误报细分案）：
    A 类（本条就是非全线）→ True：备注直接标注口径，如
       「非全日制」「（非全）」「仅非全日制;…」「（方向，非全日制）」
       「非全日制执行国家线…」「（FF）非全（研究方向不区分）」。
    B 类（本条是全日制线，备注只是附带非全参考值）→ False：
       「该专业非全日制的复试分数线为：…总分300」（大工 085405 软件 372
        被整条误判非全案）、「该专业非全日制总分为199」「全日制与非全
        同线」「该专业全日制总分为276非全日制总分为306」、
       「全日制A组249/B组231/C组232;非全201」（上财 1253 全日制线带
        非全参考值案）。
    """
    t = note or ""
    m = major or ""
    if re.search(r"该专业非全|非全日制的[^，。；;]{0,8}(?:分数线|总分|分数)|"
                 r"全日制与非全同线|该专业全日制总分|^全日制[ABC]组", t):
        # 方向括注/开头明确标本条为非全的，以直接标注为准（A 类优先）
        if re.search(r"（[^（）]{0,12}非全[^（）]{0,12}）", m) \
                or t.startswith(("非全", "仅非全", "（非全")):
            return True
        return False
    return ("非全" in t) or ("非全" in m)


def _to_int(x):
    """ky2026 存在字符串型单科线（'51'），统一转 int，转不了给 None。"""
    try:
        return int(x)
    except (TypeError, ValueError):
        try:
            return int(float(x))
        except (TypeError, ValueError):
            return None


def _ky2026_lines(codes=None, cap=500, school=None):
    """ky2026.sqlite 的 2026 复试线，转成与 fenshu.lines 同构的 dict 列表。
    地区/AB/985/211 等属性从 qing.schools 补；研究方向（special_remark）拼进 major。"""
    if not os.path.exists(KY2026_DB):
        return []
    deg_map = {"1": "专硕", "2": "学硕"}
    meta = _school_meta()
    # 下限/上限按行级满分制过滤（125x 管综 300 制，其余 500 制）：
    # 全局 cap 会把「146 的 MBA 行」(<150) 或「>300 的行」(cap=300 时) 误杀（X8 清华 146 案）
    where, args = ["year=2026", "total IS NOT NULL", "total>=100", "total<=500"], []
    if codes:
        where.append("code IN (" + ",".join("?" * len(codes)) + ")")
        args += list(codes)
    if school:
        where.append("school_name=?")
        args.append(school)
    out = []
    try:
        kdb = sqlite3.connect("file:%s?mode=ro" % KY2026_DB, uri=True, timeout=10)
        try:
            for r in kdb.execute(
                    "SELECT school_name, depart_name, name, code, degree_type, total,"
                    " politics, english, special_one, special_two, special_remark,"
                    " diff_total, note FROM ky_scores_2026 WHERE " + " AND ".join(where), args):
                s = r[0] or ""
                tot = _to_int(r[5])
                if tot is None:
                    continue
                mgmt = (r[3] or "")[:3] == "125"
                lo, hi = (100, 300) if mgmt else (150, 500)
                if not (lo <= tot <= hi):
                    continue
                mj = r[2] or ""
                sr = (r[10] or "").strip()
                if sr:
                    # special_remark 多自带括号（「（01）国际仲裁」「（03）集成电路工程」），
                    # 再包一层会变「（（…）」（贵大2026双括号案）：已带括号就直接拼接
                    if sr.startswith(("（", "(")):
                        mj = mj + sr
                    else:
                        mj = mj + "（" + sr + "）"
                mt = meta.get(s, {})
                out.append({
                    "year": 2026, "school": s, "college": r[1] or "", "major": mj,
                    "code": r[3] or "", "deg": deg_map.get(str(r[4]), ""),
                    "total": _to_int(r[5]), "pol": _to_int(r[6]),
                    "eng": _to_int(r[7]), "s1": _to_int(r[8]), "s2": _to_int(r[9]),
                    "diff": _to_int(r[11]), "note": r[12] or "", "region": mt.get("region", ""),
                    "ab": _eff_ab(s, mt.get("ab", ""), mt.get("region", "")),
                    "t985": mt.get("t985", 0), "t211": mt.get("t211", 0),
                    "dbl": mt.get("dbl", 0), "self": mt.get("self", 0),
                    "type": mt.get("type", ""),
                })
        finally:
            kdb.close()
    except sqlite3.Error:
        pass
    return out


def _nat_map(db):
    """fenshu.national（2026-12 重建：2021-2026 × 37 门类 × AB区）-> {(year, category, ab): total}"""
    nm = _CACHE.get("nat_map")
    if nm is None:
        nm = {}
        try:
            for r in db.execute("SELECT year, category, ab, total FROM national"):
                nm[(r[0], r[1], r[2])] = r[3]
        except sqlite3.Error:
            pass
        _CACHE["nat_map"] = nm
    return nm


def _nat_sub_map(db):
    """fenshu.national -> {(year, category, ab): (sub100, sub150)}。
    用于「执行国家线」判定：总分相同但单科不同 = 自划院线，不能当国家线剔除。"""
    m = _CACHE.get("nat_sub_map")
    if m is None:
        m = {}
        try:
            for r in db.execute("SELECT year, category, ab, sub100, sub150 FROM national"):
                m[(r[0], r[1], r[2])] = (r[3], r[4])
        except sqlite3.Error:
            pass
        _CACHE["nat_sub_map"] = m
    return m

# 管理类联考 7 个专业总分只有 300，其余专业总分 500。
# 库里存在 320/345/350 这类超满分脏值（多为串了学硕分数），需按专业上限剔除。
MGMT_CODES = {"1251", "1252", "1253", "1254", "1255", "1256", "1257", "0257"}

# 临床医学专硕旧目录码（≤2020 复试年）-> 新目录码（2021+）。旧码含义与新码完全不同
# （旧 105111=眼科学，新 105111=外科学），不换码会在院校详情把两套目录混成幻影卡、
# seats 按新码错配到旧名卡上（X5 复旦「眼科学拟招140」案）。
# 旧 105107 影像医学与核医学拆进了 105123/105124，无唯一映射，不转；105127/105128 同理。
MED1051_OLD2NEW = {
    "105108": "105120",  # 临床检验诊断学
    "105109": "105111",  # 外科学
    "105110": "105115",  # 妇产科学
    "105111": "105116",  # 眼科学
    "105112": "105117",  # 耳鼻咽喉科学
    "105113": "105121",  # 肿瘤学
    "105114": "105110",  # 康复医学与理疗学
    "105115": "105114",  # 运动医学
    "105116": "105118",  # 麻醉学
    "105117": "105107",  # 急诊医学
    "105118": "105109",  # 全科医学
}

# 39 所 985 工程高校单位代码（研招网 bs/syl 字段实为 博士点/双一流，985 只能按名单标）
YZW_985 = {
    "10001", "10002", "10003", "10006", "10007", "10019", "10027", "10052",
    "10055", "10056", "10141", "10145", "10183", "10213", "10246", "10247",
    "10248", "10269", "10284", "10286", "10335", "10358", "10384", "10422",
    "10423", "10486", "10487", "10532", "10533", "10558", "10561", "10610",
    "10611", "10614", "10698", "10699", "10712", "10730", "91002",
}


def _yzw_tags(r):
    """单位标签：985 按名单，其余按研招网字段(自划线zhx/双一流syl/博士点bs)。"""
    tags = []
    try:
        if r["dwdm"] in YZW_985:
            tags.append("985")
        if r["syl"] == "1":
            tags.append("双一流")
        if r["zhx"] == "1":
            tags.append("自划线")
        if r["bs"] == "1":
            tags.append("博士点")
    except (KeyError, IndexError):
        pass
    return tags


def max_line_of(code):
    return 280 if code in MGMT_CODES else 435


def norm_code(code):
    """把专业代码归并成稳定键。
    125300 -> 1253（后两位 00 视为专业类）
    120401 -> 120401（保留到二级学科）
    1204Z2 -> 1204Z2（自设/交叉学科保留字母后缀）
    01 / 0100 这类过粗代码丢弃（无法区分具体专业）
    """
    cd = (code or "").strip().upper()
    if not cd:
        return ""
    # 审计专硕换码：2023 及以前用 025700，2024 起改 1257xx，是同一专业
    # （不归并则按旧码查询三组全空、门类错挂经济学）
    if cd[:4] == "0257":
        return "1257"
    # 5 位码是源数据丢了前导零（清华「81200」=081200 计科、「85211」=085211
    # 计算机技术、复旦「25100」=025100 案）：补零归一，否则归一出「8120」
    # 这种幽灵族，trend 选族跨到无关专业（R12-P0 清华 0812 案）
    if cd.isdigit() and len(cd) == 5:
        cd = "0" + cd
    if cd.isdigit():
        if len(cd) >= 6:
            return cd[:4] if cd[4:6] == "00" else cd[:6]
        if len(cd) == 4:
            return cd
        return ""
    m = re.match(r"^(\d{4})([A-Z]\d?)$", cd)
    if m:
        return m.group(1) + m.group(2)
    m = re.match(r"^(\d{4})", cd)
    return m.group(1) if m else ""


def _pref_variants(prefixes):
    """代码族前缀匹配变体：库里有丢前导零的 5 位原始码（北大「35101」=
    035101 案），LIKE '0351%' 会漏掉它们；对每个 0 开头前缀补一个剥零变体。"""
    out = []
    for p in prefixes:
        out.append(p)
        if p.startswith("0"):
            out.append(p[1:])
    return list(dict.fromkeys(out))


def clean_major(mj):
    """去掉「(专业学位)」「会计硕士」「(专硕)」这类修饰，只留专业本体。"""
    s = mj or ""
    s = re.sub(r"[（(]\s*(专业学位|专业硕士|专硕|学硕|学术学位|非全日制|全日制|硕士)\s*[)）]", "", s)
    s = re.sub(r"(专业学位|专业硕士|专硕|学硕|硕士)$", "", s)
    s = re.sub(r"\s+", "", s.replace("（", "(").replace("）", ")"))
    return s.strip()


def _collapse_colleges(names):
    """学院挂牌/改名导致的长名（计算机科学与技术学院/人工智能学院）归并到
    其前缀短名（重邮 085404 三年三写法断三卡案）。仅在互为前缀且短名本身
    存在数据时归并，避免误并真实独立单位。"""
    names = [n for n in set(names) if n]
    mp = {}
    for n in names:
        pref = [o for o in names if o != n and n.startswith(o)]
        if pref:
            mp[n] = min(pref, key=len)
    return mp


def _dir_key(mj):
    """方向卡的稳定归并键：方向编号（NN）是同校同族内方向最稳定的标识，
    名称写法抖动（有无「（UX）」「（北京）」括注或「方向」后缀）应归并为一卡
    （北师大 0454：「（01）用户体验」2023-2025 与「（01）用户体验（UX）」2026
    断成两卡案×3 对）。无方向编号时仅去「方向」后缀，不剥括注
    （「法律（非法学）」这类括注是专业本体的一部分）。"""
    m = re.search(r"[（(](\d{1,2})[）)]", mj or "")
    if m:
        base = re.sub(r"[（(][^）)]*[）)]", "", mj)
        base = re.sub(r"方向$", "", base).strip()
        return base + "（" + m.group(1) + "）"
    return re.sub(r"方向$", "", (mj or "")).strip()


# 军校/军队单位（按军队计划招生，普通统考生不可按国家线报考）
_MIL_SCHOOLS = ("陆军", "海军", "空军", "火箭军", "武警", "战略支援",
                "军事科学院", "国防大学", "国防科技大学", "军医大学")

# kw 口语/别名 → 代码族前缀（R2 kw=法律硕士命中「法律硕士教育学院」串 0301
# 学硕案、R5 kw=计算机 42% 学院名噪音案）：别名走纯代码前缀约束，不做文本
# 匹配——别名串本身不一定出现在 major 里，学院名命中正是要排除的噪音
_KW_ALIAS = {
    "法律硕士": ["0351"], "法硕": ["0351"],
    "计算机": ["0812", "0835", "0839", "0854"],
    "会计": ["120201", "1253"], "机械": ["0802", "0855"],
    "应统": ["0252"], "翻硕": ["0551"], "新传": ["0552"],
    "应心": ["0454"],
}

# ---------------- 报告生成任务（L1-L4 流水线，后台线程串行执行） ----------------
# 全专业支持：考试结构（满分制/科目）由 examstruct 按目录动态推断，
# 单科线检测走国家线两档（满分100 / 满分>100），不再限管综家族
_REPORT_JOBS = {}          # job_id -> {state, step, url, error, created}
_REPORT_LOCK = threading.Lock()   # pipeline 的模块级 OUT/ZYDM 补丁是进程级状态，串行执行
_REPORT_DIR = os.path.join(ROOT, "报告生成器", "out", "jobs")
_REPORT_STRUCT_CACHE = {}  # code -> examstruct.exam_struct_for(code)


def _report_struct(code):
    """专业考试结构（带缓存）；目录无此专业返回 None。"""
    if code in _REPORT_STRUCT_CACHE:
        return _REPORT_STRUCT_CACHE[code]
    sys.path.insert(0, os.path.join(ROOT, "报告生成器"))
    import examstruct
    db = sqlite3.connect("file:%s?mode=ro" % YZW_DB, uri=True, timeout=10)
    try:
        n = db.execute("SELECT COUNT(*) FROM plans WHERE zydm=?", (code,)).fetchone()[0]
        nm = db.execute("SELECT MAX(zymc) FROM plans WHERE zydm=?", (code,)).fetchone()[0]
    finally:
        db.close()
    if not n:
        return None
    st = examstruct.exam_struct_for(code)
    st["major_name"] = nm or code
    _REPORT_STRUCT_CACHE[code] = st
    return st


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    def log_message(self, fmt, *args):
        # 请求路径里可能带密钥，一律不打印
        return

    def guess_type(self, path):
        t = super().guess_type(path)
        if path.endswith((".html", ".js", ".css", ".json", ".md", ".txt")):
            return t.split(";")[0] + "; charset=utf-8"
        return t

    def _json(self, code, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        # 静态资源同样禁缓存：浏览器对只发 Last-Modified 的 Python 服务会启发式缓存旧 JS
        self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
        super().end_headers()

    def do_GET(self):
        # 全局防护：参数乱输（year=abc 等）不允许把 handler 打崩成连接重置
        try:
            return self._dispatch()
        except (ValueError, TypeError) as e:
            return self._json(400, {"error": "参数格式错误：%s" % e})
        except Exception as e:
            return self._json(500, {"error": "服务器内部错误：%s" % type(e).__name__})

    def _dispatch(self):
        if self.path.startswith("/api/health"):
            return self._json(200, {"ok": True, "proxy": True, "port": PORT,
                                    "chat": True, "saveSchools": True, "fenshu": True})
        if self.path.startswith("/api/report/status"):
            return self._report_status()
        if self.path.startswith("/api/report/exam_struct"):
            return self._report_exam_struct()
        if self.path.startswith("/api/report/majors"):
            return self._report_majors()
        if self.path.startswith("/api/fenshu/meta"):
            return self._fenshu_meta()
        if self.path.startswith("/api/fenshu/query"):
            return self._fenshu_query()
        if self.path.startswith("/api/fenshu/trend"):
            return self._fenshu_trend()
        if self.path.startswith("/api/kaoyan/majors"):
            return self._kaoyan_majors()
        if self.path.startswith("/api/kaoyan/recommend"):
            return self._kaoyan_recommend()
        if self.path.startswith("/api/kaoyan/school"):
            return self._kaoyan_school()
        if self.path.startswith("/api/yzw/meta"):
            return self._yzw_meta()
        if self.path.startswith("/api/yzw/school_detail"):
            return self._yzw_school_detail()
        if self.path.startswith("/api/yzw/schools"):
            return self._yzw_schools()
        if self.path.startswith("/api/yzw/major_detail"):
            return self._yzw_major_detail()
        if self.path.startswith("/api/yzw/majors"):
            return self._yzw_majors()
        if self.path.startswith("/api/yzw/plans"):
            return self._yzw_plans()
        if self.path.startswith("/api/yzw/national"):
            return self._yzw_national()
        if self.path.startswith("/api/qing/major_detail"):
            return self._qing_major_detail()
        if self.path.startswith("/api/qing/major_lines"):
            return self._qing_major_lines()
        if self.path.startswith("/api/qing/school_detail"):
            return self._qing_school_detail()
        if self.path.startswith("/api/qing/school_lines"):
            return self._qing_school_lines()
        if self.path.startswith("/api/qing/schools"):
            return self._qing_schools()
        # 根路径直接进首页（公网访问时不暴露目录索引）
        _sp = urllib.parse.urlsplit(self.path)
        if _sp.path in ("/", "") or _sp.path.startswith("/index.html"):
            return self._redirect("/" + urllib.parse.quote("首页.html")
                                  + (("?" + _sp.query) if _sp.query else ""))
        if self._static_forbidden():
            return self.send_error(404, "Not Found")
        return super().do_GET()

    def do_HEAD(self):
        if self._static_forbidden():
            return self.send_error(404, "Not Found")
        return super().do_HEAD()

    _STATIC_EXT = ('.html', '.htm', '.css', '.js', '.png', '.jpg', '.jpeg',
                   '.gif', '.svg', '.ico', '.woff', '.woff2', '.ttf', '.map')

    def _static_forbidden(self):
        """静态放行白名单：页面资源以外的文件（数据库/密钥/cookie/脚本/笔记）一律 404"""
        import urllib.parse as _up
        p = _up.unquote(self.path.split('?', 1)[0]).split('#', 1)[0].lower()
        parts = [seg for seg in p.split('/') if seg]
        if not parts:
            return False
        if p.endswith('/'):
            return True                      # 非根目录不暴露目录索引
        if any(seg.startswith('.') for seg in parts):
            return True                  # 点文件/点目录（.deepseek_key、cookie、配置）
        return os.path.splitext(parts[-1])[1] not in self._STATIC_EXT

    def _redirect(self, url):
        self.send_response(302)
        self.send_header("Location", url)
        self.end_headers()

    # ---------------- 分数线查询（SQLite 只读） ----------------
    def _fenshu_db(self):
        if not os.path.exists(FENSHU_DB):
            return None
        db = sqlite3.connect("file:%s?mode=ro" % FENSHU_DB, uri=True)
        db.row_factory = sqlite3.Row
        return db

    def _fenshu_meta(self):
        db = self._fenshu_db()
        if not db:
            return self._json(503, {"error": "数据未构建：请先运行 python build_fenshu.py"})
        cur = db.cursor()
        meta = {
            "years": [r[0] for r in cur.execute("SELECT DISTINCT year FROM lines ORDER BY year DESC")],
            "regions": [r[0] for r in cur.execute("SELECT DISTINCT region FROM lines WHERE region!='' ORDER BY region")],
            "counts": {str(r[0]): r[1] for r in cur.execute("SELECT year, COUNT(*) FROM lines GROUP BY year")},
            "schools": cur.execute("SELECT COUNT(DISTINCT school) FROM lines").fetchone()[0],
            "majors": cur.execute("SELECT COUNT(DISTINCT major) FROM lines").fetchone()[0],
        }
        db.close()
        # 2026 复试线在掌上库（ky_scores_2026），年份/条数并进 meta，前端才能筛 2026
        if os.path.exists(KY2026_DB):
            try:
                kdb = sqlite3.connect("file:%s?mode=ro" % KY2026_DB, uri=True, timeout=10)
                n26 = kdb.execute(
                    "SELECT COUNT(*) FROM ky_scores_2026"
                    " WHERE year=2026 AND total IS NOT NULL").fetchone()[0]
                kdb.close()
                # counts 必须无条件覆盖：fenshu 自 round7b 起也存了少量 2026 行，
                # 「2026 in years」恒真导致 ky 全量条数永不并入（counts["2026"]=4 案）
                if n26:
                    if 2026 not in meta["years"]:
                        meta["years"] = [2026] + meta["years"]
                    meta["counts"]["2026"] = n26
            except sqlite3.Error:
                pass
        return self._json(200, meta)

    def _fenshu_query(self):
        db = self._fenshu_db()
        if not db:
            return self._json(503, {"error": "数据未构建：请先运行 python build_fenshu.py"})
        qs = parse_qs(urlparse(self.path).query)
        year = (qs.get("year") or [""])[0]
        region = (qs.get("region") or [""])[0]
        level = (qs.get("level") or [""])[0]      # 985/211/dbl/self
        deg = (qs.get("deg") or [""])[0]          # 专硕/学硕
        ab = (qs.get("ab") or [""])[0]
        kw = (qs.get("kw") or [""])[0].strip()
        school_q = (qs.get("school") or [""])[0].strip()   # R4：school 参数曾静默失效
        # mf=1：文本词只匹配专业名（kw=金融/会计/翻译/教育学 命中学院名导致
        # MBA/税务/英语语言文学/美术整学院串入案，四画像命中）
        mf = (qs.get("mf") or [""])[0].strip() == "1"
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        size = min(200, max(10, int((qs.get("size") or ["50"])[0] or 50)))

        where, args = [], []
        if year and year != "全部":
            where.append("year=?"); args.append(int(year))
        if school_q:
            where.append("school=?"); args.append(school_q)
        if region and region != "全部":
            where.append("region=?"); args.append(region)
        if deg and deg != "全部":
            where.append("degree_type=?"); args.append(deg)
        if ab and ab != "全部":
            # 按「实际执行分区」筛选：四校地理标签是 A 区但执行 B 区线。
            # 直接在 SQL 里表达，避免后过滤打乱 COUNT/分页
            if ab == "B区":
                where.append("(ab='B区' OR school IN ('延边大学','吉首大学','湖北民族大学','西藏民族大学'))")
            else:
                where.append("ab=? AND school NOT IN ('延边大学','吉首大学','湖北民族大学','西藏民族大学')")
                args.append(ab)
        if level == "985": where.append("is985=1")
        elif level == "211": where.append("is211=1")
        elif level == "双一流": where.append("is_dbl=1")
        elif level == "自划线": where.append("is_self=1")
        # 组合关键词：空格分隔的多个词必须同时命中（如「湖南大学 会计」）；
        # 学院名也可搜（「中山大学 岭南」）；省份词也可搜（「北京 新闻」命中
        # region=北京 的人大/中传等校名不含「北京」的学校）。
        # %/_ 是 LIKE 通配符，输入里直接剔除，否则一个 % 就能拉全表
        kws = [t.replace("%", "").replace("_", "") for t in kw.split()]
        kws = [t for t in kws if t]
        # 精确专业名词（majors 索引的 name/aka）自动只按专业名匹配：
        # kw=教育学 命中「艺术管理与教育学院」等学院名，美术/光电整学院串入（V3 案）；
        # 校名/地名/学院词不受影响，仍按四字段匹配
        majvocab = self._major_vocab(db)
        vocabcodes = self._major_vocab_codes(db)
        for tok in kws:
            like = "%" + tok + "%"
            if re.fullmatch(r"\d{4,6}[A-Za-z]?\d?", tok):
                # 纯数字代码词：前缀匹配 + 归一化族扩展（0257 → 1257/125700/025700）。
                # 子串匹配会把 030501/070501/080501/120501 串进 0501 的结果（W4 案）
                nk = norm_code(tok)
                variants = self._code_variants(db, nk) if nk else []
                pool = _pref_variants(list(dict.fromkeys([tok] + variants)))
                where.append("(" + " OR ".join(["code LIKE ?"] * len(pool)) + ")")
                args += [c + "%" for c in pool]
            elif mf:
                where.append("major LIKE ?")
                args.append(like)
            elif tok in _KW_ALIAS:
                # 口语/别名：纯代码族前缀约束（法律硕士→0351，计算机→0812/0835/
                # 0839/0854），不做文本匹配，学院名命中正是要排除的噪音
                pref = _pref_variants(_KW_ALIAS[tok])
                where.append("(" + " OR ".join(["code LIKE ?"] * len(pref)) + ")")
                args += [p + "%" for p in pref]
            elif tok in majvocab:
                pref = _pref_variants(sorted(vocabcodes.get(tok) or ()))
                if pref:
                    # 精确专业名词双闸：代码族前缀 AND 专业名匹配（应用心理
                    # 串 0402 学硕/0771 理学案——名称再像也是不同学科）
                    where.append("(" + " OR ".join(["code LIKE ?"] * len(pref)) + ")"
                                 " AND major LIKE ?")
                    args += [p + "%" for p in pref] + [like]
                else:
                    where.append("major LIKE ?")
                    args.append(like)
            else:
                where.append("(school LIKE ? OR major LIKE ? OR college LIKE ?"
                             " OR region LIKE ?)")
                args += [like, like, like, like]
        sql_where = (" WHERE " + " AND ".join(where)) if where else ""
        # 首个非代码关键词若是校名，精确匹配的校排最前：
        # 搜「电子科技大学」成电不应沉在杭电/桂电后面（X1 案）
        sk = ""
        if kws and not re.fullmatch(r"\d{4,6}[A-Za-z]?\d?", kws[0]):
            sk = kws[0]

        # ---- 2026 复试线（掌上 ky_scores_2026），过滤口径与 fenshu 一致，排最前 ----
        k_items = []
        if not year or year in ("全部", "2026"):
            for d in _ky2026_lines():
                if school_q and d["school"] != school_q:
                    continue
                if region and region != "全部" and d["region"] != region:
                    continue
                if deg and deg != "全部" and d["deg"] != deg:
                    continue
                if ab and ab != "全部" and _eff_ab(d["school"], d["ab"], d["region"]) != ab:
                    continue
                if level == "985" and not d["t985"]:
                    continue
                elif level == "211" and not d["t211"]:
                    continue
                elif level == "双一流" and not d["dbl"]:
                    continue
                elif level == "自划线" and not d["self"]:
                    continue
                if kws:
                    # mf=1/别名/精确专业名词的匹配口径与 fenshu 侧一致
                    hay = d["school"] + d["major"] + d["code"] + d["college"] + d["region"]
                    miss = False
                    for t in kws:
                        if re.fullmatch(r"\d{4,6}[A-Za-z]?\d?", t):
                            # 代码词按前缀/归一族（同 fenshu 侧：防 030501 串入 0501）；
                            # norm 前缀比较兼容丢前导零的 5 位原始码
                            nk = norm_code(t)
                            if (d["code"].startswith(t)
                                    or (nk and norm_code(d["code"]).startswith(nk))):
                                continue
                            miss = True
                            break
                        if mf:
                            if t not in d["major"]:
                                miss = True
                                break
                            continue
                        if t in _KW_ALIAS:
                            if not any(d["code"].startswith(p)
                                       for p in _pref_variants(_KW_ALIAS[t])):
                                miss = True
                                break
                            continue
                        if t in majvocab:
                            pref = _pref_variants(sorted(vocabcodes.get(t) or ()))
                            if pref and not (any(d["code"].startswith(p) for p in pref)
                                             and t in d["major"]):
                                miss = True
                                break
                            if not pref and t not in d["major"]:
                                miss = True
                                break
                            continue
                        if t not in hay:
                            miss = True
                            break
                    if miss:
                        continue
                k_items.append({
                    "school": d["school"], "college": d["college"], "major": d["major"],
                    "code": d["code"], "deg": d["deg"], "total": d["total"],
                    "pol": d["pol"], "eng": d["eng"], "s1": d["s1"], "s2": d["s2"],
                    "diff": d["diff"], "region": d["region"],
                    "tags": ([t for t, f in [("985", d["t985"]), ("211", d["t211"]),
                                             ("双一流", d["dbl"])] if f]),
                    "self": d["self"], "ab": d["ab"], "note": "",
                    "seats": None, "type": d["type"], "year": 2026,
                })
            k_items.sort(key=lambda x: (x["school"] != sk, x["school"],
                                        x["college"], x["major"]))

        start, end = (page - 1) * size, page * size
        cur = db.cursor()
        if year == "2026":
            # fenshu 库只有 2017-2025，2026 全部来自掌上库
            items = k_items[start:end]
            total = len(k_items)
        else:
            total_fs = cur.execute(
                "SELECT COUNT(*) FROM lines" + sql_where, args).fetchone()[0]
            # ky2026 段排最前，fenshu 段的偏移要跳过 ky 已占条数
            fs_off = max(0, start - len(k_items))
            fs_lim = size - len(k_items[start:end])
            order = (" ORDER BY (school = ?) DESC, school, college, major"
                     if sk else " ORDER BY school, college, major")
            rows = cur.execute(
                "SELECT * FROM lines" + sql_where + order + " LIMIT ? OFFSET ?",
                args + ([sk] if sk else []) + [fs_lim, fs_off]).fetchall() if fs_lim > 0 else []

            # 招生人数（仅 2025 有数据，按 校+院+专业代码 匹配）
            seat_map = {}
            if rows and (not year or year == "2025" or year == "全部"):
                keys = list({(r["school"], r["college"], (r["code"] or "")[:6]) for r in rows})
                for k in keys:
                    seat_map[k] = 0
                for (s, c, cd) in keys:
                    r2 = cur.execute(
                        "SELECT SUM(seats) FROM seats WHERE school=? AND (college=? OR college='' OR college IS NULL) AND code=?",
                        (s, c, cd)).fetchone()
                    if r2 and r2[0]:
                        seat_map[(s, c, cd)] = r2[0]

            items = []
            for r in rows:
                items.append({
                    "school": r["school"], "college": r["college"], "major": r["major"],
                    "code": r["code"], "deg": r["degree_type"], "total": r["total"],
                    "pol": r["pol"], "eng": r["eng"], "s1": r["sub1"], "s2": r["sub2"],
                    "diff": r["diff"], "region": r["region"],
                    "tags": ([t for t, f in [("985", r["is985"]), ("211", r["is211"]), ("双一流", r["is_dbl"])] if f]),
                    "self": r["is_self"], "ab": r["ab"], "note": r["note"],
                    "seats": seat_map.get((r["school"], r["college"], (r["code"] or "")[:6])) or None,
                    "type": r["school_type"], "year": r["year"],
                })
            items = k_items[start:end] + items
            total = total_fs + len(k_items)
        db.close()

        # 国家线：按本页结果里出现最多的门类给 A 区线（前端主要按每行 diff 自推导，这里兜底）
        nat, nat_b = {}, {}
        catn = {}
        for it in items:
            c = _nat_cat(it["code"], it["deg"])
            if c:
                catn[c] = catn.get(c, 0) + 1
        if catn:
            c0 = max(catn.items(), key=lambda x: x[1])[0]
            db2 = self._fenshu_db()
            for (y, c, a), t in _nat_map(db2).items():
                if c == c0:
                    if a == "A区":
                        nat[y] = t
                    else:
                        nat_b[y] = t
            db2.close()
        return self._json(200, {"total": total, "page": page, "size": size,
                                "items": items, "national": nat,
                                "national_b": nat_b})

    def _fenshu_trend(self):
        db = self._fenshu_db()
        if not db:
            return self._json(503, {"error": "数据未构建：请先运行 python build_fenshu.py"})
        qs = parse_qs(urlparse(self.path).query)
        school = (qs.get("school") or [""])[0].strip()
        major = (qs.get("major") or [""])[0].strip()
        code_q = norm_code((qs.get("code") or [""])[0])
        college = (qs.get("college") or [""])[0].strip()
        if not school or not major:
            return self._json(400, {"error": "school 和 major 必填"})
        cur = db.cursor()
        # college 过滤：同校同专业不同学院线不同（华东师大0451中文系 vs 教科院），
        # 不过滤会把别学院的线拼进本学院趋势（X9 P0）
        if college:
            rows = cur.execute(
                """SELECT year, total, pol, eng, sub1, sub2, diff, code, degree_type, note, major, college
                   FROM lines
                   WHERE school=? AND college=? AND total IS NOT NULL
                   ORDER BY year""", (school, college)).fetchall()
        else:
            rows = cur.execute(
                """SELECT year, total, pol, eng, sub1, sub2, diff, code, degree_type, note, major, college
                   FROM lines
                   WHERE school=? AND total IS NOT NULL
                   ORDER BY year""", (school,)).fetchall()
        # major 写法有别名（「临床医学」vs「(专业学位)临床医学」「临床医学(专业学位)」），
        # SQL 精确等值会把专硕别名行漏掉，让行数更多的学硕族在选族时胜出
        # （中大临床医学 trend 返回 1002 学硕 2017-2020 案）：
        # 按 school 全量取出后用 clean_major 归一匹配
        cm_q = clean_major(major)
        if code_q and len(code_q) == 4:
            # 4 位门类/类别查询按族聚合方向行：方向行的专业名与门类名不同
            # （040101 教育学原理、085404 计算机技术），只做 major 匹配会出现
            # 「查不到明明有的数据」（重邮/兰交/昆工 0854 查空、人大 0551 查空、
            # 华南师大 0401 断得只剩 2026 案）。学硕 6 位子码与专硕 6 位领域码
            # 都归 4 位族；中财 0714Z4（自设码）不前缀 0252、中大 1002 学硕不前缀
            # 1051，两个旧案不会回潮
            rows = [r for r in rows if clean_major(r[10]) == cm_q
                    or (norm_code(r[7]) or "").startswith(code_q)]
        else:
            rows = [r for r in rows if clean_major(r[10]) == cm_q]
        # 「工商管理」这类名字同时被学硕(120200)和 MBA(1251) 使用：必须按 code 族
        # 过滤，否则 500 分制学硕和 300 分制 MBA 混成一条趋势线（350→385→170 跳变）。
        fam = {}
        for r in rows:
            fam.setdefault(norm_code(r[7]), []).append(r)
        # 4 位查询的族合并：exact 族（1051/085400 写法）存在时保持 exact
        # （杭电中外合作 085400 独立成行，不与 085404 等混合；中大 1051 与
        # 105101 方向分开）；exact 不存在时把 6 位子族并入 4 位族
        # （重邮 0854、人大 0551、华南师大 0401 案）
        merge4 = bool(code_q and len(code_q) == 4 and fam and code_q not in fam)
        if merge4:
            merged = {}
            for k, rs in fam.items():
                kk = code_q if k.startswith(code_q) else k
                merged.setdefault(kk, []).extend(rs)
            fam = merged
        def _fam_rank(k):
            rs = fam[k]
            xs = sum(1 for r in rs if r[8] == "学硕")
            zs = sum(1 for r in rs if r[8] == "专硕")
            deg_mix = min(xs, zs)          # >0 = 学硕专硕混族，排后
            zself = 1 if re.search(r"[A-Z]", k) else 0   # 自设码(0714Z4)排后
            return (deg_mix, zself, -len(rs), -max((x[1] or 0) for x in rs))
        if code_q and code_q in fam:
            keep = code_q
        elif len(fam) > 1:
            # 未指定 code 时的默认族：纯学位族 > 混族，标准码 > 自设码
            # （0714Z4 理学口径冒充 0252 应用统计的中财 trend 差 45 分案），
            # 再按行数最多、平票取线值更高
            keep = min(fam, key=_fam_rank)
        else:
            keep = next(iter(fam), "")
        if not keep and code_q:
            # fenshu 侧无行（如按学院过滤后为空）时 keep 落空，ky 合并不做族过滤，
            # 同学院他族行会被前缀兜底误匹配（哈工大机电 080200 学硕390 串进
            # 0855 机械专硕趋势案）：所查族仍须作为 ky 过滤键
            keep = code_q
        # major 锁定（R12-P0 昆工 0855 按年取 max 取到车辆工程/工业设计工程、
        # 武理 0855 exact 规则把序列缩到 085500 混合方向行、清华 0812 exact
        # 规则选中 0812J 交叉学科陈旧线案）：含所查专业行的族优先于 exact/rank
        # 选择。族内匹配用宽松前缀（教育学原理 属 0401 族），跨族隔离由前面的
        # 代码前缀过滤保证（应用心理学 040203 进不了 0454 族，不会误匹配）。
        def _hit(r):
            cmr = clean_major(r[10])
            return cmr == cm_q or (cm_q and cmr.startswith(cm_q))
        if cm_q and fam:
            # 候选族限定在所查代码族内（武理 0855 查询被 major 同名的 0802
            # 学硕行抢族案：专硕查询绝不能跨到学硕族）；族内无候选时保持
            # 原选择，靠 approx 提示兜底（贵大无机械工程行案）
            cand = [k for k in fam if any(_hit(r) for r in fam[k])
                    and (not code_q or k.startswith(code_q))]
            if cand and keep not in cand:
                keep = code_q if code_q in cand else min(cand, key=_fam_rank)
        if keep:
            if merge4 and keep == code_q:
                # 合并族：6 位子族行全部保留（按年取 max 聚合）
                rows = [r for r in rows if (norm_code(r[7]) or "").startswith(keep)]
            else:
                rows = [r for r in rows if norm_code(r[7]) == keep]
        # 族内再按 major 锁定：有匹配行则序列只用这些行；无匹配行回退族聚合，
        # 但标 approx 让前端明示「该校无此专业行」（R1-P1 贵大静默混合序列案）
        approx = False
        locked = [r for r in rows if cm_q and _hit(r)]
        if locked:
            rows = locked
        elif cm_q and rows:
            approx = True
        # 方向行偏好（R2 西政 2025 取到「（01）涉外律师」338 而非主线 329 案）：
        # 逐年有普通行时代表线只在普通行里取 max，方向行只进 low/high 区间；
        # 该年全是方向行时仍用方向行（武理 085501 全年方向标注，偏好会把
        # 2024/2025 整年丢掉案）；「（NN）不区分研究方向」是主线写法不算方向
        def _dmark(r):
            m = re.search(r"（\s*\d{1,2}\s*）([^（）]*)", (r[9] or "") + " " + (r[10] or ""))
            return bool(m and "不区分" not in m.group(1))
        pick = []
        ygroups = {}
        for r in rows:
            ygroups.setdefault(r[0], []).append(r)
        for y, rs in ygroups.items():
            pl = [r for r in rs if not _dmark(r)]
            pick.extend(pl if pl else rs)
        # 同校同专业可能多年多学院，按年取最高线（最具代表性的门槛）；
        # 逐年同时给出 low/high/n（区间与行数）与 max 行来源学院
        by_year, ystat = {}, {}
        catn = {}
        cols_used = set()   # 展示族数据来源学院（杭电 0854 只命中中外合作中心案的标注）
        for r in rows:
            y = r[0]
            if r[1]:
                st = ystat.setdefault(y, [r[1], r[1], 0])
                st[0] = min(st[0], r[1]); st[1] = max(st[1], r[1]); st[2] += 1
        for r in pick:
            y = r[0]
            if y not in by_year or (r[1] or 0) > (by_year[y]["total"] or 0):
                by_year[y] = {"year": y, "total": r[1], "pol": r[2], "eng": r[3],
                              "s1": r[4], "s2": r[5], "diff": r[6], "note": r[9] or "",
                              "college": (r[11] or "") if len(r) > 11 else ""}
            if len(r) > 11 and r[11]:
                cols_used.add(r[11])
            c = _nat_cat(r[7], r[8])
            if c:
                catn[c] = catn.get(c, 0) + 1
        # ---- 2026 复试线（掌上库）：专业名写法不同/带方向后缀，按候选名集合匹配 ----
        if os.path.exists(KY2026_DB):
            mj0 = clean_major(major)
            for d in _ky2026_lines(school=school):
                # 合并族时 ky 侧同样按前缀过滤（重邮 085410 等子族行），
                # exact 族保持等值（080200 学硕不串 0855 案）
                if keep:
                    nkd = norm_code(d["code"]) or ""
                    if merge4 and keep == code_q:
                        if not nkd.startswith(keep):
                            continue
                    elif nkd != keep:
                        continue
                # college 过滤与 fenshu 侧对齐（X9）：ky2026 合并不过滤会把别学院的
                # 2026 线拼进本学院趋势（Y2 北师大外院045108串教育学部375案）
                if college and d["college"] != college:
                    continue
                # 方向后缀两种形态都要剥：「（（01）方向）」内层带括号 + 单层「（方向）」
                variants = {d["major"]}
                m1 = re.sub(r"（（[^（）]*）[^（）]*）$", "", d["major"])
                variants.add(m1)
                for v in (d["major"], m1):
                    variants.add(re.sub(r"（[^（）]*）$", "", v))
                cand = variants | {clean_major(v) for v in variants}
                # 括号组后面还有方向文字时（「会计（01）数据分析与财务决策」剥完变
                # 「会计数据分析与财务决策」），等值匹配整行丢失（Z4-P0-6 西财/东财
                # trend 缺 2026 案）。同 code 族内放宽为前缀匹配兜底。
                if (major not in cand and mj0 not in cand
                        and not (mj0 and any(c.startswith(mj0) for c in cand))):
                    continue
                if d["total"]:
                    st = ystat.setdefault(2026, [d["total"], d["total"], 0])
                    st[0] = min(st[0], d["total"]); st[1] = max(st[1], d["total"])
                    st[2] += 1
                if 2026 not in by_year or (d["total"] or 0) > (by_year[2026]["total"] or 0):
                    by_year[2026] = {"year": 2026, "total": d["total"], "pol": d["pol"],
                                     "eng": d["eng"], "s1": d["s1"], "s2": d["s2"],
                                     "diff": d["diff"], "note": d.get("note", ""),
                                     "college": d["college"] or ""}
                if d["college"]:
                    cols_used.add(d["college"])
                c = _nat_cat(d["code"], d["deg"])
                if c:
                    catn[c] = catn.get(c, 0) + 1
        # 门类校线行兜底（R4 厦大 2024=375/上财 2025=333 系 12 门类行，trend 缺年
        # 而 recommend 有的断裂案；R5 清华 0812 只有 2017-2020 旧行、2023-2026
        # 门类线在 school/recommend 可见而 trend 断裂案）：学硕 4/6 位查询时，
        # by_year 缺少年份若库里有同门类 2 位校线行，补进序列并标 ml=true。
        # 专硕类别（_ZS_EXPAND4）的 2 位门类行是学硕线，绝不混入（同 recommend）。
        ml_years = []
        if code_q and len(code_q) >= 4 and code_q[:4] not in _ZS_EXPAND4:
            ml2 = code_q[:2]
            for r in cur.execute(
                    "SELECT year,total,pol,eng,sub1,sub2,diff,code,degree_type,"
                    "note,major,college FROM lines WHERE school=? AND code=? "
                    "AND total IS NOT NULL ORDER BY year", (school, ml2)):
                y = r[0]
                if y in by_year:
                    continue            # 有专业院线年份不被校线覆盖
                if college and (r[11] or "") != college:
                    continue            # 按学院过滤时门类行不混入（X9 对齐）
                by_year[y] = {"year": y, "total": r[1], "pol": r[2], "eng": r[3],
                              "s1": r[4], "s2": r[5], "diff": r[6], "note": r[9] or "",
                              "college": r[11] or "", "ml": True}
                ml_years.append(y)
                if r[1]:
                    st = ystat.setdefault(y, [r[1], r[1], 0])
                    st[0] = min(st[0], r[1]); st[1] = max(st[1], r[1]); st[2] += 1
            # ky2026 侧同口径兜底（清华 08 门类线 2026=330 只在 ky 库案）
            if os.path.exists(KY2026_DB) and 2026 not in by_year:
                for d in _ky2026_lines([ml2], school=school):
                    if college and d["college"] != college:
                        continue
                    by_year[2026] = {"year": 2026, "total": d["total"], "pol": d["pol"],
                                     "eng": d["eng"], "s1": d["s1"], "s2": d["s2"],
                                     "diff": d["diff"], "note": d.get("note", ""),
                                     "college": d["college"] or "", "ml": True}
                    ml_years.append(2026)
                    st = ystat.setdefault(2026, [d["total"], d["total"], 0])
                    st[2] += 1
                    break
        # 国家线：按该专业门类 + 该校实际执行的分区（BZONE_A 四校按 B 区）
        nat = {}
        if catn:
            c0 = max(catn.items(), key=lambda x: x[1])[0]
            mt = _school_meta().get(school, {})
            zone = _eff_ab(school, mt.get("ab", ""), mt.get("region", ""))
            for (y, c, a), t in _nat_map(db).items():
                if c == c0 and a == zone:
                    nat[y] = t
        gmax = cur.execute("SELECT MAX(year) FROM lines").fetchone()[0] or 0
        db.close()
        # 同 4 位族下其他可选方向的最新线（杭电查 0854 只命中中外合作中心 085400、
        # 主流方向 085404=325 等被隐藏案）：前端据此提示「另有 N 个方向线」
        alt = []
        for fk in sorted(f for f in fam if f and f != keep):
            rs = fam[fk]
            ym, names = {}, {}
            for r in rs:
                if r[1] and (r[0] not in ym or r[1] > ym[r[0]]):
                    ym[r[0]] = r[1]
                nm = clean_major(r[10])
                if nm:
                    names[nm] = names.get(nm, 0) + 1
            if ym:
                alt.append({"fam": fk, "major": (max(names, key=names.get) if names else fk),
                            "year": max(ym), "line": ym[max(ym)]})
        cols_used.discard("")
        # 序列出口：逐年补 low/high/n 区间；approx/stale/ml 口径提示（R1/R4/R5 案）
        hints = []
        if approx:
            hints.append("该校该族内无「%s」专业行，以下为同族（%s）其他专业最高线聚合，仅供量级参考"
                         % (major, keep))
        if ml_years:
            hints.append("标注 ml 的年份（%s）为 %s 门类校线（校基本线）口径，专业院线通常更高"
                         % ("、".join(str(y) for y in ml_years), code_q[:2]))
        ymax = max(by_year) if by_year else 0
        stale = bool(ymax and gmax and ymax <= gmax - 2)
        if stale:
            hints.append("序列最新年份停留在 %d 年（库内最新 %d 年），数据偏旧，近年门槛请以详情页为准"
                         % (ymax, gmax))
        series_out = []
        for y in sorted(by_year):
            p = by_year[y]
            st = ystat.get(y)
            if st:
                p["low"], p["high"], p["n"] = st[0], st[1], st[2]
            series_out.append(p)
        return self._json(200, {"series": series_out,
                                "national": nat, "code": keep,
                                # 展示族的数据来源学院：单一时前端标注（中外合作中心
                                # 冒充主流方向案），多个时提示拼合
                                "college": (next(iter(cols_used)) if len(cols_used) == 1 else ""),
                                "colleges": sorted(cols_used),
                                "families": sorted(f for f in fam if f),
                                "alt_families": alt,
                                "approx": approx, "stale": stale, "hints": hints})

    # ---------------- 择校推荐（全学科） ----------------
    def _majors_index(self, db):
        """专业索引：把 3928 种写法归并成约 1500 个专业组，构建一次常驻内存。"""
        if _CACHE.get("majors"):
            return _CACHE["majors"]
        cur = db.cursor()
        rows = cur.execute(
            "SELECT code, major, degree_type, COUNT(*) AS n FROM lines "
            "WHERE code IS NOT NULL AND code<>'' AND total>=150 AND total<=435 "
            "GROUP BY code, major, degree_type").fetchall()
        schools = {}
        for r in cur.execute("SELECT code, COUNT(DISTINCT school) AS ns FROM lines "
                             "WHERE total>=150 AND total<=435 AND code<>'' GROUP BY code"):
            k = norm_code(r["code"])
            if k:
                schools[k] = max(schools.get(k, 0), r["ns"])
        idx = {}
        for r in rows:
            k = norm_code(r["code"])
            if not k:
                continue
            e = idx.get(k)
            if not e:
                e = idx[k] = {"names": {}, "n": 0, "degs": {}}
            nm = clean_major(r["major"])
            if nm:
                e["names"][nm] = e["names"].get(nm, 0) + r["n"]
            e["n"] += r["n"]
            dg = (r["degree_type"] or "").strip()
            if dg:
                e["degs"][dg] = e["degs"].get(dg, 0) + r["n"]
        out = {}
        for k, e in idx.items():
            if not e["names"]:
                continue
            name = max(e["names"].items(), key=lambda x: x[1])[0]
            dg = (max(e["degs"].items(), key=lambda x: x[1])[0] if e["degs"]
                  else ("专硕" if len(k) == 4 else "学硕"))
            out[k] = {"code": k, "name": name, "deg": dg, "n": e["n"],
                      "schools": schools.get(k, 0), "menlei": MENLEI.get(k[:2], ""),
                      # 别名只留存包含关系的写法，滤掉库里串码的脏数据
                      # （如 125200 公共管理下混入的「会计（专业学位）」）
                      "aka": [x for x in sorted(e["names"], key=lambda y: -e["names"][y])
                              if x != name and (x in name or name in x)][:4]}
        _CACHE["majors"] = out
        return out

    def _code_variants(self, db, code):
        """库里所有归一化后等于 code 的原始写法（1253 -> ['1253','125300']）。
        4 位查询（专硕类别 0351/0854，学硕一级学科 0401/0501）额外归并同前缀
        6 位子码，否则搜 0351 查不到法律（非法学）035101、搜 0854 漏掉电子信息
        各方向、搜 0401 漏掉只按方向公布线的学校（西南大学失踪案）。
        反向不归并：直接查 6 位学硕码（120201 等）是独立二级学科。"""
        m = _CACHE.get("codes")
        if m is None:
            m = {}
            raw = set()
            for r in db.cursor().execute(
                    "SELECT DISTINCT code FROM lines WHERE code<>'' AND total>=150"):
                raw.add(r["code"])
            if os.path.exists(KY2026_DB):
                try:
                    kdb = sqlite3.connect("file:%s?mode=ro" % KY2026_DB, uri=True, timeout=10)
                    raw.update(x[0] for x in kdb.execute(
                        "SELECT DISTINCT code FROM ky_scores_2026 WHERE code<>''"))
                    kdb.close()
                except sqlite3.Error:
                    pass
            for cd in raw:
                k = norm_code(cd)
                if k:
                    m.setdefault(k, []).append(cd)
                if len(cd) >= 4 and cd[:4].isdigit() and cd[:4] != k:
                    m.setdefault("X" + cd[:4], []).append(cd)
            _CACHE["codes"] = m
        out = list(m.get(code, [code]))
        # 4 位查询全部归并同前缀 6 位子码：专硕类别（0351→035101/035102，
        # 否则搜 0351 查不到法律（非法学））；学硕一级学科同理（0401→040101 教育学
        # 原理，西南大学/东北师大等只按方向公布线的学校整体失踪案）。
        # 反向不归并：直接查 6 位学硕码（120201 会计学）不会带入同族其他二级学科。
        if len(code) == 4:
            for cd in m.get("X" + code, []):
                if cd not in out:
                    out.append(cd)
        return out

    def _major_vocab(self, db):
        """精确专业名词表（majors 索引 name+aka）：kw 里命中这些词时
        只按专业名匹配，避免学院名子串串行（XX教育学院 → kw=教育学 案）。"""
        if _CACHE.get("majvocab") is None:
            v = set()
            for e in self._majors_index(db).values():
                if e.get("name"):
                    v.add(e["name"])
                v.update(e.get("aka") or [])
            _CACHE["majvocab"] = {x for x in v if len(x) >= 2}
        return _CACHE["majvocab"]

    def _major_vocab_codes(self, db):
        """精确专业名词 → 代码族映射（R3 kw=应用心理串 0402 学硕/0771 理学案）：
        名称再像也可能是不同学科（应用心理 0454 专硕 vs 应用心理学 0402 学硕），
        文本匹配无法区分，必须叠加代码族前缀约束。"""
        if _CACHE.get("majvocabcodes") is None:
            m = {}
            for k, e in self._majors_index(db).items():
                if e.get("name"):
                    m.setdefault(e["name"], set()).add(k)
                for a in e.get("aka") or []:
                    if len(a) >= 2:
                        m.setdefault(a, set()).add(k)
            _CACHE["majvocabcodes"] = m
        return _CACHE["majvocabcodes"]

    def _kaoyan_majors(self):
        db = self._fenshu_db()
        if not db:
            return self._json(503, {"error": "数据未构建：请先运行 python build_fenshu.py"})
        idx = self._majors_index(db)
        qs = parse_qs(urlparse(self.path).query)
        kw = (qs.get("q") or [""])[0].strip().lower()
        ml = (qs.get("ml") or [""])[0].strip()
        deg = (qs.get("deg") or [""])[0].strip()
        limit = min(200, max(5, int((qs.get("limit") or ["40"])[0] or 40)))
        items = []
        for k, e in idx.items():
            if ml and not k.startswith(ml):
                continue
            if deg and e["deg"] != deg:
                continue
            if kw and kw not in (e["name"] + "".join(e["aka"]) + k).lower():
                continue
            items.append(e)

        def rank(e):
            nm = e["name"].lower()
            return (0 if (kw and nm == kw) else 1,
                    0 if (kw and nm.startswith(kw)) else 1,
                    -e["schools"], -e["n"])
        items.sort(key=rank)
        db.close()
        return self._json(200, {"total": len(items), "items": items[:limit],
                                "menlei": MENLEI})

    def _nat_lines(self, db, targets, cap):
        """反推每年的国家线，分 A/B 区：同年同专业同分区下出现次数最多的线值。
        库里约一半院校把国家线直接当院校线填入（2025 会计专硕 325 条里 159 条都是 194），
        不剔除会把大批学校误判成「线很低、很好考」。
        不分区会把 B 区校（甘肃政法 194）拿去和 A 区线比，造成误判。"""
        ph = ",".join("?" * len(targets))
        meta = _school_meta()
        cnt = {}
        for r in db.cursor().execute(
                "SELECT year, school, ab, total FROM lines WHERE code IN (" + ph + ") "
                "AND total>=150 AND total<=?", list(targets) + [cap]):
            z = _eff_ab(r["school"], r["ab"] or "",
                        meta.get(r["school"], {}).get("region", ""))
            key = (r["year"], z, r["total"])
            cnt[key] = cnt.get(key, 0) + 1
        best = {}
        for (y, z, t), c in cnt.items():
            k = (y, z)
            if k not in best or c > best[k][1]:
                best[k] = (t, c)
        out = {}
        for (y, z), (t, c) in best.items():
            if c >= (6 if z == "B区" else 12):  # B 区学校少，门槛放低
                out.setdefault(y, {})[z] = t
        return out

    def _kaoyan_recommend(self):
        db = self._fenshu_db()
        if not db:
            return self._json(503, {"error": "数据未构建：请先运行 python build_fenshu.py"})
        qs = parse_qs(urlparse(self.path).query)
        code = norm_code((qs.get("code") or [""])[0])
        if not code:
            return self._json(400, {"error": "缺少专业代码 code"})
        try:
            score = int(float((qs.get("score") or ["0"])[0]))
        except ValueError:
            score = 0
        if score <= 0:
            return self._json(400, {"error": "缺少预估分 score"})
        if score > 500:
            return self._json(400, {"error": "score 超出合理范围（满分最高 500）"})
        regions = [x for x in (qs.get("region") or [""])[0].split(",") if x]
        levels = [x for x in (qs.get("level") or [""])[0].split(",") if x]
        abf = (qs.get("ab") or [""])[0].strip()
        # region 列存的是省份，「B区/A区」不是省份值，直接传会静默返回空（X6 案）：
        # 把 A区/B区 词从 region 里提出来当 ab 筛选用
        if not abf and any(r in ("A区", "B区") for r in regions):
            abf = next(r for r in regions if r in ("A区", "B区"))
            regions = [r for r in regions if r not in ("A区", "B区")]
        # 目标校检索：杭电 085404 案——条目存在但排在截断线外被误判「漏推」，
        # 传 kw 时按校名过滤，直接验证目标校在不在池子里
        kw = (qs.get("kw") or [""])[0].strip()
        # 方向族过滤（R2-P0：0351 混排 035101/035102，非法学考生无过滤手段）：
        # fam=035101 只保留该 6 位族条目，报考资格类差异由用户显式选择
        famf = (qs.get("fam") or [""])[0].strip()
        topn = min(500, max(5, int((qs.get("size") or ["20"])[0] or 20)))

        cur = db.cursor()
        yrs = [r[0] for r in cur.execute(
            "SELECT DISTINCT year FROM lines ORDER BY year DESC LIMIT 3")]
        if not yrs:
            return self._json(503, {"error": "分数线库为空"})
        if os.path.exists(KY2026_DB):
            # 窗口 = 2026/2025/2024（掌上库并入后 2026 最新）；fenshu 自 round7b
            # 起也存了少量 2026 行，直接去重，否则窗口变 [2026,2026,2025] 丢 2024（Y1/Y5 案）
            yrs = [2026] + [y for y in yrs if y != 2026][:2]
        W = {}
        for i, y in enumerate(yrs):
            W[y] = [0.5, 0.3, 0.2][i]

        targets = self._code_variants(db, code)
        # 学硕门类大行兜底：不少自划线校学硕只公布「理学 07」门类校线，
        # norm_code 丢弃 2 位码导致 0701 查询整校漏掉（Y4 案：山大/川大/中南/吉大）。
        # 专硕类别（0252 等）的 2 位门类行是学硕线（02=经济学学硕），绝不能混入。
        if code and len(code) >= 4 and code[:4] not in _ZS_EXPAND4:
            ml2 = code[:2]
            if ml2.isdigit() and ml2 not in targets:
                targets.append(ml2)
        cap = max_line_of(code)
        natline = self._nat_lines(db, targets, cap)
        # 官方国家线（重建表 2021-2026 × 门类 × AB区）优先，反推众数仅作缺年兜底
        info = self._majors_index(db).get(code, {})
        cat = _nat_cat(code, info.get("deg", ""))
        nm = _nat_map(db)
        for (y, c, z), t in nm.items():
            if c == cat:
                natline.setdefault(y, {})[z] = t
        nsm = _nat_sub_map(db)
        ph = ",".join("?" * len(targets))
        # 下限按满分分档：300 分制（管综）B 区线可低至 130+，150 会丢 B 区管综行
        floor = 100 if cap <= 300 else 150
        sql = ("SELECT year, school, college, code, major, total, pol, eng, sub1, sub2,"
               " region, is985, is211, is_dbl, "
               "is_self, ab, school_type, note FROM lines "
               "WHERE total>=? AND total<=? AND code IN (" + ph +
               ") AND year>=? AND year<=?")
        args = [floor, cap] + list(targets) + [min(yrs), max(yrs)]
        if regions:
            sql += " AND region IN (" + ",".join("?" * len(regions)) + ")"
            args += regions
        rows = [dict(r) for r in cur.execute(sql, args).fetchall()]
        # 并入掌上 2026 线（year=2026，地区/AB/标签从 qing.schools 补）
        ky_rows = _ky2026_lines(targets, cap)
        if regions:
            ky_rows = [d for d in ky_rows if d["region"] in regions]
        # ab 筛选按「实际执行分区」：四所 BZONE_A 学校标签是 A 区但执行 B 区线，
        # 按标签筛会把它们的历史行吞掉
        if abf:
            rows = [r for r in rows
                    if _eff_ab(r["school"], r["ab"] or "", r["region"] or "") == abf]
            ky_rows = [d for d in ky_rows if d["ab"] == abf]
        for d in ky_rows:
            rows.append({"year": 2026, "school": d["school"], "college": d["college"],
                         "code": d["code"], "major": d["major"],
                         "total": d["total"], "pol": d["pol"], "eng": d["eng"],
                         "sub1": d["s1"], "sub2": d["s2"], "region": d["region"],
                         "is985": d["t985"], "is211": d["t211"], "is_dbl": d["dbl"],
                         "is_self": d["self"], "ab": d["ab"], "school_type": d["type"],
                         "note": d.get("note", "")})

        # 座位按 校+专业族 聚合（同学院不同专业不能混算）
        seat = {}
        for r in cur.execute("SELECT school, code, SUM(seats) FROM seats WHERE code IN ("
                             + ph + ") GROUP BY school, code", targets):
            if r[2]:
                k = (r[0], norm_code(r[1]))
                seat[k] = seat.get(k, 0) + r[2]

        # 分组键 = 学校+学院+专业族+年：同一学院下的不同专业（如 105101 内科学 vs
        # 105102 儿科学、055101 英语笔译 vs 055106 日语口译）线值不同，
        # 只按学院分组取 max 会张冠李戴（河北医大/上外/辽大案例）
        # 学院名挂牌/改名断卡归并（重邮「计算机科学与技术学院/人工智能学院」
        # 三年三写法断三卡案）：互为前缀时归并到最短前缀名
        coll_names = _collapse_colleges([r["college"] or "" for r in rows])
        coll, meta, maj, mlstat, spread, nfstat = {}, {}, {}, {}, {}, {}
        for r in rows:
            s = r["school"]
            if not s:
                continue
            y, c, t = r["year"], r["college"] or "", r["total"] or 0
            c = coll_names.get(c, c)
            # norm_code 丢弃 2 位门类码（返回 ""），而本查询的 targets 只会含
            # 所查专业族的写法 + 学硕兜底门类行，空键直接归到所查族（Y4 案）
            nc = norm_code(r["code"])
            f = nc or code
            mls = mlstat.setdefault((s, f), [0, 0])
            mls[1] += 1
            if not nc:
                mls[0] += 1   # 门类校线行（非专业院线）
            # 非全日制行统计：_is_nonfull 区分「本条非全线」与「本条全日制线、
            # 备注附带非全参考值」（合工大非全 199 冒充全日制、清华/南大/复旦
            # 只招非全 MPAcc 低线混入保组案——V4-P0；大工 085405 误报案）
            nfs = nfstat.setdefault((s, f), [0, 0])
            nfs[1] += 1
            if _is_nonfull(r.get("note") or "", r.get("major") or ""):
                nfs[0] += 1
            k = (s, c, f, y)
            # 保留该行单科与 note，供 natonly 判定（总分=国家线但单科不同 = 自划院线；
            # note 含「技术分」= 另设技术分线，也不算执行国家线——上外 354 案）
            if k not in coll or t > coll[k][0]:
                # 第 7 位记录该 max 行是否门类兜底行（R5：mlonly 两套口径案——
                # 混合行时门类行贡献了 max 但无任何标注）
                coll[k] = (t, r.get("pol"), r.get("eng"), r.get("sub1"), r.get("sub2"),
                           r.get("note") or "", not nc)
            sp = spread.setdefault((s, c, f, y), [None, None])
            if t:
                sp[0] = t if sp[0] is None else min(sp[0], t)
                sp[1] = t if sp[1] is None else max(sp[1], t)
            if r.get("major"):
                # 展示专业名优先取真实 6 位族行（R4：西财 major 被 12 门类
                # 兜底行抢先显示成「管理学」但 mlonly=false，口径自相矛盾案）；
                # 门类行只在无真实行时兜底（此时 mlonly=true，口径一致）
                if nc:
                    maj[(s, f)] = r["major"]
                elif (s, f) not in maj:
                    maj[(s, f)] = r["major"]
            if s not in meta:
                meta[s] = {"region": r["region"] or "", "ab": r["ab"] or "",
                           "t985": r["is985"], "t211": r["is211"],
                           "dbl": r["is_dbl"], "self": r["is_self"],
                           "type": r["school_type"] or ""}
        sch = {}
        for (s, c, f, y), v in coll.items():
            sch.setdefault((s, f), {"cols": {}})["cols"].setdefault(y, {})[c] = v

        items = []
        for (s, fam), d in sch.items():
            m = meta.get(s, {})
            if levels:
                hit = False
                for L in levels:
                    if L == "985" and m.get("t985"):
                        hit = True
                    elif L == "211" and m.get("t211"):
                        hit = True
                    elif L == "双一流" and m.get("dbl"):
                        hit = True
                    elif L == "双非" and not (m.get("t985") or m.get("t211") or m.get("dbl")):
                        hit = True
                    elif L == "自划线" and m.get("self"):
                        hit = True
                if not hit:
                    continue
            # 只有「高于国家线」的年份才反映该校的选拔强度：等于国家线意味着未单独划线，
            # 把它计入加权会把所有学校拉平到国家线附近（2025 年 325 所学校里 159 所都是 194）。
            allv, real, naty = {}, {}, []
            subinfo = {}
            tech = False
            # 按该校实际执行的分区取国家线（BZONE_A 四校地理在 A 区但执行 B 区线）
            zone_s = "B区" if (s in BZONE_A_SCHOOLS or m.get("ab") == "B区") else "A区"
            for y, cmap in d["cols"].items():
                vals = [v[0] for v in cmap.values() if v[0]]
                if not vals:
                    continue
                allv[y] = max(vals)
                subinfo[y] = max(cmap.values(), key=lambda v: v[0] or 0)[1:]
                nly = natline.get(y, {})
                nl = nly.get(zone_s) or nly.get("A区") or 0
                # 「执行国家线」须总分与单科同时等于国家线：武大 035102 2025 总分 323
                # 恰等于国家线，但单科 55/55/85/85 ≠ 国家线 40/40/60/60，是自划院线，
                # 只比总分会把它误剔（X3 案）。管综（300 制）无政治线，比外语。
                ns = nsm.get((y, cat, zone_s)) or nsm.get((y, cat, "A区"))
                sb = subinfo[y]
                subdiff = False
                if ns and sb:
                    a1 = sb[1] if fam in MGMT_CODES else sb[0]
                    a2 = sb[2]
                    if a1 not in (None, 0) and ns[0] and a1 != ns[0]:
                        subdiff = True
                    if a2 not in (None, 0) and ns[1] and a2 != ns[1]:
                        subdiff = True
                # 总分=国家线但另设「技术分」线（上外 2026 各方向 354+技术分 375~421
                # 被当执行国家线剔除案）：等于有单独划线要求，计入选拔强度
                if len(sb) > 4 and sb[4] and "技术分" in sb[4]:
                    subdiff = True
                    tech = True
                # 自划线校可以划得比国家线低（人大 MBA 2024=135 < 国家线 162），
                # 这是真实校线不是「执行国家线」，必须计入选拔强度
                if allv[y] > nl or (m.get("self") and allv[y] != nl) \
                        or (allv[y] == nl and subdiff):
                    real[y] = allv[y]
                else:
                    naty.append(y)
            if not allv:
                continue
            natonly = not real
            src = real if real else allv
            ys = sorted(src)
            if natonly:
                # 全按国家线的学校：数据停留旧年时用旧国家线会系统性高估门槛
                # （南方医科等 78 校数据停 2024 按旧线 273、2026 国家线已降至 264 案）。
                # 优先按最新一年国家线参考；数据偏旧仍由风险文案提示
                lw = (natline.get(max(yrs), {}).get(zone_s)
                      or natline.get(max(yrs), {}).get("A区") or src[ys[-1]])
            else:
                ws = sum(W.get(y, 0.1) for y in ys)
                lw = int(round(sum(src[y] * W.get(y, 0.1) for y in ys) / ws))
            margin = score - lw
            pct = round(margin * 100.0 / lw, 1) if lw else 0.0
            risks = []
            # 全部年份行都是 2 位门类校线行（08 工学/05 文学等）时：
            # 线值是校基本线而非本专业院线（清华 0812「冲 margin 0」误导案），
            # 标注口径，分组不变
            mlc, mlt = mlstat.get((s, fam), (0, 0))
            mlonly = bool(mlt and mlc == mlt)
            if mlonly:
                risks.append("该校仅公布门类校线（校基本线），非本专业院线，实际院线通常更高")
            # 混合行：部分年份的 max 来自门类兜底行（华科/西交 0812 一半标
            # mlonly 一半不标案）——同样必须口径提示
            mlmax = any(len(v) > 6 and v[6]
                        for cmap in d["cols"].values() for v in cmap.values())
            if mlmax and not mlonly:
                risks.append("部分年份线值为门类校线（校基本线）口径，专业院线通常更高")
            # 全日制/非全口径（V4-P0：合工大非全 199 被当全日制线、清华/南大/复旦
            # 只招非全 MPAcc 以 179~205 低线混入保组误导全日制考生）：
            # 全部行都是非全 → 整条标记 nonfull；部分行非全 → 风险提示
            nfc, nft = nfstat.get((s, fam), (0, 0))
            nonfull = bool(nft and nfc == nft)
            if nonfull:
                risks.append("该校该专业分数线为非全日制口径（仅招非全或本条为非全方向），"
                             "全日制考生不可按此参考")
            elif nfc:
                risks.append("该校同专业含非全日制方向线（非全线通常远低于全日制线），"
                             "本条取最高值，口径详见备注/详情页")
            # 4 位校线族口径提示：该校存在更细的 6 位方向族时，4 位族（校线/大类线）
            # 只是最低资格线，方向院线通常更高（北师大校线 346 vs 教育学原理院线 362，
            # 360 分按校线误判「冲 margin 14」案）
            if fam == code and len(code) == 4 and any(
                    len(x) == 6 and x[:4] == code for (ss, x) in sch if ss == s):
                risks.append("该校按专业方向公布院线，此条为校/大类基本线口径，方向院线通常更高（详见详情页）")
            if tech:
                risks.append("该校按总分+技术分双线划线，技术分要求（见备注）通常远高于总分线，不可只按总分评估")
            # 同年同学院多方向极差提示（同济金融 2026 同院 324/385 两方向差 61 分、
            # 取 max 后算出「涨 50 分」惊悚结论案）
            spmax = max((v[1] - v[0] for (ss, cc, ff, yy), v in spread.items()
                         if ss == s and ff == fam and v[0] is not None), default=0)
            if spmax >= 10:
                risks.append("同年同学院存在多个方向线（极差 %d 分），本条取最高值，低分方向见详情页"
                             % spmax)
            if natonly:
                risks.append("历年复试线均执行国家线（未单独划线），按最新一年（%d）线值参考"
                             % ys[-1])
                if ys[-1] < max(yrs):
                    risks.append("该校分数线数据停留在 %d 年（缺 %s 年数据），参考线偏旧"
                                 % (ys[-1], "、".join(str(y) for y in yrs if y > ys[-1])))
            elif naty:
                risks.append("%d 年执行国家线（%s），已排除，按单独划线的 %d 年计算"
                             % (len(naty), "、".join(str(y) for y in naty), len(ys)))
            if len(ys) == 1 and not natonly:
                risks.append("只有 %d 年单独划线数据，波动风险大" % ys[0])
            if m.get("self"):
                risks.append("自划线院校，校线自主划定，年际波动通常大于国家线")
            if len(ys) == 1:
                risks.append("仅 %d 年可用数据，参考性有限" % ys[0])
            else:
                # 拼合守卫：序列每年取的是跨学院 max，若各年 max 落在不同学院/方向，
                # 涨跌幅没有可比性（西电 085404 计科院315→卓越大湾区355→长三角340 串院案），
                # 改写为拼合提示，不报具体涨降分
                topcols = set()
                for y in ys:
                    cmap = d["cols"].get(y, {})
                    if cmap:
                        topcols.add(max(cmap, key=lambda c: cmap[c][0] or 0))
                topcols.discard("")
                a, b = src[ys[0]], src[ys[-1]]
                if len(topcols) > 1:
                    risks.append("各年线值来自不同学院/方向（%s），序列拼合仅供量级参考，报考需落到具体学院"
                                 % "、".join(sorted(topcols)))
                elif b - a >= 10:
                    risks.append("分数线上升：%d→%d，涨 %d 分" % (a, b, b - a))
                elif a - b >= 10:
                    risks.append("分数线下降：%d→%d，降 %d 分" % (a, b, a - b))
            if m.get("ab") == "B区":
                risks.append("B 区院校，国家线通常低于 A 区 2–10 分")
            if any(k in s for k in _MIL_SCHOOLS):
                # 军校按军队计划招生，普通统考生不能按此报考（陆军/海军/空军
                # 工程大学混入 0854 保组案）
                risks.append("军校/军队单位主要按军队计划招生，普通统考生报考资格须另行核实")
            ncol = len([x for x in d["cols"].get(ys[-1], {}) if x])
            if ncol >= 3:
                risks.append("该校该专业 %d 个学院分别划线，报考需落到具体学院" % ncol)
            st = seat.get((s, fam))
            if st and st <= 10:
                risks.append("拟招 %d 人，名额很小" % st)
            if st and ncol >= 2:
                # 名额按 校+专业族 合计，但展示线只对应其中一个学院
                # （R2 北大 035101 line=357 对应法学院 80 人、seats=123 含深研院案）
                risks.append("拟招 %d 人为该校该专业各学院合计，展示线值对应学院的名额见详情页" % st)
            tags = []
            if m.get("t985"):
                tags.append("985")
            if m.get("t211"):
                tags.append("211")
            if m.get("dbl"):
                tags.append("双一流")
            # 名校走国家线时，复试线不构成有效门槛（过线人数远超计划，实际录取分显著更高），
            # 用徽章+风险文案提示，但不改变分组——按线差该在哪组就在哪组
            # （旧设计 forced=chong 强制挪组：同线同 margin 的学校因是否名校分进不同组、
            #  国家线名校霸屏冲组首屏，W1/W3/W4/W5 四画像分组倒挂案）。
            elite = bool(tags)
            if natonly and elite:
                risks.append("名校按国家线复试，通常因为过线人数远超计划，实际录取分要查拟录取名单")
            # forced 仅作前端「线无门槛」徽章标记，不参与分组与排序
            forced = True if (natonly and elite) else None
            items.append({
                "school": s, "fam": fam, "major": maj.get((s, fam), ""),
                "region": m.get("region", ""), "ab": m.get("ab", ""),
                "type": m.get("type", ""), "tags": tags, "self": m.get("self", 0),
                "line": lw, "margin": margin, "pct": pct, "nyear": len(ys),
                "natonly": natonly, "forced": forced, "mlonly": mlonly,
                "nonfull": nonfull,
                # series 展示全部年份（含执行国家线年被排除的年份，标 nat=true），
                # 否则推荐页序列缺年、与 trend 接口互相矛盾（华中师大漏 2025=341 案）
                "series": [{"y": y, "line": allv[y], "nat": (y in naty)}
                           for y in sorted(allv)],
                "risks": risks, "seats": st,
            })

        if kw:
            items = [it for it in items if kw in it["school"]]
        if famf:
            items = [it for it in items if it["fam"] == famf]
        groups = {"chong": [], "wen": [], "bao": []}
        for it in items:
            k = "chong" if it["pct"] < 5 else ("wen" if it["pct"] < 12 else "bao")
            groups[k].append(it)
        # 分组严格按线差（pct）；中传类「名校执行国家线」靠 topn + 自然落组
        # 保持可见（原 forced 压队尾被截断的中传消失案，与 forced 挪组的分组
        # 倒挂案，两端平衡后的最终形态）。
        # 三组统一 pct 升序：冲组把「线高于我最多」（真正的冲）放最前
        # （旧 -pct 让冲组前 100 全是低于考生 10+ 分的学校，真冲校被截断藏尾，
        #  V2@310 三组无 line≥310 案）；组间边界连续（chong 尾≈5 → wen 头≈5 → bao 头≈12）
        for k in groups:
            groups[k].sort(key=lambda x: x["pct"])
        raw = {k: len(v) for k, v in groups.items()}
        # 分页此前被忽略、每组硬封顶（稳组 475 所只能看前 100 案）
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        for k in groups:
            groups[k] = groups[k][(page - 1) * topn: page * topn]

        info = self._majors_index(db).get(code, {})
        db.close()
        # 国家线参照 + 下限警示：低于 B 区线 = 过不了任何区国家线；低于 A 区 = 只能报 B 区
        nat_ref, below_a, below_line = None, False, False
        if cat:
            ys_a = [y for (y, c, z) in nm if c == cat and z == "A区"]
            if ys_a:
                y0 = max(ys_a)
                a_tot = nm.get((y0, cat, "A区"))
                b_tot = nm.get((y0, cat, "B区"))
                nat_ref = {"year": y0, "category": cat, "a": a_tot, "b": b_tot}
                if b_tot and score < b_tot:
                    below_line = True
                # below_a 与 below_line 互斥：低于 B 区线时只报 below_line
                if a_tot and score < a_tot and not below_line:
                    below_a = True
        # 保组结构性为空（国家线地板）时的引导文案：分数高于最新国家线不足 12%
        # 时按线差没有任何学校能构成保底（V1@345 金融、V3@360 教育学 bao=0 案）
        hints = []
        # 分数低于国家线时的引导（R2 315 分 582 所全塞冲组零文案案、
        # R3 below_line/below_a 时 hints 为空案）：最需要引导的考生不能零提示
        if below_line and nat_ref and nat_ref.get("b"):
            hints.append("您的分数低于 %d 年 B 区国家线（%d 分），按规则无法过线，"
                         "下列学校数据仅供参考，建议以次年国家线为基准重新评估"
                         % (nat_ref["year"], nat_ref["b"]))
        elif below_a and nat_ref and nat_ref.get("a"):
            hints.append("您的分数低于 %d 年 A 区国家线（%d 分）：A 区院校不能进复试，"
                         "可重点关注 B 区院校（B 区线 %s 分），或加 ab 参数只看 B 区（&ab=B区）"
                         % (nat_ref["year"], nat_ref["a"], nat_ref.get("b") or "—"))
        # 报考资格类方向族提示（R2-P0：035101/035102 资格差异无提示案）
        if code == "0351":
            hints.append("法律（非法学）035101 与法律（法学）035102 报考资格不同"
                         "（本科非法学专业通常只能报 035101），可加 fam 参数过滤"
                         "（&fam=035101 或 &fam=035102）")
        if raw.get("bao") == 0 and nat_ref:
            zref = nat_ref.get("b") if abf == "B区" else nat_ref.get("a")
            zname = "B区" if abf == "B区" else "A区"
            if zref and 0 < (score - zref) < zref * 0.12:
                hints.append("保组为空：您的分数高于 %d 年%s国家线（%d 分）不足 12%%，"
                             "按线差没有学校构成保底；可关注稳组中 pct 较大（线差更宽）"
                             "的学校作为相对稳妥项" % (nat_ref["year"], zname, zref))
        return self._json(200, {
            "code": code, "name": info.get("name", code), "deg": info.get("deg", ""),
            "menlei": info.get("menlei", ""), "score": score,
            "years": yrs, "counts": raw,
            "shown": {k: len(v) for k, v in groups.items()},
            "bands": groups,
            # 分组口径说明（R2/R4：超线 16 分仍归「冲」观感反直觉案）
            "bands_rule": "冲：线差 pct<5%；稳：5%≤pct<12%；保：pct≥12%"
                          "（pct=（你的分数−该校参考线）/参考线，参考线为近年加权）",
            "national_ref": nat_ref, "below_a": below_a, "below_line": below_line,
            "hints": hints,
        })

    def _kaoyan_school(self):
        db = self._fenshu_db()
        if not db:
            return self._json(503, {"error": "数据未构建：请先运行 python build_fenshu.py"})
        qs = parse_qs(urlparse(self.path).query)
        school = (qs.get("school") or [""])[0].strip()
        code = norm_code((qs.get("code") or [""])[0])
        if not school:
            return self._json(400, {"error": "缺少 school"})
        cur = db.cursor()
        targets = self._code_variants(db, code) if code else []
        # 学硕门类大行兜底（同 recommend，Y4 案）：川大/中南/吉大等校 0701 只有
        # 「理学 07」校线行，不兜底则 kaoyan/school 返回空 colleges
        if code and len(code) >= 4 and code[:4] not in _ZS_EXPAND4:
            ml2 = code[:2]
            if ml2.isdigit() and ml2 not in targets:
                targets.append(ml2)
        cond = ""
        if targets:
            cond = " AND code IN (" + ",".join("?" * len(targets)) + ")"
        cap_s = max_line_of(code) if code else 435
        floor_s = 100 if cap_s <= 300 else 150
        rows = [dict(r) for r in cur.execute(
            "SELECT year, college, major, code, total, pol, eng, sub1, sub2, note "
            "FROM lines WHERE school=? AND total>=? AND total<=? " + cond +
            " ORDER BY year DESC, total DESC",
            [school, floor_s, cap_s] + list(targets)).fetchall()]
        # 并入掌上 2026：详情页此前缺 2026，与查询页/趋势页同一专业两个答案
        for d in _ky2026_lines(targets if targets else None,
                               cap=max_line_of(code) if code else 500,
                               school=school):
            rows.append({"year": 2026, "college": d["college"], "major": d["major"],
                         "code": d["code"], "total": d["total"], "pol": d["pol"],
                         "eng": d["eng"], "sub1": d["s1"], "sub2": d["s2"],
                         "note": d.get("note", "")})
        seat = {}
        if targets:
            for r in cur.execute(
                    "SELECT college, code, seats FROM seats WHERE school=? AND code IN ("
                    + ",".join("?" * len(targets)) + ")", [school] + list(targets)):
                seat[(r["college"] or "", norm_code(r["code"]))] = r["seats"]
        db.close()

        # 分组键 = 学院+专业族+专业写法（含方向）：同学院不同专业线值不同
        # （河北医大 1051 内科学/儿科学混成一张卡的案例），按族拆开，每张卡一个专业；
        # 方向写进拆卡键后，北外「英语笔译（01)/(02)」这类不同年份绑不同方向的
        # 假波动（397→351→376）拆成各自连续的方向卡（V5 案）。
        # 学院名挂牌/改名互为前缀时归并最短前缀（重邮断卡案）
        coll_names = _collapse_colleges(
            [("不区分院系" if (r["college"] or "不区分院系") == "未区分院系"
              else (r["college"] or "不区分院系")) for r in rows])
        cols = {}
        for r in rows:
            c = r["college"] or "不区分院系"
            if c == "未区分院系":   # 同一含义两种写法会拆卡断趋势（X5 案）
                c = "不区分院系"
            c = coll_names.get(c, c)
            f = norm_code(r["code"]) or code   # 2 位门类行归到所查族（Y4 案）
            if f in MED1051_OLD2NEW and (r["year"] or 0) <= 2020:
                f = MED1051_OLD2NEW[f]
            mj0 = r["major"] or ""
            for pfx in ("（专业学位）", "(专业学位)"):
                if mj0.startswith(pfx):
                    mj0 = mj0[len(pfx):]
                    break
            # note 以方向编号开头（「（02）政治文献翻译」）：方向并入拆卡键，
            # 否则同卡不同年份绑不同方向，趋势呈假波动。
            # 不加空格直接拼接——ky2026 行的方向本就无空格缀在 major 后
            # （「英语笔译（01）高级人文翻译」），加空格会让同方向的 2026 行
            # 与 2024/2025 行拆成两张卡（北外 376 断卡案）；
            # major 已含同方向（ky 行 remark 已拼入）时不重复追加
            md = re.match(r"^[（(]\d{1,2}[）)]\s*[^；;，,、（(]{1,20}", r["note"] or "")
            if md and md.group(0).strip() not in mj0:
                mj0 = mj0 + md.group(0).strip()
            r["_mj"] = mj0
            r["_ml"] = not norm_code(r["code"])   # 2 位门类校线行（05/08 等）
            # 分组键用方向编号归一键，显示名仍用各行原始写法（_mj）
            d = cols.setdefault((c, f, _dir_key(mj0)), {"rows": [], "seats": 0})
            d["rows"].append(r)
            if not d["seats"]:
                d["seats"] = seat.get((r["college"] or "", f)) or 0

        def _pt(r):
            return {"year": r["year"], "total": r["total"], "pol": r["pol"],
                    "eng": r["eng"], "s1": r["sub1"], "s2": r["sub2"],
                    "note": r["note"] or "", "code": r["code"]}

        out = []
        for (c, f, _mj0), d in cols.items():
            by_year = {}
            for r in d["rows"]:
                by_year.setdefault(r["year"], []).append(r)
            series, extras = {}, {}
            for y, rs in by_year.items():
                # 同年多行：方向线并存场景（中南财035102 普通321/涉外331/仲裁334案）。
                # 主卡优先放「无方向后缀」行（其专业名是其余行专业名的前缀），
                # 其余方向行拆成独立卡，避免 max 塌缩只显示一个方向、其余静默丢失
                cands = [r for r in rs
                         if all(r["_mj"] == o["_mj"] or o["_mj"].startswith(r["_mj"])
                                for o in rs)]
                main = max(cands or rs, key=lambda x: x["total"] or 0)
                series[y] = _pt(main)
                for r in rs:
                    if r is not main and r["_mj"] != main["_mj"]:
                        slot = extras.setdefault(r["_mj"], {})
                        if y not in slot or (r["total"] or 0) > (slot[y]["total"] or 0):
                            slot[y] = _pt(r)
            major = d["rows"][0]["_mj"]
            rem = {r["_mj"] for r in d["rows"]
                   if r["_mj"] != major and r["_mj"].startswith(major)}
            # 全组仅一个方向写法且未发生拆卡时，卡名直接带方向
            # （西政国际法学院「（01）涉外律师（02）国际商法与争端解决」方向信息案），
            # series 保持连续不断档
            if len(rem) == 1 and not extras:
                major = rem.pop()
            card = {"college": c, "major": major, "code": f,
                    "seats": d["seats"],
                    "series": [series[y] for y in sorted(series)]}
            if d["rows"] and all(r["_ml"] for r in d["rows"]):
                # 整卡都是 2 位门类校线行（05 文学/08 工学等校基本线），
                # 标注口径防止被当专业院线（川大/南大 0501、西交 0812 案）
                card["scope"] = "门类校线（校基本线，非本专业院线，院线通常更高）"
            out.append(card)
            for mj, pts in extras.items():
                out.append({"college": c, "major": mj, "code": f, "seats": 0,
                            "series": [pts[y] for y in sorted(pts)]})
        out.sort(key=lambda x: -max([s["total"] or 0 for s in x["series"]] or [0]))
        return self._json(200, {"school": school, "code": code, "colleges": out})

    # ---------------- 招生目录官方数据（zsml.sqlite 只读） ----------------
    # 主源：研招网招生目录官方快照 xlsx（构建招生目录.py 入库，2024 完整版，
    #       17.4 万行 / 877 单位 / 1335 专业 / 3.7 万专业-单位关系）。
    # 备选源：yzw.sqlite（采集研招网.py 直连 yz.chsi.com.cn，免登录每查询仅前 10 条）。
    # 字段口径：zhx=自划线, bs=有博士点, syl=有双一流学科, yjsy=有研究生院, pjxg=第四轮学科评估。
    def _yzw_db(self):
        if not os.path.exists(YZW_DB):
            return None
        db = sqlite3.connect("file:%s?mode=ro" % YZW_DB, uri=True, timeout=10)
        db.row_factory = sqlite3.Row
        return db

    def _yzw_meta(self):
        db = self._yzw_db()
        if not db:
            return self._json(503, {"error": "研招网数据库缺失（数据/yzw.sqlite）"})
        cur = db.cursor()
        def one(sql, args=()):
            try:
                return cur.execute(sql, args).fetchone()[0]
            except Exception:
                return 0
        meta = {
            "year": YZW_YEAR,
            "majors": one("SELECT COUNT(*) FROM majors"),
            "schools": one("SELECT COUNT(DISTINCT dwdm) FROM schools"),
            "major_school_pairs": one("SELECT COUNT(*) FROM schools"),
            "plans": one("SELECT COUNT(*) FROM plans"),
            "years": [YZW_YEAR],
        }
        db.close()
        return self._json(200, meta)

    def _yzw_schools(self):
        """院校库：按省市/层次/关键词聚合招生单位（2027 研招网官方目录）。"""
        db = self._yzw_db()
        if not db:
            return self._json(503, {"error": "研招网数据库缺失（数据/yzw.sqlite）"})
        qs = parse_qs(urlparse(self.path).query)
        prov = (qs.get("prov") or [""])[0].strip()
        level = (qs.get("level") or [""])[0].strip()   # 985/双一流/自划线/博士点
        kw = (qs.get("kw") or [""])[0].strip()
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        size = min(100, max(10, int((qs.get("size") or ["20"])[0] or 20)))
        where, args = ["1=1"], []
        if prov and prov != "全部":
            where.append("s.szss=?"); args.append(prov)
        if level == "985":
            where.append("s.dwdm IN (%s)" % ",".join("?" * len(YZW_985)))
            args += list(YZW_985)
        elif level == "双一流": where.append("s.syl='1'")
        elif level == "自划线": where.append("s.zhx='1'")
        elif level == "博士点": where.append("s.bs='1'")
        if kw:
            where.append("(s.dwmc LIKE ? OR s.dwdm LIKE ?)")
            args += ["%" + kw + "%", "%" + kw + "%"]
        sql_where = " WHERE " + " AND ".join(where)
        cur = db.cursor()
        total = cur.execute(
            "SELECT COUNT(*) FROM (SELECT 1 FROM schools s" + sql_where +
            " GROUP BY s.dwdm)", args).fetchone()[0]
        rows = cur.execute(
            "SELECT s.dwdm, s.dwmc, MAX(s.szss) AS prov, MAX(s.zhx) AS zhx,"
            " MAX(s.bs) AS bs, MAX(s.syl) AS syl,"
            " COUNT(DISTINCT s.zydm) AS major_count"
            " FROM schools s" + sql_where +
            " GROUP BY s.dwdm, s.dwmc"
            " ORDER BY major_count DESC, s.dwmc LIMIT ? OFFSET ?",
            args + [size, (page - 1) * size]).fetchall()
        provs = [r[0] for r in cur.execute(
            "SELECT DISTINCT szss FROM schools WHERE szss!='' ORDER BY szss")]
        items = [{"dwdm": r["dwdm"], "dwmc": r["dwmc"], "prov": r["prov"],
                  "major_count": r["major_count"], "tags": _yzw_tags(r),
                  "logo": _logo_url(r["dwmc"])}
                 for r in rows]
        db.close()
        return self._json(200, {"total": total, "page": page, "size": size,
                                "items": items, "provs": provs})

    def _yzw_school_detail(self):
        """院校详情：某单位开设的全部专业（含学科评估/院系/学习方式）。"""
        db = self._yzw_db()
        if not db:
            return self._json(503, {"error": "旧 2024 快照已停用，2027 最新目录待采集（需研招网登录态）"})
        qs = parse_qs(urlparse(self.path).query)
        dwdm = (qs.get("dwdm") or [""])[0].strip()
        if not dwdm:
            return self._json(400, {"error": "缺少 dwdm"})
        cur = db.cursor()
        sch = cur.execute(
            "SELECT dwdm, MAX(dwmc) dwmc, MAX(szss) prov,"
            " MAX(zhx) zhx, MAX(bs) bs, MAX(syl) syl"
            " FROM schools WHERE dwdm=? GROUP BY dwdm", (dwdm,)).fetchone()
        if not sch:
            db.close()
            return self._json(404, {"error": "未找到该单位"})
        majors = cur.execute(
            "SELECT s.zydm, s.xwlx, m.zymc, m.mldm, m.mlmc, m.yjxkdm, m.yjxkmc,"
            " (SELECT GROUP_CONCAT(p2.yxsmc, '、') FROM (SELECT DISTINCT yxsmc FROM plans"
            "   WHERE dwdm=s.dwdm AND zydm=s.zydm AND yxsmc!='' LIMIT 6) p2) AS yxs,"
            " (SELECT GROUP_CONCAT(DISTINCT p3.xxfs) FROM plans p3"
            "   WHERE p3.dwdm=s.dwdm AND p3.zydm=s.zydm) AS xxfs_set,"
            " (SELECT p4.nzsrsstr FROM plans p4"
            "   WHERE p4.dwdm=s.dwdm AND p4.zydm=s.zydm AND p4.nzsrsstr!='' LIMIT 1) AS seats"
            " FROM schools s LEFT JOIN majors m ON m.zydm=s.zydm"
            " WHERE s.dwdm=?"
            " ORDER BY s.xwlx DESC, s.zydm", (dwdm,)).fetchall()
        db.close()
        xxfs_map = {"1": "全日制", "2": "非全日制"}
        items = []
        for r in majors:
            xxfs_set = "、".join(xxfs_map.get(x, x) for x in (r["xxfs_set"] or "").split(",") if x)
            items.append({
                "zydm": r["zydm"], "zymc": r["zymc"] or "", "mldm": r["mldm"], "mlmc": r["mlmc"],
                "yjxkdm": r["yjxkdm"], "yjxkmc": r["yjxkmc"],
                "deg": "专硕" if r["xwlx"] == "zyxw" else "学硕",
                "yxsmc": r["yxs"] or "", "xxfs": xxfs_set,
                "seats": r["seats"] or "",
                "pjxg": "",
                "plan_ready": True,
            })
        return self._json(200, {
            "dwdm": sch["dwdm"], "dwmc": sch["dwmc"], "prov": sch["prov"],
            "logo": _logo_url(sch["dwmc"]),
            "tags": _yzw_tags(sch),
            "majors": items})

    def _yzw_majors(self):
        """专业库：按门类/学位类型/关键词查专业。"""
        db = self._yzw_db()
        if not db:
            return self._json(503, {"error": "旧 2024 快照已停用，2027 最新目录待采集（需研招网登录态）"})
        qs = parse_qs(urlparse(self.path).query)
        mldm = (qs.get("mldm") or [""])[0].strip()
        yjxkdm = (qs.get("yjxkdm") or [""])[0].strip()
        xwlx = (qs.get("xwlx") or [""])[0].strip()      # xs/zyxw
        kw = (qs.get("kw") or [""])[0].strip()
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        size = min(100, max(10, int((qs.get("size") or ["20"])[0] or 20)))
        where, args = ["1=1"], []
        if xwlx in ("xs", "zyxw"):
            where.append("m.xwlx=?"); args.append(xwlx)
        if mldm:
            where.append("m.mldm=?"); args.append(mldm)
        if yjxkdm:
            where.append("m.yjxkdm=?"); args.append(yjxkdm)
        if kw:
            where.append("(m.zymc LIKE ? OR m.zydm LIKE ?)")
            args += ["%" + kw + "%", "%" + kw + "%"]
        sql_where = " WHERE " + " AND ".join(where)
        cur = db.cursor()
        total = cur.execute("SELECT COUNT(*) FROM majors m" + sql_where, args).fetchone()[0]
        rows = cur.execute(
            "SELECT m.zydm, m.zymc, m.mldm, m.mlmc, m.yjxkdm, m.yjxkmc, m.xwlx,"
            " (SELECT COUNT(DISTINCT r.dwdm) FROM schools r WHERE r.zydm=m.zydm) AS school_count"
            " FROM majors m" + sql_where +
            " ORDER BY school_count DESC, m.zydm LIMIT ? OFFSET ?",
            args + [size, (page - 1) * size]).fetchall()
        tree = {}
        for r in cur.execute(
                "SELECT mldm, mlmc, yjxkdm, yjxkmc, COUNT(*) n FROM majors"
                " WHERE xwlx='xs' GROUP BY mldm, yjxkdm ORDER BY mldm, yjxkdm"):
            d = tree.setdefault(r["mldm"], {"mldm": r["mldm"], "mlmc": r["mlmc"], "children": []})
            d["children"].append({"dm": r["yjxkdm"], "mc": r["yjxkmc"], "n": r["n"]})
        zyly = [{"dm": r["yjxkdm"], "mc": r["yjxkmc"], "n": r["n"]} for r in cur.execute(
            "SELECT yjxkdm, yjxkmc, COUNT(*) n FROM majors WHERE xwlx='zyxw'"
            " GROUP BY yjxkdm ORDER BY yjxkdm")]
        items = []
        for r in rows:
            groups = {}
            for dwdm, yxsdm, xxfs, sstr, n in cur.execute(
                    "SELECT dwdm, yxsdm, xxfs, nzsrsstr, nzsrs FROM plans WHERE zydm=?",
                    (r["zydm"],)):
                groups.setdefault((dwdm, yxsdm, xxfs), []).append((sstr, n))
            seats_sum = sum(_group_seats(v) for v in groups.values())
            items.append({"zydm": r["zydm"], "zymc": r["zymc"], "mldm": r["mldm"], "mlmc": r["mlmc"],
                          "yjxkdm": r["yjxkdm"], "yjxkmc": r["yjxkmc"],
                          "deg": "专硕" if r["xwlx"] == "zyxw" else "学硕",
                          "school_count": r["school_count"], "seats_sum": seats_sum})
        db.close()
        return self._json(200, {"total": total, "page": page, "size": size,
                                "items": items, "tree": list(tree.values()), "zyly": zyly})

    def _yzw_major_detail(self):
        """专业详情：某专业的全部招生单位（可按省市过滤）。"""
        db = self._yzw_db()
        if not db:
            return self._json(503, {"error": "旧 2024 快照已停用，2027 最新目录待采集（需研招网登录态）"})
        qs = parse_qs(urlparse(self.path).query)
        zydm = (qs.get("zydm") or [""])[0].strip()
        prov = (qs.get("prov") or [""])[0].strip()
        if not zydm:
            return self._json(400, {"error": "缺少 zydm"})
        cur = db.cursor()
        mj = cur.execute(
            "SELECT zydm, zymc, mldm, mlmc, yjxkdm, yjxkmc, xwlx FROM majors"
            " WHERE zydm=? LIMIT 1", (zydm,)).fetchone()
        if not mj:
            db.close()
            return self._json(404, {"error": "未找到该专业"})
        where = "s.zydm=?"
        args = [zydm]
        if prov and prov != "全部":
            where += " AND s.szss=?"; args.append(prov)
        rows = cur.execute(
            "SELECT s.dwdm, MAX(s.dwmc) dwmc, MAX(s.szss) prov,"
            " MAX(s.zhx) zhx, MAX(s.bs) bs, MAX(s.syl) syl"
            " FROM schools s WHERE " + where +
            " GROUP BY s.dwdm ORDER BY prov, dwmc", args).fetchall()
        provs = [r[0] for r in cur.execute(
            "SELECT DISTINCT szss FROM schools WHERE zydm=? AND szss!='' ORDER BY szss", (zydm,))]
        db.close()
        items = [{"dwdm": r["dwdm"], "dwmc": r["dwmc"], "prov": r["prov"],
                  "pjxg": "", "logo": _logo_url(r["dwmc"]), "tags": _yzw_tags(r)}
                 for r in rows]
        return self._json(200, {
            "zydm": mj["zydm"], "zymc": mj["zymc"], "mldm": mj["mldm"], "mlmc": mj["mlmc"],
            "yjxkdm": mj["yjxkdm"], "yjxkmc": mj["yjxkmc"],
            "deg": "专硕" if mj["xwlx"] == "zyxw" else "学硕",
            "total": len(items), "provs": provs, "items": items})

    def _yzw_plans(self):
        """招生计划：按单位/专业/省市/学习方式/关键词查询招生详情（2024 官方快照）。"""
        db = self._yzw_db()
        if not db:
            return self._json(503, {"error": "旧 2024 快照已停用，2027 最新目录待采集（需研招网登录态）"})
        qs = parse_qs(urlparse(self.path).query)
        dwdm = (qs.get("dwdm") or [""])[0].strip()
        zydm = (qs.get("zydm") or [""])[0].strip()
        prov = (qs.get("prov") or [""])[0].strip()
        xxfs = (qs.get("xxfs") or [""])[0].strip()      # 1全日制/2非全日制
        xwlx = (qs.get("xwlx") or [""])[0].strip()      # xs学硕/zyxw专硕
        school = (qs.get("school") or [""])[0].strip()  # 院校名/代码
        major = (qs.get("major") or [""])[0].strip()    # 专业名/代码/学科
        kw = (qs.get("kw") or [""])[0].strip()           # 单位名/专业名/院系名
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        size = min(100, max(10, int((qs.get("size") or ["20"])[0] or 20)))
        where, args = ["1=1"], []
        if dwdm: where.append("p.dwdm=?"); args.append(dwdm)
        if zydm: where.append("p.zydm=?"); args.append(zydm)
        if prov and prov != "全部":
            where.append("p.szss=?"); args.append(prov)
        if xwlx in ("xs", "zyxw"):
            where.append("p.xwlx=?"); args.append(xwlx)
        elif xwlx in ("学硕", "专硕"):
            where.append("p.xwlx=?"); args.append("zyxw" if xwlx == "专硕" else "xs")
        if school:
            where.append("(p.dwmc LIKE ? OR p.dwdm=?)"); args += ["%" + school + "%", school]
        if major:
            like_m = "%" + major + "%"
            where.append("(p.zymc LIKE ? OR p.zydm LIKE ? OR p.yjxkmc LIKE ?)")
            args += [like_m, like_m, like_m]
        xxfs_map = {"1": "全日制", "2": "非全日制"}
        if xxfs in xxfs_map:
            where.append("p.xxfs=?"); args.append(xxfs)
        elif xxfs in ("全日制", "非全日制"):
            rev = {v: k for k, v in xxfs_map.items()}
            where.append("p.xxfs=?"); args.append(rev[xxfs])
        if kw:
            like = "%" + kw + "%"
            where.append("(p.dwmc LIKE ? OR p.zymc LIKE ? OR p.yxsmc LIKE ?)")
            args += [like, like, like]
        sql_where = " WHERE " + " AND ".join(where)
        cur = db.cursor()
        total = cur.execute("SELECT COUNT(*) FROM plans p" + sql_where, args).fetchone()[0]
        rows = cur.execute(
            "SELECT p.* FROM plans p" + sql_where +
            " ORDER BY (p.nzsrs IS NULL), p.nzsrs DESC, p.dwmc, p.zydm LIMIT ? OFFSET ?",
            args + [size, (page - 1) * size]).fetchall()
        provs = [r[0] for r in cur.execute(
            "SELECT DISTINCT szss FROM plans WHERE szss!='' ORDER BY szss")]
        items = []
        for r in rows:
            kskm = []
            try:
                for obj in (json.loads(r["kskm"]) if r["kskm"] else []):
                    for key in ("km1Vo", "km2Vo", "km3Vo", "km4Vo"):
                        km = obj.get(key) or {}
                        name = km.get("kskmmc") or ""
                        if name and name not in ("无", "(-)无", "(--)无"):
                            kskm.append(name)
            except Exception:
                pass
            seats_text = r["nzsrsstr"] or (str(r["nzsrs"]) if r["nzsrs"] else "")
            items.append({
                "dwdm": r["dwdm"], "dwmc": r["dwmc"], "prov": r["szss"],
                "yxsmc": r["yxsmc"], "zydm": r["zydm"], "zymc": r["zymc"],
                "mlmc": r["mlmc"], "yjxkmc": r["yjxkmc"],
                "deg": "专硕" if r["xwlx"] == "zyxw" else "学硕",
                "yjfxmc": r["yjfxmc"], "zdjs": r["zdjs"],
                "ksfsmc": r["ksfsmc"], "seats_text": seats_text,
                "xxfs": xxfs_map.get(r["xxfs"], r["xxfs"] or ""),
                "tm": None, "kskm": kskm, "pjxg": "",
                "logo": _logo_url(r["dwmc"]),
                "school_id": _sid_by_name().get(r["dwmc"], ""),
                "tags": _yzw_tags({"dwdm": r["dwdm"], "syl": r["syl"],
                                   "zhx": r["zhx"], "bs": r["bs"]}),
            })
        db.close()
        return self._json(200, {"total": total, "page": page, "size": size,
                                "items": items, "provs": provs})

    def _yzw_national(self):
        """官方国家线（2021-2026，教育部文件手工整理）。"""
        if not os.path.exists(NATLINE_JSON):
            return self._json(503, {"error": "国家线数据缺失"})
        with open(NATLINE_JSON, encoding="utf-8") as f:
            return self._json(200, json.load(f))

    # ---------------- 院校卡片库（qing.sqlite，1110 所） ----------------
    def _qing_schools(self):
        """院校卡片墙：logo/标签/软科排名/招生专业数/招生人数/硕博点。
        筛选：关键词/省份/层次/招生划区(A区B区)/院校类型/只看推免；排序：软科排名等。"""
        if not os.path.exists(QING_DB):
            return self._json(503, {"error": "院校卡片库缺失（数据/qing.sqlite）"})
        qs = parse_qs(urlparse(self.path).query)
        kw = (qs.get("kw") or [""])[0].strip()
        prov = (qs.get("prov") or [""])[0].strip()
        level = (qs.get("level") or [""])[0].strip()      # 985/211/双一流/自划线
        region = (qs.get("region_ab") or [""])[0].strip()  # A区/B区
        stype = (qs.get("school_type") or [""])[0].strip()  # 综合类/理工类...
        utype = (qs.get("unit_type") or [""])[0].strip()    # 高等院校/科研院所
        tuimian = (qs.get("has_tuimian") or [""])[0].strip() == "1"
        sort = (qs.get("sort") or ["ruanke"])[0].strip()
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        size = min(60, max(12, int((qs.get("size") or ["20"])[0] or 20)))

        where, args = ["1=1"], []
        if kw:
            where.append("(school_name LIKE ? OR city LIKE ?)")
            args += ["%" + kw + "%", "%" + kw + "%"]
        if prov and prov != "全部":
            where.append("province=?"); args.append(prov)
        if level == "985":
            where.append("is_985='1'")
        elif level == "211":
            where.append("is_211='1'")
        elif level == "双一流":
            where.append("is_doublfirst='1'")
        elif level == "自划线":
            where.append("is_zihuaxian='1'")
        if region in ("A区", "B区"):
            where.append("region_ab=?"); args.append(region)
        if stype and stype != "全部":
            where.append("school_type=?"); args.append(stype)
        if utype and utype != "全部":
            where.append("unit_type=?"); args.append(utype)
        if tuimian:
            where.append("has_tuimian='1'")
        sql_where = " WHERE " + " AND ".join(where)

        order = {
            "ruanke": "CASE WHEN rank_ruanke IS NULL OR rank_ruanke='' THEN 1 ELSE 0 END,"
                      " CAST(rank_ruanke AS INTEGER), enroll_student_count DESC",
            "enroll": "enroll_student_count DESC",
            "major": "enroll_major_count DESC",
            "doctor": "doctor_points DESC",
        }.get(sort, "enroll_student_count DESC")

        db = sqlite3.connect("file:%s?mode=ro" % QING_DB, uri=True, timeout=10)
        db.row_factory = sqlite3.Row
        cur = db.cursor()
        total = cur.execute("SELECT COUNT(*) FROM schools" + sql_where, args).fetchone()[0]
        rows = cur.execute("SELECT * FROM schools" + sql_where +
                           " ORDER BY " + order + " LIMIT ? OFFSET ?",
                           args + [size, (page - 1) * size]).fetchall()
        provs = [r[0] for r in cur.execute(
            "SELECT DISTINCT province FROM schools WHERE province IS NOT NULL AND province!=''"
            " ORDER BY province")]
        stypes = [r[0] for r in cur.execute(
            "SELECT DISTINCT school_type FROM schools WHERE school_type IS NOT NULL AND school_type!=''"
            " ORDER BY school_type")]
        db.close()

        logos, (codes, byname) = _logo_by_id(), _yzw_dwdm()
        items = []
        for r in rows:
            tags = []
            if r["is_985"] == "1": tags.append("985")
            if r["is_211"] == "1": tags.append("211")
            if r["is_doublfirst"] == "1": tags.append("双一流")
            if r["is_zihuaxian"] == "1": tags.append("自划线")
            if r["has_tuimian"] == "1": tags.append("推免")
            # 跳详情用的 yzw 单位代码：id_code 后 5 位优先，校名兜底
            dwdm = ""
            code = (r["id_code"] or "")[-5:]
            if code and code in codes:
                dwdm = code
            elif r["school_name"] in byname:
                dwdm = byname[r["school_name"]]
            fn = logos.get(str(r["school_id"]), "")
            items.append({
                "school_id": r["school_id"], "dwmc": r["school_name"],
                "prov": r["province"] or "", "city": r["city"] or "",
                "region_ab": r["region_ab"] or "",
                "unit_type": r["unit_type"] or "", "school_type": r["school_type"] or "",
                "tags": tags, "rank_ruanke": r["rank_ruanke"] or "",
                "major_count": r["enroll_major_count"] or 0,
                "enroll_count": r["enroll_student_count"] or 0,
                "doctor_points": r["doctor_points"] or 0,
                "master_points": r["master_points"] or 0,
                "logo": ("数据/school_logos/" + fn) if fn else "",
                "dwdm": dwdm,
            })
        return self._json(200, {"total": total, "page": page, "size": size,
                                "items": items, "provs": provs, "school_types": stypes})

    def _qing_school_detail(self):
        """院校详情页头：qing 卡片字段 + school_info 基础信息 + 2027 目录算的招生学科数。"""
        if not os.path.exists(QING_DB):
            return self._json(503, {"error": "院校卡片库缺失（数据/qing.sqlite）"})
        qs = parse_qs(urlparse(self.path).query)
        sid = (qs.get("school_id") or [""])[0].strip()
        dwdm_q = (qs.get("dwdm") or [""])[0].strip()
        db = sqlite3.connect("file:%s?mode=ro" % QING_DB, uri=True, timeout=10)
        db.row_factory = sqlite3.Row
        cur = db.cursor()
        if sid:
            sch = cur.execute("SELECT * FROM schools WHERE school_id=?", (sid,)).fetchone()
        elif dwdm_q:
            sch = cur.execute("SELECT * FROM schools WHERE substr(id_code,-5)=?", (dwdm_q,)).fetchone()
            if not sch:
                # 用 yzw 的 dwdm→校名 反查 qing
                codes, byname = _yzw_dwdm()
                name = next((n for n, c in byname.items() if c == dwdm_q), "")
                if name:
                    sch = cur.execute("SELECT * FROM schools WHERE school_name=?", (name,)).fetchone()
        else:
            db.close()
            return self._json(400, {"error": "缺少 school_id 或 dwdm"})
        if not sch:
            db.close()
            return self._json(404, {"error": "未找到该院校"})
        info = cur.execute("SELECT * FROM school_info WHERE school_id=?", (sch["school_id"],)).fetchone()
        # G18 学科评估（第四轮）：有等级的记录按 rate_sort 排序
        evals = [dict(r) for r in cur.execute(
            """SELECT code, code_name, rate, degree_type FROM school_eval
               WHERE school_id=? AND rate!='' ORDER BY rate_sort, code""",
            (sch["school_id"],)).fetchall()]
        db.close()

        # 跳 2027 目录的单位代码：id_code 后 5 位优先，校名兜底
        codes, byname = _yzw_dwdm()
        dwdm = ""
        code = (sch["id_code"] or "")[-5:]
        if code and code in codes:
            dwdm = code
        elif sch["school_name"] in byname:
            dwdm = byname[sch["school_name"]]

        # 招生学科：学硕一级学科数 / 专硕类别数（2027 研招目录实算）
        xs_n = zy_n = major_2027 = 0
        if dwdm and os.path.exists(YZW_DB):
            y = sqlite3.connect("file:%s?mode=ro" % YZW_DB, uri=True, timeout=10)
            xs_n = y.execute("""SELECT COUNT(DISTINCT m.yjxkdm) FROM schools s
                JOIN majors m ON m.zydm=s.zydm WHERE s.dwdm=? AND s.xwlx='xs'""", (dwdm,)).fetchone()[0]
            zy_n = y.execute("""SELECT COUNT(DISTINCT m.yjxkdm) FROM schools s
                JOIN majors m ON m.zydm=s.zydm WHERE s.dwdm=? AND s.xwlx='zyxw'""", (dwdm,)).fetchone()[0]
            major_2027 = y.execute("SELECT COUNT(*) FROM schools WHERE dwdm=?", (dwdm,)).fetchone()[0]
            y.close()

        tags = []
        if sch["is_985"] == "1": tags.append("985")
        if sch["is_211"] == "1": tags.append("211")
        if sch["is_doublfirst"] == "1": tags.append("双一流")
        if sch["is_zihuaxian"] == "1": tags.append("自划线")
        if sch["has_tuimian"] == "1": tags.append("推免")
        fn = _logo_by_id().get(str(sch["school_id"]), "")

        g = (lambda k: (info[k] if info and info[k] not in (None, "", "0") else ""))
        return self._json(200, {
            "school_id": sch["school_id"], "dwmc": sch["school_name"], "dwdm": dwdm,
            "prov": sch["province"] or "", "city": sch["city"] or "",
            "region_ab": sch["region_ab"] or "", "school_type": sch["school_type"] or "",
            "unit_type": sch["unit_type"] or "", "tags": tags,
            "logo": ("数据/school_logos/" + fn) if fn else "",
            # 十个数字格
            "rank_ruanke": g("rank_ruanke"), "rank_xiaoyou": g("rank_xiaoyou"),
            "rank_qs": g("rank_qs"), "rank_us": g("rank_us"), "rank_the": g("rank_the"),
            "master_points": sch["master_points"] or 0, "doctor_points": sch["doctor_points"] or 0,
            "major_count": sch["enroll_major_count"] or 0,
            "enroll_count": sch["enroll_student_count"] or 0,
            "adjust_count": g("adjust_count"),
            "xs_subjects": xs_n, "zy_subjects": zy_n, "major_2027": major_2027,
            # 信息行 + 简介
            "create_date": g("create_date"), "belongs_to": g("belongs_to"),
            "space": g("space"), "address": g("address"),
            "phone": g("phone"), "email": g("email"), "site": g("site"),
            "intro": g("intro"),
            "evals": evals,
        })

    # 近年更名高校：分数线历史数据记在旧名下（2026-12-11 抽检 20 校时发现，逐条验证过）
    SCHOOL_OLD_NAMES = {
        "赤峰大学": "赤峰学院", "皖南医科大学": "皖南医学院", "河南医药大学": "新乡医学院",
        "桂林医科大学": "桂林医学院", "山东医药大学": "潍坊医学院", "吉林化工大学": "吉林化工学院",
        "西藏农牧大学": "西藏农牧学院", "榆林大学": "榆林学院", "闽江大学": "闽江学院",
        "湖州师范大学": "湖州师范学院", "湖南理工大学": "湖南理工学院", "天水师范大学": "天水师范学院",
        "绍兴大学": "绍兴文理学院", "重庆三峡科技大学": "重庆三峡学院",
        "淮安大学": "淮阴工学院", "江西水利电力大学": "南昌工程学院", "安徽科技工程大学": "安徽科技学院",
    }

    def _qing_school_lines(self):
        """院校详情页·历年分数线页签：fenshu.lines 按校名精确查，查不到回退曾用名。"""
        db = self._fenshu_db()
        if not db:
            return self._json(503, {"error": "分数线库缺失"})
        qs = parse_qs(urlparse(self.path).query)
        school = (qs.get("school") or [""])[0].strip()
        year = (qs.get("year") or [""])[0].strip()
        kw = (qs.get("kw") or [""])[0].strip()
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        size = min(100, max(10, int((qs.get("size") or ["30"])[0] or 30)))
        if not school:
            db.close()
            return self._json(400, {"error": "缺少 school"})
        # 更名学校回退旧名（仅影响 2017-2025 本地库；2026 掌上库用的就是新名）
        orig_school = school
        old_name = ""
        if school in self.SCHOOL_OLD_NAMES:
            probe = db.execute("SELECT COUNT(*) FROM lines WHERE school=?", (school,)).fetchone()[0]
            if probe == 0:
                old_name = self.SCHOOL_OLD_NAMES[school]
                school = old_name
        where, args = ["school=?"], [school]
        if year and year != "全部":
            where.append("year=?"); args.append(int(year))
        if kw:
            like = "%" + kw + "%"
            where.append("(major LIKE ? OR code LIKE ? OR college LIKE ?)")
            args += [like, like, like]
        sql_where = " WHERE " + " AND ".join(where)
        cur = db.cursor()
        total_fs = cur.execute("SELECT COUNT(*) FROM lines" + sql_where, args).fetchone()[0]
        years = [r[0] for r in cur.execute(
            "SELECT DISTINCT year FROM lines WHERE school=? ORDER BY year DESC", (school,))]
        db.close()

        # ---- 2026 分数线（掌上 ky_scores_2026），拼在 2017-2025 之前 ----
        k_rows, k_total = [], 0
        if os.path.exists(KY2026_DB) and (not year or year == "全部" or year == "2026"):
            kdb = sqlite3.connect("file:%s?mode=ro" % KY2026_DB, uri=True, timeout=10)
            kwhere, kargs = ["school_name=?", "year=2026"], [orig_school]
            if kw:
                like = "%" + kw + "%"
                kwhere.append("(name LIKE ? OR code LIKE ? OR depart_name LIKE ?)")
                kargs += [like, like, like]
            ksql = " WHERE " + " AND ".join(kwhere)
            k_total = kdb.execute("SELECT COUNT(*) FROM ky_scores_2026" + ksql, kargs).fetchone()[0]
            if k_total:
                if 2026 not in years:
                    years = [2026] + years
                deg_map = {"1": "专硕", "2": "学硕"}
                for r in kdb.execute(
                        "SELECT year, depart_name, name, code, degree_type, total, politics, english,"
                        " special_one, special_two, special_remark, diff_total"
                        " FROM ky_scores_2026" + ksql +
                        " ORDER BY total DESC", kargs):
                    k_rows.append({"year": r[0], "college": r[1],
                                   "major": (r[2] or "") + (("（" + r[10] + "）") if r[10] else ""),
                                   "code": r[3],
                                   "degree_type": deg_map.get(str(r[4]), r[4]), "total": r[5],
                                   "pol": r[6], "eng": r[7], "sub1": r[8], "sub2": r[9],
                                   "note": "", "diff": _to_int(r[11])})
            kdb.close()

        total = total_fs + k_total
        # 分页：2026 段排在最前，先切 ky2026，余下切 fenshu
        start, end = (page - 1) * size, page * size
        items = k_rows[start:end]
        if len(items) < size and end > k_total:
            fs_offset = max(0, start - k_total)
            db = self._fenshu_db()
            rows = db.execute(
                "SELECT year, college, major, code, degree_type, total, pol, eng, sub1, sub2,"
                " note, diff FROM lines" + sql_where +
                " ORDER BY year DESC, total DESC LIMIT ? OFFSET ?",
                args + [size - len(items), fs_offset]).fetchall()
            db.close()
            items += [{"year": r[0], "college": r[1], "major": r[2], "code": r[3],
                       "degree_type": r[4], "total": r[5], "pol": r[6], "eng": r[7],
                       "sub1": r[8], "sub2": r[9], "note": r[10] or "",
                       "diff": r[11]} for r in rows]
        return self._json(200, {"total": total, "page": page, "size": size,
                                "years": years, "items": items, "old_name": old_name})

    # ---------------- 专业详情（qing 介绍 + yzw 2027 招生） ----------------
    def _qing_major_detail(self):
        """专业详情页：头部信息 + 介绍 + 考试科目 + 招生院校表（2027）。"""
        if not os.path.exists(YZW_DB):
            return self._json(503, {"error": "研招网数据库缺失"})
        qs = parse_qs(urlparse(self.path).query)
        zydm = (qs.get("zydm") or [""])[0].strip()
        prov = (qs.get("prov") or [""])[0].strip()
        if not zydm:
            return self._json(400, {"error": "缺少 zydm"})
        y = sqlite3.connect("file:%s?mode=ro" % YZW_DB, uri=True, timeout=10)
        y.row_factory = sqlite3.Row
        mj = y.execute(
            "SELECT zydm, zymc, mldm, mlmc, yjxkdm, yjxkmc, xwlx FROM majors"
            " WHERE zydm=? LIMIT 1", (zydm,)).fetchone()
        if not mj:
            y.close()
            return self._json(404, {"error": "未找到该专业"})
        # 招生院校（按 dwdm 聚合院系/学习方式/拟招人数）
        where, args = "s.zydm=?", [zydm]
        if prov and prov != "全部":
            where += " AND s.szss=?"; args.append(prov)
        rows = y.execute(
            "SELECT s.dwdm, MAX(s.dwmc) dwmc, MAX(s.szss) prov,"
            " MAX(s.zhx) zhx, MAX(s.bs) bs, MAX(s.syl) syl,"
            " (SELECT GROUP_CONCAT(p2.yxsmc, '、') FROM (SELECT DISTINCT yxsmc FROM plans"
            "   WHERE dwdm=s.dwdm AND zydm=s.zydm AND yxsmc!='' LIMIT 4) p2) AS yxs,"
            " (SELECT GROUP_CONCAT(DISTINCT p3.xxfs) FROM plans p3"
            "   WHERE p3.dwdm=s.dwdm AND p3.zydm=s.zydm) AS xxfs_set"
            " FROM schools s WHERE " + where +
            " GROUP BY s.dwdm ORDER BY prov, dwmc", args).fetchall()
        plans_n = y.execute("SELECT COUNT(*) FROM plans WHERE zydm=?", (zydm,)).fetchone()[0]
        # 招生人数：按（校+院系+学习方式）分组聚合（专业级取众数 / 研究方向级求和），
        # 同一专业可能在多个院系招生（如兰交化学：化工学院 67 + 材料学院 34）
        groups = {}
        for dwdm, yxsdm, xxfs, sstr, n in y.execute(
                "SELECT dwdm, yxsdm, xxfs, nzsrsstr, nzsrs FROM plans WHERE zydm=?", (zydm,)):
            groups.setdefault((dwdm, yxsdm, xxfs), []).append((sstr, n))
        seats_sum = sum(_group_seats(v) for v in groups.values())
        # 考试科目：出现频率最高的一组；同一组内若有多套方案（如英语一/俄语/日语三选一），
        # 按科目位置合并，用「/」连接备选
        kskm_names = []
        freq = y.execute(
            "SELECT kskm, COUNT(*) n FROM plans WHERE zydm=? AND kskm!=''"
            " GROUP BY kskm ORDER BY n DESC LIMIT 1", (zydm,)).fetchone()
        if freq:
            try:
                pos = {}
                for obj in json.loads(freq["kskm"]):
                    for key in ("km1Vo", "km2Vo", "km3Vo", "km4Vo"):
                        km = obj.get(key) or {}
                        nm = km.get("kskmmc") or ""
                        if nm and nm not in ("无", "(-)无", "(--)无"):
                            pos.setdefault(key, [])
                            if nm not in pos[key]:
                                pos[key].append(nm)
                kskm_names = ["/".join(pos[k]) for k in ("km1Vo", "km2Vo", "km3Vo", "km4Vo") if pos.get(k)]
            except Exception:
                pass
        provs = [r[0] for r in y.execute(
            "SELECT DISTINCT szss FROM schools WHERE zydm=? AND szss!='' ORDER BY szss", (zydm,))]
        y.close()

        # qing：专业介绍 + dwdm→school_id（跳院校详情用）+ 学科评估等级（G18）
        intro, sid_map = "", {}
        eval_by_sid, eval_by_name = {}, {}
        if os.path.exists(QING_DB):
            q = sqlite3.connect("file:%s?mode=ro" % QING_DB, uri=True, timeout=10)
            r = q.execute("SELECT intro FROM majors WHERE major_code=?", (zydm,)).fetchone()
            intro = (r[0] or "") if r else ""
            for sid, code in q.execute("SELECT school_id, substr(id_code,-5) FROM schools WHERE id_code!=''"):
                sid_map[code] = sid
            # 评估代码 = 该专业的一级学科/专业学位类别代码（学硕 1202 / 专硕 1253）
            ecode = mj["yjxkdm"] or zydm[:4]
            edeg = 1 if mj["xwlx"] == "zyxw" else 2
            for sid, sname, rate in q.execute(
                    "SELECT school_id, school_name, rate FROM school_eval"
                    " WHERE code=? AND degree_type=? AND rate!=''", (ecode, edeg)):
                eval_by_sid[sid] = rate
                eval_by_name[sname] = rate
            q.close()

        xxfs_map = {"1": "全日制", "2": "非全日制"}
        schools = []
        for r in rows:
            sid = sid_map.get(r["dwdm"])
            schools.append({
                "dwdm": r["dwdm"], "dwmc": r["dwmc"], "prov": r["prov"],
                "school_id": sid or "",
                "eval_rate": (eval_by_sid.get(sid) if sid else "") or eval_by_name.get(r["dwmc"], ""),
                "logo": _logo_url(r["dwmc"]),
                "tags": _yzw_tags(r),
                "yxsmc": r["yxs"] or "",
                "xxfs": "、".join(xxfs_map.get(x, x) for x in (r["xxfs_set"] or "").split(",") if x),
            })
        # 拟招人数按校补（多院系合并求和）
        if os.path.exists(YZW_DB):
            y = sqlite3.connect("file:%s?mode=ro" % YZW_DB, uri=True, timeout=10)
            for s in schools:
                g = {}
                for yxsdm, xxfs, sstr, n in y.execute(
                        "SELECT yxsdm, xxfs, nzsrsstr, nzsrs FROM plans WHERE dwdm=? AND zydm=?",
                        (s["dwdm"], zydm)):
                    g.setdefault((yxsdm, xxfs), []).append((sstr, n))
                tot = sum(_group_seats(v) for v in g.values())
                s["seats"] = ("专业：%d(不含推免)" % tot) if tot else ""
            y.close()
        return self._json(200, {
            "zydm": mj["zydm"], "zymc": mj["zymc"], "mldm": mj["mldm"], "mlmc": mj["mlmc"],
            "yjxkdm": mj["yjxkdm"], "yjxkmc": mj["yjxkmc"],
            "deg": "专硕" if mj["xwlx"] == "zyxw" else "学硕",
            "intro": intro, "kskm": kskm_names,
            "school_count": len(schools), "plans_count": plans_n, "seats_sum": seats_sum,
            "provs": provs, "schools": schools,
        })

    def _qing_major_lines(self):
        """专业详情页·分数线参考：按专业码查（含一级学科/门类校线），2026 掌上 + 2017-2025 本地。"""
        db = self._fenshu_db()
        if not db:
            return self._json(503, {"error": "分数线库缺失"})
        qs = parse_qs(urlparse(self.path).query)
        code = (qs.get("code") or [""])[0].strip()
        school = (qs.get("school") or [""])[0].strip()
        year = (qs.get("year") or [""])[0].strip()
        kw = (qs.get("kw") or [""])[0].strip()
        deg = (qs.get("deg") or [""])[0].strip()       # 学硕/专硕
        if deg not in ("学硕", "专硕"):
            deg = ""
        page = max(1, int((qs.get("page") or ["1"])[0] or 1))
        size = min(100, max(10, int((qs.get("size") or ["30"])[0] or 30)))
        if not code:
            db.close()
            return self._json(400, {"error": "缺少 code"})
        codes = [code]
        if len(code) >= 4 and code[:4] not in codes: codes.append(code[:4])
        if len(code) >= 2 and code[:2] not in codes: codes.append(code[:2])
        ph = ",".join("?" * len(codes))
        where, args = ["code IN (%s)" % ph], codes[:]
        if school:
            where.append("school=?"); args.append(school)
        if year and year != "全部":
            where.append("year=?"); args.append(int(year))
        if deg:
            where.append("degree_type=?"); args.append(deg)
        if kw:
            where.append("(school LIKE ? OR college LIKE ?)"); args += ["%" + kw + "%", "%" + kw + "%"]
        sql_where = " WHERE " + " AND ".join(where)
        total_fs = db.execute("SELECT COUNT(*) FROM lines" + sql_where, args).fetchone()[0]
        y_where = "code IN (%s)" % ph
        y_args = codes[:]
        if deg:
            y_where += " AND degree_type=?"; y_args.append(deg)
        years = [r[0] for r in db.execute(
            "SELECT DISTINCT year FROM lines WHERE " + y_where + " ORDER BY year DESC", y_args)]
        db.close()

        k_rows, k_total = [], 0
        if os.path.exists(KY2026_DB) and (not year or year == "全部" or year == "2026"):
            kdb = sqlite3.connect("file:%s?mode=ro" % KY2026_DB, uri=True, timeout=10)
            kwhere, kargs = ["code IN (%s)" % ph, "year=2026"], codes[:]
            if school:
                kwhere.append("school_name=?"); kargs.append(school)
            if deg:
                kwhere.append("degree_type=?"); kargs.append("1" if deg == "专硕" else "2")
            if kw:
                kwhere.append("(school_name LIKE ? OR depart_name LIKE ?)")
                kargs += ["%" + kw + "%", "%" + kw + "%"]
            ksql = " WHERE " + " AND ".join(kwhere)
            k_total = kdb.execute("SELECT COUNT(*) FROM ky_scores_2026" + ksql, kargs).fetchone()[0]
            if k_total:
                if 2026 not in years:
                    years = [2026] + years
                deg_map = {"1": "专硕", "2": "学硕"}
                for r in kdb.execute(
                        "SELECT year, school_name, depart_name, name, code, degree_type,"
                        " total, politics, english, special_one, special_two"
                        " FROM ky_scores_2026" + ksql + " ORDER BY total DESC", kargs):
                    k_rows.append({"year": r[0], "school": r[1], "college": r[2], "major": r[3],
                                   "code": r[4], "degree_type": deg_map.get(str(r[5]), r[5]),
                                   "total": r[6], "pol": r[7], "eng": r[8], "sub1": r[9], "sub2": r[10]})
            kdb.close()

        total = total_fs + k_total
        start, end = (page - 1) * size, page * size
        items = k_rows[start:end]
        if len(items) < size and end > k_total:
            fs_offset = max(0, start - k_total)
            db = self._fenshu_db()
            rows = db.execute(
                "SELECT year, school, college, major, code, degree_type, total, pol, eng, sub1, sub2"
                " FROM lines" + sql_where +
                " ORDER BY year DESC, total DESC LIMIT ? OFFSET ?",
                args + [size - len(items), fs_offset]).fetchall()
            db.close()
            items += [{"year": r[0], "school": r[1], "college": r[2], "major": r[3], "code": r[4],
                       "degree_type": r[5], "total": r[6], "pol": r[7], "eng": r[8],
                       "sub1": r[9], "sub2": r[10]} for r in rows]
        return self._json(200, {"total": total, "page": page, "size": size,
                                "years": years, "items": items})

    def do_POST(self):
        if self.path.startswith("/api/report/generate"):
            return self._report_generate()
        if self.path.startswith("/api/save-schools"):
            return self._save_schools()
        if not self.path.startswith("/api/chat"):
            return self._json(404, {"error": "not found"})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            base = str(req.get("base_url", "")).strip().rstrip("/")
            key = str(req.get("api_key", "")).strip()
            payload = req.get("payload")
            if not base or not key or not isinstance(payload, dict):
                return self._json(400, {"error": "缺少 base_url / api_key / payload"})
            if not base.startswith("https://"):
                return self._json(400, {"error": "仅允许 https 上游"})
            url = base if base.endswith("/chat/completions") else base + "/chat/completions"
            up = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": "Bearer " + key,
                    "User-Agent": "Mozilla/5.0",
                },
            )
            try:
                with urllib.request.urlopen(up, timeout=90) as r:
                    data = json.loads(r.read().decode("utf-8", "replace"))
                return self._json(200, data)
            except urllib.error.HTTPError as e:
                return self._json(e.code, {"error": e.read().decode("utf-8", "replace")[:500]})
            except Exception as e:
                return self._json(502, {"error": type(e).__name__ + ": " + str(e)[:200]})
        except Exception as e:
            return self._json(500, {"error": str(e)[:200]})

    # ---------------- 报告生成（L1 取数 → L2 分析 → L3 文案 → L4 渲染） ----------------
    def _report_generate(self):
        try:
            n = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(n).decode("utf-8"))
        except Exception:
            return self._json(400, {"error": "请求体必须是 JSON"})
        code = str(req.get("target_code", "")).strip()
        if not re.fullmatch(r"\d{6}", code):
            return self._json(400, {"error": "target_code 必须是 6 位专业代码"})
        struct = _report_struct(code)
        if not struct:
            return self._json(400, {"error": "2027 研招网目录中没有专业代码 %s，"
                                            "请检查代码或在专业搜索里重新选择" % code})
        try:
            est_total = int(req.get("est_total"))
        except (TypeError, ValueError):
            return self._json(400, {"error": "est_total 必须是整数"})
        full_total = struct["full_total"]
        if not (0 < est_total <= full_total):
            return self._json(400, {"error": "总分超界：该专业初试满分 %d" % full_total})
        # 单科分：以服务端考试结构为准（不信任客户端满分），按名字对齐
        est_items = []
        req_subs = {str(x.get("name", "")): x.get("est") for x in req.get("est_subjects") or []
                    if isinstance(x, dict)}
        for x in struct["subjects"]:
            v = req_subs.get(x["name"])
            try:
                v = int(v) if v is not None and v != "" else None
            except (TypeError, ValueError):
                return self._json(400, {"error": "单科分必须是整数"})
            if v is not None and not (0 <= v <= x["full"]):
                return self._json(400, {"error": "%s 超界（满分 %d）" % (x["name"], x["full"])})
            est_items.append({"name": x["name"], "full": x["full"], "est": v})
        filled = [x["est"] for x in est_items if x["est"] is not None]
        if filled and len(filled) == len(est_items) and abs(sum(filled) - est_total) > 40:
            return self._json(400, {"error": "单科之和与总分差超过 40 分，请核对"})
        # 旧版两栏（管综 est_eng/est_gz）兼容：直接透传，pipeline 归一化
        try:
            period = int(req.get("period_months") or 12)
        except (TypeError, ValueError):
            period = 12
        student = {
            "name": str(req.get("name") or "同学")[:20],
            "grade": str(req.get("grade") or "大四")[:10],
            "ug_school": str(req.get("ug_school") or "（未填写）")[:30],
            "ug_major": str(req.get("ug_major") or "（未填写）")[:30],
            "target_code": code,
            "target_name": str(req.get("target_name") or struct["major_name"])[:30],
            "est_subjects": est_items,
            "region_pref": str(req.get("region_pref") or "全国")[:50],
            "profile": str(req.get("profile") or "")[:100],
            "target_school": str(req.get("target_school") or "")[:30],
            "deg_pref": str(req.get("deg_pref") or "不限")[:10],
            "region_ab": str(req.get("region_ab") or "不限")[:10],
            "period_months": max(1, min(period, 36)),
            "est_total": est_total,
        }
        # 旧版管综两栏信息卡兼容（老客户端只传 est_eng/est_gz 时透传，pipeline 归一化）
        if req.get("est_eng") is not None and req.get("est_gz") is not None:
            try:
                student["est_eng"] = int(req.get("est_eng"))
                student["est_gz"] = int(req.get("est_gz"))
            except (TypeError, ValueError):
                return self._json(400, {"error": "est_eng/est_gz 必须是整数"})
        import datetime
        job = datetime.datetime.now().strftime("%H%M%S") + "_%04x" % (
            threading.get_ident() & 0xFFFF)
        job = re.sub(r"[^0-9A-Za-z_]", "", job)
        _REPORT_JOBS[job] = {"state": "queued", "step": "排队中", "url": "",
                             "error": "", "created": time.time()}
        t = threading.Thread(target=self._report_worker,
                             args=(job, student, bool(req.get("fast"))),
                             daemon=True)
        t.start()
        return self._json(200, {"job": job})

    def _report_worker(self, job, student, fast):
        """fast=True 跳过 DeepSeek 文案层（离线兜底文案，几十秒出报告）。"""
        def run():
            sys.path.insert(0, os.path.join(ROOT, "报告生成器"))
            import pipeline
            job_dir = os.path.join(_REPORT_DIR, job)
            html = pipeline.run(student, job_dir, with_llm=not fast,
                                progress=lambda s: _REPORT_JOBS[job].update(step=s))
            rel = os.path.relpath(html, ROOT).replace(os.sep, "/")
            _REPORT_JOBS[job].update(state="done", url="/" + urllib.parse.quote(rel))
        with _REPORT_LOCK:
            _REPORT_JOBS[job].update(state="running", step="L1")
            try:
                run()
            except Exception as e:
                _REPORT_JOBS[job].update(state="error",
                                         error="%s: %s" % (type(e).__name__, str(e)[:300]))

    def _report_status(self):
        qs = parse_qs(urlparse(self.path).query)
        job = (qs.get("job") or [""])[0]
        st = _REPORT_JOBS.get(job)
        if not st:
            return self._json(404, {"error": "任务不存在（服务重启后任务不保留）"})
        return self._json(200, dict(st, job=job))

    def _report_exam_struct(self):
        """前端动态表单用：专业代码 → 初试科目/满分/总分制。"""
        qs = parse_qs(urlparse(self.path).query)
        code = (qs.get("code") or [""])[0].strip()
        if not re.fullmatch(r"\d{6}", code):
            return self._json(400, {"error": "code 必须是 6 位专业代码"})
        st = _report_struct(code)
        if not st:
            return self._json(404, {"error": "2027 研招网目录中没有专业代码 %s" % code})
        return self._json(200, {"code": code, "major_name": st["major_name"],
                                "full_total": st["full_total"], "is_gz": st["is_gz"],
                                "subjects": st["subjects"]})

    def _report_majors(self):
        """前端专业搜索：6 位代码粒度（报告流水线按 zydm 取数，不能用 4 位族）。"""
        qs = parse_qs(urlparse(self.path).query)
        kw = (qs.get("kw") or [""])[0].strip()
        if not kw:
            return self._json(200, {"items": []})
        like = "%" + kw.replace("%", "").replace("_", "") + "%"
        db = sqlite3.connect("file:%s?mode=ro" % YZW_DB, uri=True, timeout=10)
        try:
            if re.fullmatch(r"\d{1,6}", kw):
                rows = db.execute(
                    "SELECT zydm, MAX(zymc), COUNT(DISTINCT dwdm) FROM plans"
                    " WHERE zydm LIKE ? GROUP BY zydm ORDER BY zydm LIMIT 20",
                    (kw + "%",)).fetchall()
            else:
                rows = db.execute(
                    "SELECT zydm, MAX(zymc), COUNT(DISTINCT dwdm) FROM plans"
                    " WHERE zymc LIKE ? GROUP BY zydm ORDER BY 3 DESC, zydm LIMIT 20",
                    (like,)).fetchall()
        finally:
            db.close()
        return self._json(200, {"items": [
            {"code": r[0], "name": r[1], "schools": r[2]} for r in rows]})

    def _save_schools(self):
        """把 AI 检索并采纳后的院校数据写回 数据/院校数据.js。
        写入路径固定、不接受任意路径；写前自动备份，避免覆盖人工录入内容。"""
        import datetime
        target = os.path.join(ROOT, "数据", "院校数据.js")
        try:
            n = int(self.headers.get("Content-Length", "0"))
            req = json.loads(self.rfile.read(n).decode("utf-8"))
            data = req.get("data")
            if not isinstance(data, dict) or not isinstance(data.get("schools"), list):
                return self._json(400, {"error": "data 必须是含 schools 数组的对象"})
            backup = ""
            if os.path.exists(target):
                stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
                backup = os.path.join(ROOT, "数据", "院校数据_%s.bak.js" % stamp)
                with open(target, "rb") as src, open(backup, "wb") as dst:
                    dst.write(src.read())
            body = json.dumps(data, ensure_ascii=False, indent=2)
            head = ("/* 院校招生简章与录取情况 · 由「AI 检索并自动回填」写入 "
                    + datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                    + "\n * 写盘前已自动备份同目录 .bak.js 文件；人工补数据请直接改本文件的 schools 数组。\n */\n")
            tmp = target + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(head + "window.KY_SCHOOLS = " + body + ";\n")
            os.replace(tmp, target)
            return self._json(200, {"ok": True, "schools": len(data["schools"]),
                                    "bytes": os.path.getsize(target),
                                    "backup": os.path.basename(backup) if backup else ""})
        except Exception as e:
            return self._json(500, {"error": type(e).__name__ + ": " + str(e)[:200]})


def already_running():
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/health" % PORT, timeout=1.5) as r:
            return json.loads(r.read().decode("utf-8", "replace")).get("proxy") is True
    except Exception:
        return False


def main():
    if already_running():
        print("考研工作台已在运行，直接打开页面：", PAGE_URL, flush=True)
        webbrowser.open(PAGE_URL)
        return
    srv = ThreadingHTTPServer((BIND, PORT), Handler)
    print("=" * 56, flush=True)
    print("考研工作台 · 联网 AI 模式已启动", flush=True)
    print("  地址：%s" % PAGE_URL, flush=True)
    print("  说明：监听 %s，关闭本窗口即停止服务。" % BIND, flush=True)
    print("  直接双击 考研学习台.html 也可以（走浏览器直连）。", flush=True)
    print("=" * 56, flush=True)
    if BIND == "127.0.0.1":
        threading.Timer(0.8, lambda: webbrowser.open(PAGE_URL)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
