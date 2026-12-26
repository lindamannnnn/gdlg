#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0061：北京邮电大学 2026 复录比推算（官方名单推算）。
来源: 北京邮电大学各学院2026年硕士生招生复试结果(一志愿,双端表) — https://sice.bupt.edu.cn/info/1042/2674.htm
口径: 复录比=复试人数/统考录取(拟录取剔除可识别调剂,考生编号前5位!=学校代码10013)；
      apply_cnt=复试人数, admit_total=拟录取(未剔除), admit_tongkao=统考录取, ratio=复录比。
      复录比=一志愿复试人数÷一志愿拟录取。来源=各学院《2026年硕士生招生复试结果(一志愿)》双端表(是否拟录取列),考生编号15位前5位=10013; 剔除备注放弃/缺考行及复试成绩为0的未录取行;推免不在统考复试结果内; 调剂批次(单独公示)不含。覆盖1个学院; 全校一志愿复试30/一志愿录取30(校级统考拟录取名单2330人含递补/专项)。
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [('北京邮电大学', 2026, '数学科学学院', '070100', '数学', '', '30', '30', '', '30', '1.00', 'bupt.edu.cn', '北京邮电大学各学院2026年硕士生招生复试结果(一志愿,双端表)', 'https://sice.bupt.edu.cn/info/1042/2674.htm', '北京邮电大学2026年硕士研究生招生复试结果(一志愿)(分学院)', '复录比管线/原始件/北京邮电大学/', '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试30/拟录取30(含调剂0)；复录比=一志愿复试人数÷一志愿拟录取。来源=各学院《2026年硕士生招生复试结果(一志愿)》双端表(是否拟录取列),考生编号15位前5位=10013; 剔除备注放弃/缺考行及复试成绩为0的未录取行;推免不在统考复试结果内; 调剂批次(单独公示)不含。覆盖1个学院; 全校一志愿复试30/一志愿录取30(校级统考拟录取名单2330人含递补/专项)。', '官方名单推算', '2026-12-26'),]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='北京邮电大学' AND ky_year=2026 AND data_kind='官方名单推算'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[北京邮电大学]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='北京邮电大学' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
