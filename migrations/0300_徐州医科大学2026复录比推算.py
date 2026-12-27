#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0300：徐州医科大学 2026 复录比推算（官方名单推算）。
来源: 徐州医科大学2026年硕士研究生一志愿复试名单+一志愿拟录取名单+拟录取名单(第二批) — https://yjs.xzhmu.edu.cn/info/1247/7072.htm
口径: 复录比=复试人数/统考录取(拟录取剔除可识别调剂,考生编号前5位!=学校代码10313)；
      apply_cnt=复试人数, admit_total=拟录取(未剔除), admit_tongkao=统考录取, ratio=复录比。
      校级名单按姓名排序、无学院/专业列且考生编号中间打码(前5位及年份位可见),无法拆分专业组,仅产出全校单组(partial);复试端=一志愿复试名单PDF938人(938个编号去重一致);录取端=一志愿拟录取名单PDF752人(全部10313编号)+第二批拟录取650人中本校编号68人(第二批582人为外校调剂,按编号前5位≠10313剔除);编号第6位年份码全为6,确认为2026届;学院级公示页检索未发现
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [('徐州医科大学', 2026, '全校(名单未区分学院专业)', '', '全校合计', '', '938', '1402', '', '820', '1.14', '徐州医科大学研究生院', '徐州医科大学2026年硕士研究生一志愿复试名单+一志愿拟录取名单+拟录取名单(第二批)', 'https://yjs.xzhmu.edu.cn/info/1247/7072.htm', '徐州医科大学2026年硕士研究生一志愿复试名单/一志愿拟录取名单/拟录取名单(第二批)', '复录比管线/原始件/徐州医科大学/', '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试938/拟录取1402(含调剂582)；校级名单按姓名排序、无学院/专业列且考生编号中间打码(前5位及年份位可见),无法拆分专业组,仅产出全校单组(partial);复试端=一志愿复试名单PDF938人(938个编号去重一致);录取端=一志愿拟录取名单PDF752人(全部10313编号)+第二批拟录取650人中本校编号68人(第二批582人为外校调剂,按编号前5位≠10313剔除);编号第6位年份码全为6,确认为2026届;学院级公示页检索未发现', '官方名单推算', '2026-12-27'),]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='徐州医科大学' AND ky_year=2026 AND data_kind='官方名单推算'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[徐州医科大学]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='徐州医科大学' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
