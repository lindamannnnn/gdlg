#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0102：武汉大学 2026 土木建筑工程学院数字修正（官方名单推算）。
背景: E5 抽样人工复核发现 0028 迁移中土木学院 PDF(土木建筑工程学院2026年硕士研究生复试成绩及结果.pdf)
      跨页第2页无表头,旧解析器 parse_both_ends_table 找不到表头丢弃整页13行(序号18-30),
      导致土木工程仅计11/11(实际17/17)、市政工程(含给排水等)3/3整组丢失。
修复: pipeline.parse_both_ends_table 支持续页继承前一页列映射后重解析核对。
内容: ① 土木工程 复试11→17、统考录取11→17、ratio 1.00
      ② 新增 市政工程(含给排水等) 085905 复试3/录取3
幂等: 按 (school, ky_year, college, code, major, direction) 先删后插。"""
import sqlite3, os

DB = os.path.join("数据", "qing.sqlite")

# (school, ky_year, college, code, major, direction, apply_cnt, admit_total, admit_tuimian,
#  admit_tongkao, ratio, source_site, source_label, article_url, article_title, source_url,
#  ratio_scope, data_kind, verified_at)
ROWS = [
('武汉大学', 2026, '土木建筑工程学院', '085901', '土木工程', '全日制', '17', '17', '', '17', '1.00',
 '武汉大学各学院官网', '武汉大学2026年硕士研究生复试成绩及拟录取名单公示(部分学院)',
 'https://civ.whu.edu.cn/info/1188/71011.htm', '武汉大学土木建筑工程学院2026年硕士研究生复试成绩及结果公示',
 '复录比管线/原始件/武汉大学/土木建筑工程学院_00.pdf',
 '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试17/拟录取17(含调剂0,含卓工专项8人/少干2人);'
 '0102修正:0028旧解析丢弃跨页无表头第2页13行,本行为重解析后正确数字',
 '官方名单推算', '2026-12-26'),
('武汉大学', 2026, '土木建筑工程学院', '085905', '市政工程(含给排水等)', '全日制', '3', '3', '', '3', '1.00',
 '武汉大学各学院官网', '武汉大学2026年硕士研究生复试成绩及拟录取名单公示(部分学院)',
 'https://civ.whu.edu.cn/info/1188/71011.htm', '武汉大学土木建筑工程学院2026年硕士研究生复试成绩及结果公示',
 '复录比管线/原始件/武汉大学/土木建筑工程学院_00.pdf',
 '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试3/拟录取3(含调剂0);'
 '0102新增:0028旧解析丢弃跨页无表头第2页致本组整组丢失,重解析找回',
 '官方名单推算', '2026-12-26'),
]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    # 0028 旧错行(code='' 土木工程 11/11)一并清除
    cur.execute("DELETE FROM baolu_ratio WHERE school='武汉大学' AND ky_year=2026 "
                "AND college='土木建筑工程学院' AND code='' AND major='土木工程' "
                "AND direction='全日制' AND data_kind='官方名单推算'")
    for r in ROWS:
        cur.execute(
            "DELETE FROM baolu_ratio WHERE school=? AND ky_year=? AND college=? "
            "AND code=? AND major=? AND direction=? AND data_kind='官方名单推算'",
            (r[0], r[1], r[2], r[3], r[4], r[5]))
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,"
        "admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,"
        "article_title,source_url,ratio_scope,data_kind,verified_at) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[武汉大学土木修正]',
          cur.execute("SELECT college,code,major,apply_cnt,admit_tongkao FROM baolu_ratio "
                      "WHERE school='武汉大学' AND college='土木建筑工程学院'").fetchall())
    con.close()

if __name__ == '__main__':
    main()
