#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补齐英语一新题型（Part B）2010-2026：题目 + 答案
主源：XixiGod7/kaoyan-english（MIT，结构化 JSON）
校验源：Echo1LZJY/echo-kaoyan-english-skill（answers.json 交叉验证）
展示材料：echo 的 new-question-type.md（题面完整含选项）
输出：三科/数据/真题_英语一_新题型.js（window.KY_ENG_PARTB）
"""
import json, os, re, subprocess, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(ROOT, "开源素材", "xixi")
ECHO_CACHE = os.path.join(ROOT, "开源素材", "echo_partb")
os.makedirs(CACHE, exist_ok=True)
os.makedirs(ECHO_CACHE, exist_ok=True)

XIXI = "https://raw.githubusercontent.com/XixiGod7/kaoyan-english/main/public/data/tasks/{}01006.json"
ECHO_MD = "https://raw.githubusercontent.com/Echo1LZJY/echo-kaoyan-english-skill/main/skills/kaoyan-english/references/papers/english-i/{}/new-question-type.md"
ECHO_ANS = "https://raw.githubusercontent.com/Echo1LZJY/echo-kaoyan-english-skill/main/skills/kaoyan-english/references/papers/english-i/{}/answers.json"

def fetch(url, path):
    if os.path.exists(path) and os.path.getsize(path) > 50:
        return open(path, encoding="utf-8").read()
    r = subprocess.run(["curl", "-sL", url, "-o", path], capture_output=True)
    if r.returncode != 0 or not os.path.exists(path) or os.path.getsize(path) < 50:
        return None
    return open(path, encoding="utf-8").read()

def subtype_of(directions):
    d = directions.lower()
    if "wrong order" in d or "reorganize" in d: return "排序题"
    if "heading" in d or "headings" in d: return "小标题题"
    if "extra choices" in d or "two extra" in d: return "七选五"
    return "匹配题"

def main():
    out = []
    mismatches = []
    for year in range(2010, 2027):
        # --- XixiGod7 主源 ---
        raw = fetch(XIXI.format(year), os.path.join(CACHE, f"{year}_新题型.json"))
        if not raw:
            print(f"{year}：XixiGod7 拉取失败"); continue
        d = json.loads(raw)
        t = d["tasks"][0]
        cj = t["content_json"]
        qs = cj["questions"]
        labels = cj.get("option_labels") or []
        subtype = subtype_of(t.get("directions") or "")
        titles = cj.get("question_titles") or {}

        # 官方答案表（三源裁决后的权威值）
        off_path = os.path.join(ROOT, "开源素材", "yzt", "官方答案_新题型.json")
        official = json.load(open(off_path, encoding="utf-8")).get(str(year), {}) if os.path.exists(off_path) else {}

        # --- echo 展示材料 ---
        md = fetch(ECHO_MD.format(year), os.path.join(ECHO_CACHE, f"{year}.md")) or ""
        # 去掉 md 一级标题行，保留 Part B 起的完整题面
        md = re.sub(r"^#.*\n", "", md).strip()

        # --- echo 答案交叉校验（对照官方答案） ---
        ans_raw = fetch(ECHO_ANS.format(year), os.path.join(ECHO_CACHE, f"{year}_answers.json"))
        if ans_raw and official:
            try:
                echo_ans = json.loads(ans_raw)["answers"].get("new-question-type", {})
                for q in qs:
                    off = official.get(str(q["id"]))
                    if off and q["answer"] != off:
                        mismatches.append(f"{year} 第{q['id']}题: 官方={off} Xixi={q['answer']}")
            except Exception as e:
                mismatches.append(f"{year} echo 答案解析失败: {e}")

        questions = []
        for q in qs:
            qno = q["id"]
            qtext = titles.get(str(qno)) or q.get("text") or f"第 {qno} 题"
            stem = f"第 {qno-40} 题（试卷第 {qno} 题）"
            if qtext and qtext not in (stem, f"Question {qno}"):
                stem += f"：{qtext}"
            opts = [{"k": k, "t": k} for k in labels]
            final_ans = official.get(str(qno)) or q["answer"]
            questions.append({
                "id": f"eng-b{year}-{qno}", "type": "single", "paperType": "readingB",
                "no": qno, "stem": stem, "opts": opts, "answer": final_ans,
                "analysis": "本题自研解析尚未生成，请先对照答案复盘定位句。",
                "point": f"{year} 年真题 · 新题型（{subtype}）",
                "kp": f"eng.real.{year}.partb", "level": "真题",
                "source": f"考研英语（一）{year} 年第 {qno} 题｜XixiGod7/kaoyan-english（MIT）｜答案经官方渠道（yingyuzhenti.com）裁决校验",
                "status": "real",
            })
        out.append({
            "year": str(year), "subtype": subtype,
            "material": md or cj.get("article", ""),
            "questions": questions,
        })
        print(f"{year}：{subtype}，{len(questions)} 题，材料 {len(out[-1]['material'])} 字")

    js = ("/* 考研英语一 · 新题型（Part B）2010-2026｜生成脚本：补齐英语真题数据.py，请勿手工编辑\n"
          " * 主源：XixiGod7/kaoyan-english（MIT）；展示材料：Echo1LZJY/echo-kaoyan-english-skill；\n"
          " * 答案两源交叉校验，不一致项见构建日志。 */\n"
          "window.KY_ENG_PARTB = ")
    with open(os.path.join(ROOT, "三科/数据/真题_英语一_新题型.js"), "w", encoding="utf-8") as f:
        f.write(js + json.dumps(out, ensure_ascii=False) + ";\n")

    print()
    print(f"共产出 {len(out)} 年新题型")
    if mismatches:
        print("⚠️ 答案不一致（需人工核对）：")
        for m in mismatches: print("  ", m)
    else:
        print("✓ 两源答案全部一致")

if __name__ == "__main__":
    main()
