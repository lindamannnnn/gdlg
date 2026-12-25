#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补齐英语一主观题（翻译 + 写作）2010-2026
翻译：echo translation.md（题面+划线句）+ XixiGod7 passages/details（全文+逐句参考译文+语法拆解）
写作：echo writing.md（题目要求）+ XixiGod7 papers 整卷（范文逐句中英对照）
输出：三科/数据/真题_英语一_主观题.js（window.KY_ENG_SUBJ）
注意：XixiGod7 的译文/范文为站方编写（非官方），页面展示时须标注「非官方参考」。
"""
import json, os, re, subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
C1 = os.path.join(ROOT, "开源素材", "xixi")
C2 = os.path.join(ROOT, "开源素材", "echo_partb")
os.makedirs(C1, exist_ok=True); os.makedirs(C2, exist_ok=True)

def fetch(url, path, minsize=50):
    if os.path.exists(path) and os.path.getsize(path) > minsize:
        return open(path, encoding="utf-8").read()
    subprocess.run(["curl", "-sL", "--retry", "3", url, "-o", path], capture_output=True)
    if not os.path.exists(path) or os.path.getsize(path) < minsize:
        return None
    return open(path, encoding="utf-8").read()

XIXI_TR_PASS = "https://raw.githubusercontent.com/XixiGod7/kaoyan-english/main/public/data/translation/passages/{}.json"
XIXI_TR_DET = "https://raw.githubusercontent.com/XixiGod7/kaoyan-english/main/public/data/translation/details/{}-t5.json"
XIXI_PAPER = "https://raw.githubusercontent.com/XixiGod7/kaoyan-english/main/public/data/papers/{}.json"
ECHO_TR = "https://raw.githubusercontent.com/Echo1LZJY/echo-kaoyan-english-skill/main/skills/kaoyan-english/references/papers/english-i/{}/translation.md"
ECHO_WR = "https://raw.githubusercontent.com/Echo1LZJY/echo-kaoyan-english-skill/main/skills/kaoyan-english/references/papers/english-i/{}/writing.md"

def main():
    translations, writings = [], []
    for year in range(2010, 2027):
        # ---------- 翻译 ----------
        md = fetch(ECHO_TR.format(year), os.path.join(C2, f"{year}_translation.md")) or ""
        md = re.sub(r"^#.*\n", "", md).strip()
        det_raw = fetch(XIXI_TR_DET.format(year), os.path.join(C1, f"{year}_翻译详解.json"), 200)
        sentences = []
        if det_raw:
            try:
                det = json.loads(det_raw)
                for s in det.get("sentences", []):
                    sentences.append({
                        "no": None,  # 后面按顺序补 46-50
                        "en": s.get("s", ""),
                        "zh": s.get("zh", ""),
                        "trunk": s.get("trunk", {}),
                        "components": [{"t": c.get("成分类型", ""), "src": c.get("原文", ""), "zh": c.get("中文翻译", "")} for c in (s.get("components") or [])],
                    })
            except Exception as e:
                print(f"{year} 翻译详解解析失败: {e}")
        for i, s in enumerate(sentences):
            s["no"] = 46 + i
        translations.append({"year": str(year), "material": md, "sentences": sentences})

        # ---------- 写作 ----------
        wr_md = fetch(ECHO_WR.format(year), os.path.join(C2, f"{year}_writing.md")) or ""
        wr_md = re.sub(r"^#.*\n", "", wr_md).strip()
        paper_raw = fetch(XIXI_PAPER.format(year), os.path.join(C1, f"{year}_整卷.json"), 10000)
        partA, partB = {}, {}
        if paper_raw:
            try:
                paper = json.loads(paper_raw)
                wt = [t for t in paper["tasks"] if t["meta"].get("category") == "writing"]
                for i, t in enumerate(wt[:2]):
                    det = t.get("detail", {})
                    sample = [{"en": s.get("en_text", ""), "cn": s.get("cn_text", "")} for s in (det.get("sentences") or [])]
                    entry = {"directions": (det.get("article") or "").strip(), "sample": sample}
                    if i == 0: partA = entry
                    else: partB = entry
            except Exception as e:
                print(f"{year} 整卷写作解析失败: {e}")
        writings.append({"year": str(year), "material": wr_md, "partA": partA, "partB": partB})
        print(f"{year}：翻译划线句 {len(sentences)}，写作范文 小{len(partA.get('sample',[]))}句/大{len(partB.get('sample',[]))}句")

    out = {"translation": translations, "writing": writings}
    js = ("/* 考研英语一 · 主观题（翻译+写作）2010-2026｜生成脚本：补齐英语主观题.py，请勿手工编辑\n"
          " * 题面：Echo1LZJY/echo-kaoyan-english-skill；参考译文/范文：XixiGod7/kaoyan-english（MIT）。\n"
          " * 注意：译文与范文为站方编写/AI 生成，页面须标注「非官方参考」。 */\n"
          "window.KY_ENG_SUBJ = ")
    with open(os.path.join(ROOT, "三科/数据/真题_英语一_主观题.js"), "w", encoding="utf-8") as f:
        f.write(js + json.dumps(out, ensure_ascii=False) + ";\n")
    print(f"\n产出 {len(translations)} 年翻译 + {len(writings)} 年写作")

if __name__ == "__main__":
    main()
