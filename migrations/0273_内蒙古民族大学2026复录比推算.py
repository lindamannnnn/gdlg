#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""迁移 0273：内蒙古民族大学 2026 复录比推算（官方名单推算）。
来源: 校级一志愿复试成绩及拟录取结果公示(残缺附件) — https://yjsy.imun.edu.cn/info/1083/1494.htm (404; 附件 __local/B/6E/7A/...11903.pdf 幸存)
口径: 复录比=复试人数/统考录取(拟录取剔除可识别调剂,考生编号前5位!=学校代码10136)；
      apply_cnt=复试人数, admit_total=拟录取(未剔除), admit_tongkao=统考录取, ratio=复录比。
      原公示页404,附件仅4学院21人(残缺);21人全部拟录取,ratio=1.00;调剂批未计
幂等: 按 (school, ky_year, data_kind) 先删后插。"""
import sqlite3, os, sys

DB = os.path.join("数据", "qing.sqlite")

ROWS = [('内蒙古民族大学', 2026, '临床医学院', '105708', '民族医学（含：藏医学、蒙医学等）', '全日制', '17', '17', '', '17', '1.00', 'yjsy.imun.edu.cn', '校级一志愿复试成绩及拟录取结果公示(残缺附件)', 'https://yjsy.imun.edu.cn/info/1083/1494.htm (404; 附件 __local/B/6E/7A/...11903.pdf 幸存)', '内蒙古民族大学2026年硕士研究生招生考试一志愿复试成绩及拟录取结果公示', '一志愿复试成绩及拟录取结果.pdf', '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试17/拟录取17(含调剂0)；原公示页404,附件仅4学院21人(残缺);21人全部拟录取,ratio=1.00;调剂批未计', '官方名单推算', '2026-12-27'),
('内蒙古民族大学', 2026, '外国语学院', '045108', '学科教学（英语）', '非全日制', '1', '1', '', '1', '1.00', 'yjsy.imun.edu.cn', '校级一志愿复试成绩及拟录取结果公示(残缺附件)', 'https://yjsy.imun.edu.cn/info/1083/1494.htm (404; 附件 __local/B/6E/7A/...11903.pdf 幸存)', '内蒙古民族大学2026年硕士研究生招生考试一志愿复试成绩及拟录取结果公示', '一志愿复试成绩及拟录取结果.pdf', '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试1/拟录取1(含调剂0)；原公示页404,附件仅4学院21人(残缺);21人全部拟录取,ratio=1.00;调剂批未计', '官方名单推算', '2026-12-27'),
('内蒙古民族大学', 2026, '管理学院', '125200', '公共管理', '非全日制', '2', '2', '', '2', '1.00', 'yjsy.imun.edu.cn', '校级一志愿复试成绩及拟录取结果公示(残缺附件)', 'https://yjsy.imun.edu.cn/info/1083/1494.htm (404; 附件 __local/B/6E/7A/...11903.pdf 幸存)', '内蒙古民族大学2026年硕士研究生招生考试一志愿复试成绩及拟录取结果公示', '一志愿复试成绩及拟录取结果.pdf', '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试2/拟录取2(含调剂0)；原公示页404,附件仅4学院21人(残缺);21人全部拟录取,ratio=1.00;调剂批未计', '官方名单推算', '2026-12-27'),
('内蒙古民族大学', 2026, '马克思主义学院', '030500', '马克思主义理论', '全日制', '1', '1', '', '1', '1.00', 'yjsy.imun.edu.cn', '校级一志愿复试成绩及拟录取结果公示(残缺附件)', 'https://yjsy.imun.edu.cn/info/1083/1494.htm (404; 附件 __local/B/6E/7A/...11903.pdf 幸存)', '内蒙古民族大学2026年硕士研究生招生考试一志愿复试成绩及拟录取结果公示', '一志愿复试成绩及拟录取结果.pdf', '复录比=复试人数/统考录取(拟录取剔除可识别调剂后)；复试1/拟录取1(含调剂0)；原公示页404,附件仅4学院21人(残缺);21人全部拟录取,ratio=1.00;调剂批未计', '官方名单推算', '2026-12-27'),]

def main():
    con = sqlite3.connect(DB)
    cur = con.cursor()
    cur.execute("DELETE FROM baolu_ratio WHERE school='内蒙古民族大学' AND ky_year=2026 AND data_kind='官方名单推算'")
    cur.executemany(
        "INSERT INTO baolu_ratio (school,ky_year,college,code,major,direction,apply_cnt,admit_total,admit_tuimian,admit_tongkao,ratio,source_site,source_label,article_url,article_title,source_url,ratio_scope,data_kind,verified_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        ROWS)
    con.commit()
    print('[内蒙古民族大学]', cur.execute("SELECT ky_year, data_kind, COUNT(*) FROM baolu_ratio WHERE school='内蒙古民族大学' GROUP BY ky_year, data_kind ORDER BY ky_year").fetchall())
    con.close()

if __name__ == '__main__':
    main()
