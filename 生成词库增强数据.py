#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""考研英语词库增强：重分层 + 考义截取 + 真题例句 + 熟词僻义
输入：三科/英语/词汇数据_正式.js、三科/数据/真题_英语一.js、三科/英语/熟词僻义.json
输出：三科/英语/词汇数据_v2.js（window.KY_VOCAB_DATA 覆盖）
"""
import json, re, os

ROOT = os.path.dirname(os.path.abspath(__file__))

# ---------- 读词库 ----------
def load_vocab():
    raw = open(os.path.join(ROOT, "三科/英语/词汇数据_正式.js"), encoding="utf-8").read()
    return json.loads(raw[raw.index("{"):].rstrip().rstrip(";"))

# ---------- 读真题语料 ----------
def load_passages():
    raw = open(os.path.join(ROOT, "三科/数据/真题_英语一.js"), encoding="utf-8").read()
    body = raw[raw.index("var M = ") + 8:]
    body = body[:body.index(";\n")]  # M 对象结束
    M = json.loads(body)
    SEC = {"cloze": "完形", "new-question-type": "新题型"}
    out = []
    for k, text in M.items():
        year, sec = k.split("_", 1)
        label = SEC.get(sec) or ("阅读 Text " + sec.rsplit("-", 1)[1])
        out.append((year, label, text))
    return out

# ---------- 句子切分 ----------
def split_sents(text):
    text = re.sub(r"\s+", " ", text)
    # 去掉 Directions 段
    text = re.sub(r"^.*?Directions:.*?\(10 points\)", "", text, flags=re.I)
    sents = re.split(r"(?<=[.!?])\s+(?=[A-Z\"'])", text)
    return [s.strip() for s in sents if 25 <= len(s.strip()) <= 170]

# ---------- 词形还原（轻量） ----------
def lemma_candidates(tok):
    yield tok
    if tok.endswith("ies") and len(tok) > 4: yield tok[:-3] + "y"
    if tok.endswith("es") and len(tok) > 3: yield tok[:-2]
    if tok.endswith("s") and len(tok) > 3: yield tok[:-1]
    if tok.endswith("ed") and len(tok) > 4:
        yield tok[:-2]
        yield tok[:-1]            # hope+hoped→hope
    if tok.endswith("ing") and len(tok) > 5:
        yield tok[:-3]
        yield tok[:-3] + "e"      # make+making→make

def main():
    d = load_vocab()
    words = d["words"]
    vocab = {w["word"].lower(): w for w in words}

    # 1) 词频重分层：rank 小=高频。无词频的排到 L3
    sorted_w = sorted(words, key=lambda x: (x.get("freq") is None, x.get("freq") or 999999))
    for i, w in enumerate(sorted_w):
        w["layer"] = "L1" if i < 1500 else ("L2" if i < 4000 else "L3")

    # 2) 考义截取：前 2 义项为 senseExam，完整保留 senseFull
    for w in words:
        senses = [s.strip() for s in str(w.get("sense") or "").split("；") if s.strip()]
        w["senseFull"] = w.get("sense")
        w["senseExam"] = "；".join(senses[:2]) if senses else w.get("sense")

    # 3) 真题例句：每词匹配第一条合适真句
    passages = load_passages()
    matched = 0
    for year, label, text in passages:
        for sent in split_sents(text):
            toks = re.findall(r"[A-Za-z][a-z\-']+", sent)
            hit = set()
            for t in toks:
                for c in lemma_candidates(t.lower()):
                    if c in vocab and not vocab[c].get("sentenceReal"):
                        hit.add(c)
            for c in hit:
                w = vocab[c]
                w["sentence"] = sent
                w["sentenceZh"] = ""
                w["sentenceReal"] = True
                w["sentenceLabel"] = f"{year} 英一 · {label}"
                matched += 1
    # 去重计数修正（matched 含重复命中，以实际标记为准）
    real_cnt = sum(1 for w in words if w.get("sentenceReal"))

    # 4) 熟词僻义：读人工整理表
    rare_path = os.path.join(ROOT, "三科/英语/熟词僻义.json")
    rare_cnt = 0
    if os.path.exists(rare_path):
        rare_map = json.load(open(rare_path, encoding="utf-8"))
        for w in words:
            key = w["word"].lower()
            if key in rare_map:
                w["rare"] = rare_map[key]
                rare_cnt += 1

    d["meta"]["version"] = "P2-open-v2"
    d["meta"]["wordCount"] = len(words)
    d["meta"]["note"] = ("v2 增强：按词频重分层（L1 基础/L2 核心/L3 拔高）；senseExam 考义截取前 2 义项、"
                         "senseFull 保留完整释义；真题例句来自 2010-2026 英一开真题语料（cloze/阅读/新题型），"
                         "未匹配到真句的词保留词典例句（sentenceReal=false）；熟词僻义为自研整理。")
    out = ("/* 考研英语词汇工具 · v2 增强词库（生成脚本：生成词库增强数据.py，请勿手工编辑）\n"
           " * 变更：重分层 + 考义截取 + 真题例句 + 熟词僻义。源数据版权见 词汇数据_正式.js 头注释。 */\n"
           "window.KY_VOCAB_DATA = ")
    with open(os.path.join(ROOT, "三科/英语/词汇数据_v2.js"), "w", encoding="utf-8") as f:
        f.write(out + json.dumps(d, ensure_ascii=False) + ";\n")

    import collections
    layers = collections.Counter(w["layer"] for w in words)
    print(f"词数 {len(words)} | 分层 {dict(layers)}")
    print(f"真题例句 {real_cnt} 词 ({real_cnt*100//len(words)}%) | 熟词僻义 {rare_cnt} 词")
    print(f"输出 三科/英语/词汇数据_v2.js")

if __name__ == "__main__":
    main()
