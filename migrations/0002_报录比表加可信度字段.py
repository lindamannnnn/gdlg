#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0002：baolu_ratio 加可信度字段并回填既有数据。

新增 4 列（幂等，已存在则跳过）：
  source_url   TEXT  来源 URL（新数据填官方页面地址；存量数据的来源引用在 article_url 字段，本列留空）
  ratio_scope  TEXT  口径（如「统考口径（不含专项计划）」「录取含推免」「仅报考（无录取对照）」）
  data_kind    TEXT  数据性质：官方 / 官方名单推算 / 第三方转载已核对 / 第三方汇总待核
  verified_at  TEXT  核对日期（存量回填统一标 2026-12-26，即本次回填核对日）

回填规则（按 source_site / source_label 判定）：
  data_kind   : label 含「转载」→ 第三方转载已核对；site=中国考研网 → 第三方汇总待核；其余 → 官方
  ratio_scope : 按 label 关键词映射，无匹配 → 未标注
"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()

    # 1) 加列（幂等）
    cols = {r[1] for r in cur.execute("PRAGMA table_info(baolu_ratio)")}
    for col, ddl in [
        ("source_url", "ALTER TABLE baolu_ratio ADD COLUMN source_url TEXT"),
        ("ratio_scope", "ALTER TABLE baolu_ratio ADD COLUMN ratio_scope TEXT"),
        ("data_kind", "ALTER TABLE baolu_ratio ADD COLUMN data_kind TEXT"),
        ("verified_at", "ALTER TABLE baolu_ratio ADD COLUMN verified_at TEXT"),
    ]:
        if col not in cols:
            cur.execute(ddl)
            print(f"[加列] {col}")
        else:
            print(f"[跳过] {col} 已存在")

    # 2) 回填（只动还没填的行，保证可重跑）
    rows = cur.execute(
        "SELECT rowid, source_site, source_label FROM baolu_ratio WHERE data_kind IS NULL"
    ).fetchall()
    print(f"[回填] 待处理 {len(rows)} 行")

    n = 0
    for rowid, site, label in rows:
        label = label or ""
        if "转载" in label:
            kind = "第三方转载已核对"
        elif site == "中国考研网":
            kind = "第三方汇总待核"
        else:
            kind = "官方"

        scope = "未标注"
        rules = [
            (["不含各类专项计划"], "统考口径（不含专项计划）"),
            (["含推免"], "录取含推免"),
            (["统考报考"], "统考报考口径"),
            (["网报", "统考录取", "推免"], "网报/统考录取/推免分列"),
            (["仅报考"], "仅报考（无录取对照）"),
            (["仅录取"], "仅录取口径"),
            (["计划录取"], "计划录取口径"),
        ]
        for keys, val in rules:
            if all(k in label for k in keys):
                scope = val
                break

        cur.execute(
            "UPDATE baolu_ratio SET data_kind=?, ratio_scope=?, verified_at=? WHERE rowid=?",
            (kind, scope, "2026-12-26", rowid),
        )
        n += 1

    con.commit()

    # 3) 校验输出
    print("[结果] data_kind 分布:",
          cur.execute("SELECT data_kind, COUNT(*) FROM baolu_ratio GROUP BY data_kind").fetchall())
    print("[结果] ratio_scope 分布:",
          cur.execute("SELECT ratio_scope, COUNT(*) FROM baolu_ratio GROUP BY ratio_scope ORDER BY COUNT(*) DESC").fetchall())
    con.close()

if __name__ == "__main__":
    sys.exit(main())
