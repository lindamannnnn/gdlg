# -*- coding: utf-8 -*-
"""考试结构抽象（全专业通用）。

解决报告生成器管综硬编码：初试科目结构/满分/国家线类别全部按
专业代码 + 研招网目录科目名动态推断，L1-L4 共享本模块。

full_total：300（管综家族）/ 500（绝大多数学硕与非管综专硕），
由科目满分求和得出，不写死。
"""
import json
import os
import sqlite3

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, '..', '数据')

# 管理类联考家族（199 管综 + 英语二，总分 300）：审计 0257/1257 同口径
GZ_PREFIX4 = ("1251", "1252", "1253", "1254", "1255", "1256", "1257", "0257")


def subject_full(name):
    """按科目名推断满分。顺序敏感：易误判的长名规则在前。"""
    n = name or ""
    if "管理类综合" in n:
        return 200
    if "翻译基础" in n:                       # 357/359 等：含「英语/日语」但满分 150
        return 150
    if "经济类综合" in n:
        return 150
    if ("临床医学综合能力" in n or "中医综合" in n or "西医综合" in n
            or "护理综合" in n or "体育综合" in n or "心理学专业综合" in n
            or "药学综合" in n or "口腔综合" in n or "卫生综合" in n
            or "教育学专业基础" in n or "心理学专业基础" in n
            or "历史学专业基础" in n):
        return 300
    if "思想政治理论" in n or n == "政治":
        return 100
    if ("英语" in n or "俄语" in n or "日语" in n or "外国语" in n
            or "翻译硕士" in n):
        return 100
    if "数学" in n:
        return 150
    # 408 计算机/397/497 法硕联考/自命题业务课等默认 150
    return 150


def exam_structure(code, subjects=None):
    """初试科目结构。
    code: 6 位专业代码；subjects: 目录 kskm 解析出的科目名列表（可空）。
    返回 {'is_gz': bool, 'full_total': int,
          'subjects': [{'name': str, 'full': int}, ...]}"""
    subjects = [s for s in (subjects or []) if s]
    is_gz = code[:4] in GZ_PREFIX4 or any("管理类综合" in s for s in subjects)
    if not subjects:
        if is_gz:
            subjects = ["管理类综合能力", "英语（二）"]
        else:
            subjects = ["思想政治理论", "外国语", "业务课一", "业务课二"]
    items = [{"name": s, "full": subject_full(s)} for s in subjects]
    return {"is_gz": is_gz, "full_total": sum(x["full"] for x in items),
            "subjects": items}


def national_cat(national, code):
    """专业代码 → 国家线序列 dict（{year: [a,a100,a150,b,b100,b150]}）。
    专硕精确到 4 位进 zs 类别；学硕取 xs_special（体育/工学照顾/中医照顾）
    再退 xs 2 位门类。"""
    cm = national["code_map"]
    zsp, xsp, xss = cm.get("zs_prefix", {}), cm.get("xs_prefix", {}), cm.get("xs_special", {})
    if code[:4] in zsp and zsp[code[:4]] in national["zs"]:
        return national["zs"][zsp[code[:4]]]
    if code[:4] in xss and xss[code[:4]] in national["xs"]:
        return national["xs"][xss[code[:4]]]
    if code[:2] in xsp and xsp[code[:2]] in national["xs"]:
        return national["xs"][xsp[code[:2]]]
    raise KeyError("国家线类别未覆盖专业代码: %s" % code)


def is_zs(national, code):
    """是否专硕（决定学科评估表 degree_type 口径）。"""
    return code[:4] in national["code_map"].get("zs_prefix", {})


def trend_of(cat):
    """国家线序列 → 报表用 trend 列表（按年升序）。"""
    return [{"year": y, "a": v[0], "a_100": v[1], "a_150": v[2],
             "b": v[3], "b_100": v[4], "b_150": v[5]}
            for y, v in sorted(cat.items(), key=lambda kv: int(kv[0]))]


def kskm_subjects(kskm_json):
    """plans.kskm JSON → 科目名列表（去「无」、按 km1-4 保序去重）。"""
    pos = {}
    try:
        objs = json.loads(kskm_json)
    except Exception:
        return []
    for obj in objs:
        for key in ("km1Vo", "km2Vo", "km3Vo", "km4Vo"):
            km = obj.get(key) or {}
            nm = km.get("kskmmc") or ""
            if nm and nm not in ("无", "(-)无", "(--)无"):
                pos.setdefault(key, [])
                if nm not in pos[key]:
                    pos[key].append(nm)
    return ["/".join(pos[k]) for k in ("km1Vo", "km2Vo", "km3Vo", "km4Vo") if pos.get(k)]


def exam_struct_for(code):
    """从研招网目录取该专业最高频科目组，返回 exam_structure；查不到走家族兜底。"""
    db = sqlite3.connect("file:%s?mode=ro" % os.path.join(DATA, "yzw.sqlite"), uri=True)
    try:
        row = db.execute(
            "SELECT kskm, COUNT(*) n FROM plans WHERE zydm=? AND kskm!=''"
            " GROUP BY kskm ORDER BY n DESC LIMIT 1", (code,)).fetchone()
    finally:
        db.close()
    subjects = kskm_subjects(row[0]) if row else []
    return exam_structure(code, subjects)
