#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清洗英语真题数据：截掉选项文本里被错误拼接的解析内容（## Echo ...）。
规则：选项文本（"t":"..."）中出现「 ##」或「###」处截断——正常英文选项不会含 markdown 标记。
处理前自动备份 .bak。
"""
import re, os, shutil

F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "三科/数据/真题_英语一.js")

raw = open(F, encoding="utf-8").read()
shutil.copyfile(F, F + ".bak")

OPT = re.compile(r'("t":"(?:[^"\\]|\\.)*?)("(?:,|}))')

fixed = 0
def clean(m):
    global fixed
    val = m.group(1)
    cut = -1
    for marker in [" ##", " ###", "## Echo", "### "]:
        i = val.find(marker)
        if i >= 0 and (cut < 0 or i < cut):
            cut = i
    if cut >= 0:
        fixed += 1
        return val[:cut].rstrip() + m.group(2)
    return m.group(0)

out = OPT.sub(clean, raw)
open(F, "w", encoding="utf-8").write(out)

# 复检：不应再有污染
left = len(re.findall(r'"t":"(?:[^"\\]|\\.)*?(?:##|###)', out))
print(f"清洗 {fixed} 处选项污染；复检残留 {left}")
