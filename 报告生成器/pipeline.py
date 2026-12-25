# -*- coding: utf-8 -*-
"""
报告流水线参数化入口（供 AI代理 /api/report 调用）。

run(student, job_dir, with_llm=True, progress=callable) -> 报告 html 绝对路径

student 信息卡字段（与 data_layer.main 的测试用例同构）：
  name, grade, ug_school, ug_major, target_code, target_name,
  region_pref, profile, period_months, est_total, est_eng, est_gz

注意：L1/L2/L4 模板目前为管理类联考（199 管综 + 英语二）口径，
非管综专业生成的报告会口径不符——调用方应限制 target_code 为管综家族。
模块级 OUT/ZYDM 补丁是进程级状态，并发任务必须由调用方串行化（锁）。
"""
import json
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import analysis
import copywrite
import data_layer
import examstruct
import render

REPORT_NAME = "考研规划报告.html"


def _normalize_student(student):
    """信息卡归一化：est_subjects（[{name,full,est}]）为单科标准结构；
    旧版 est_eng/est_gz（管综两栏）或未填科目在此补全，est 缺失记 None。"""
    student = dict(student)
    if not student.get("est_subjects"):
        struct = examstruct.exam_struct_for(student["target_code"])
        items = []
        for x in struct["subjects"]:
            est = None
            if "est_eng" in student:          # 旧管综信息卡
                est = student.get("est_gz") if x["full"] == 200 else student.get("est_eng")
            items.append({"name": x["name"], "full": x["full"], "est": est})
        student["est_subjects"] = items
    return student


def _fallback_copy(job_dir):
    """无 LLM 降级文案：只引用 L2 已有数字，不做任何推测。"""
    L2 = json.load(open(os.path.join(job_dir, "L2_analysis.json"), encoding="utf-8"))
    s, dash, pool = L2["student"], L2["dashboard"], L2["pool"]
    pos, single, tl = L2["positioning"], L2["single_check"], L2["timeline"]
    nt = dash["national_trend"][-1]
    pinned = next((p for p in pool if p.get("pinned")), None)
    ts_note = ("目标院校 %s 已在院校库中置顶标记（🎯）。" % pinned["school"]) if pinned else ""
    copy = {
        "c1": ("（离线文案）{n}（{c}）全国招生院校 {sc} 所，2027 拟招约 {st} 人；"
               "最近一年 A 区国家线总分 {a} 分（单科 {a100}/{a150}）。"
               "报考请以院校官方最新公告为准。").format(
                   n=s["target_name"], c=s["target_code"], sc=dash["school_count"],
                   st=dash["seats_total"], a=nt["a"], a100=nt["a_100"], a150=nt["a_150"]),
        "c2": ("（离线文案）你的预估总分 {t} 分，超最近一年 A 区国家线 {ov} 分；"
               "冲/稳/保三档候选分别为 {c}/{w}/{b} 所。" + ts_note).format(
                   t=s["est_total"], ov=pos["over_national"],
                   c=L2["band_count"]["冲"], w=L2["band_count"]["稳"], b=L2["band_count"]["保"]),
        "c3": "（离线文案）单科检测：%s。" % (single.get("msg") or "各科详见单科检测表"),
        "c5": "（离线文案）请结合各档院校历年线、招生人数与复录情况安排志愿顺序，数据以本报告表格为准。",
        "c6": "（离线文案）地区选择建议结合就业意向与调剂空间，B 区院校国家线低 10 分，可作为兜底选项。",
        "c7": "（离线文案）管综（199）含数学基础、逻辑推理、写作三部分，建议按模块分轮推进，真题至少两轮。",
        "c8": "（离线文案）复试专业课以目标院校官方指定书目为准，尽早收集历年复试真题与面试经验。",
        "c9": "（离线文案）关键节点以研招网与目标院校研究生院公告为准：9 月招生目录、10 月正式报名、"
              "12 月下旬初试、次年 3-4 月复试。",
        "c10": "（离线文案）复试占比各校不同，擦线进复试需提前准备专业课与英语口语；"
               "同时关注调剂系统开放时间，做好双轨准备。",
        "c11": "（离线文案）推免可行性取决于本科院校推免资格与个人排名，本报告按统考路径规划。",
        "c12": "（离线文案）若初试发挥不及预期：①关注 B 区院校调剂 ②评估二战成本 ③同步准备就业兜底。",
        "c13": "（离线文案）资源只推荐官方渠道：研招网（报名/调剂）、目标院校研究生院官网（大纲/目录/分数线）、"
               "中国高等教育学生信息网（学历学籍）。",
        "c14": "（离线文案）本报告全部数据来自公开渠道整理，分数线为历年复试线，仅供择校参考；"
               "最终以院校官方公告为准。祝备考顺利。",
    }
    c4 = {}
    for band in ("冲", "稳", "保"):
        rows = [p for p in pool if p.get("band") == band][:8]
        c4[band] = "\n".join(
            "%s@@%s" % (p["school"],
                        "近三年均线 %s 分，2027 拟招 %s 人（%s）。" % (
                            p.get("avg_line") or "—", p.get("seats_2027") or "—",
                            p.get("xxfs") or "全日制"))
            for p in rows) or "（本档无候选院校）"
    copy["c4"] = c4
    return copy


def run(student, job_dir, with_llm=True, progress=None):
    """跑完整 L1→L2→L3→L4，返回报告 html 绝对路径。progress(step) 回报阶段。"""
    student = _normalize_student(student)
    os.makedirs(job_dir, exist_ok=True)

    def log(step):
        if progress:
            progress(step)

    # L1 取数（monkeypatch 专业代码：模块全局在调用期才读取）
    log("L1")
    data_layer.ZYDM = student["target_code"]
    data_layer.EVAL_CODE = student["target_code"][:4]
    l1 = data_layer.L1()
    dash = l1.dashboard()
    pool = l1.pool()
    json.dump({"student": student, "dashboard": dash},
              open(os.path.join(job_dir, "L1_dashboard.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    json.dump(pool, open(os.path.join(job_dir, "L1_pool.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)

    # L2 分析
    log("L2")
    analysis.OUT = job_dir
    analysis.main()

    # L3 文案（DeepSeek；失败或无 key 时降级离线文案）
    log("L3")
    if with_llm:
        try:
            copywrite.OUT = job_dir
            copywrite.main()
        except Exception as e:
            print("[pipeline] L3 失败，降级离线文案: %r" % e)
            json.dump(_fallback_copy(job_dir),
                      open(os.path.join(job_dir, "L3_copy.json"), "w", encoding="utf-8"),
                      ensure_ascii=False, indent=1)
    else:
        json.dump(_fallback_copy(job_dir),
                  open(os.path.join(job_dir, "L3_copy.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)

    # L4 渲染
    log("L4")
    render.OUT = job_dir
    render.main()
    out = os.path.join(job_dir, "考研规划报告_测试版.html")
    final = os.path.join(job_dir, REPORT_NAME)
    if os.path.exists(out):
        os.replace(out, final)
    log("done")
    return final
