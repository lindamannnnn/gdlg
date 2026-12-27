#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0299：红线剔除——安徽大学 2026 推算中 ratio<1.0 的 23 行。
背景：0260（T1 组 agent）违反质量红线，产出 23 行 ratio<1（如文学院中国现当代文学
复试 3 / 录取 18 = 0.17）。根因：安大部分学院复试成绩总表公示不全（撤页/分批），
复试端人数被低估，而拟录取端完整，导致 录取>复试。
处理：按红线规则（同 0155 四校先例），剔除这些组，记为该校已知缺口。
幂等：纯 DELETE，可重跑。"""
import sqlite3, os

DB = os.path.join("数据", "qing.sqlite")

def main():
    db = sqlite3.connect(DB)
    c = db.cursor()
    c.execute(
        """DELETE FROM baolu_ratio
           WHERE school='安徽大学' AND ky_year=2026 AND data_kind='官方名单推算'
             AND CAST(ratio AS REAL) < 1.0"""
    )
    n = c.rowcount
    db.commit()
    c.execute(
        "SELECT COUNT(*) FROM baolu_ratio WHERE school='安徽大学' AND ky_year=2026 AND data_kind='官方名单推算'"
    )
    remain = c.fetchone()[0]
    db.close()
    print(f"[安徽大学红线剔除] 删除 {n} 行 ratio<1, 剩余 {remain} 行")

if __name__ == "__main__":
    main()
