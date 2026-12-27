#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0155：红线剔除——删除第二批 E 组四校 ratio<1 的推算行。
背景: E 组 agent 违反质量红线（复录比必须>=1，复试端不全的专业组不产出），
      河北大学/广州大学/山东师范大学/扬州大学共产出 40 行 ratio<1 的
      2026 官方名单推算行（复试端公示不全或撤页导致分母>分子，数据不可靠）。
动作: 按 (school, ky_year=2026, data_kind='官方名单推算') 且 CAST(ratio AS REAL)<1
      删除；ratio 为空的行视同 0 一并删除。幂等可重放。
"""
import os
import sqlite3

DB = os.path.join("数据", "qing.sqlite")
SCHOOLS = ("河北大学", "广州大学", "山东师范大学", "扬州大学")


def main():
    print("迁移 0155：剔除四校 ratio<1 的 2026 推算行")
    db = sqlite3.connect(DB)
    cur = db.execute(
        "DELETE FROM baolu_ratio WHERE ky_year=2026"
        " AND data_kind='官方名单推算'"
        " AND school IN (%s)" % ",".join("?" * len(SCHOOLS)) +
        " AND CAST(CASE WHEN ratio='' OR ratio IS NULL THEN '0' ELSE ratio END AS REAL) < 1",
        SCHOOLS)
    print("删除行数:", cur.rowcount)
    db.commit()
    left = db.execute(
        "SELECT COUNT(*) FROM baolu_ratio WHERE ky_year=2026"
        " AND data_kind='官方名单推算'"
        " AND CAST(CASE WHEN ratio='' OR ratio IS NULL THEN '0' ELSE ratio END AS REAL) < 1"
    ).fetchone()[0]
    print("全库 2026 推算 ratio<1 剩余:", left)
    db.close()


if __name__ == "__main__":
    main()
