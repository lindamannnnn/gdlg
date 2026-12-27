#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0190：杭州师范大学 2026 复录比推算（官方名单推算）。
来源: 杭州师范大学阿里巴巴商学院2026年MBA招生复试名单+拟录取名单(非全日制一志愿) — https://alimba.hznu.edu.cn/c/2026-03-29/3184183.shtml
口径: 复录比=复试人数/统考录取(拟录取剔除可识别调剂,考生编号前5位!=学校代码10346)；
      apply_cnt=复试人数, admit_total=拟录取(未剔除), admit_tongkao=统考录取, ratio=复录比。
      PARTIAL仅阿里巴巴商学院MBA非全1组;一志愿双端(复试名单PDF+拟录取名单PDF),全校其余学院名单公示期结束撤下无法采集
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [('杭州师范大学', 2026, '阿里巴巴商学院', '125100', '工商管理', '非全日制', '10', '10', '', '10', '1.00', '杭州师范大学阿里巴巴商学院', '杭州师范大学阿里巴巴商学院2026年MBA招生复试名单+拟录取名单(非全日制一志愿)', 'https://alimba.hznu.edu.cn/c/2026-03-29/3184183.shtml', '杭州师范大学阿里巴巴商学院2026年MBA招生拟录取名单(非全日制一志愿)', '复录比管线/原始件/杭州师范大学/', '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试10/拟录取10(含调剂0)；PARTIAL仅阿里巴巴商学院MBA非全1组;一志愿双端(复试名单PDF+拟录取名单PDF),全校其余学院名单公示期结束撤下无法采集', '官方名单推算', '2026-12-27'),]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='杭州师范大学' AND ky_year=2026 AND data_kind='官方名单推算'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[杭州师范大学]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='杭州师范大学' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
