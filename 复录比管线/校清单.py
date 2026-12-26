#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E5 试点 50 校清单。
选取原则：qing.sqlite baolu_ratio 已有数据的 45 校（数据热度高、用户关注）+
5 所热门补录校（中山大学/北京师范大学/复旦大学/中国人民大学/华中科技大学）。
code = 教育部学校代码（用于调剂识别：考生编号前 5 位 != code → 调剂生）。
status: pending/done/skip（skip 记原因）
"""

SCHOOLS = [
    # (校名, 学校代码, 备注)
    {'name': '华南师范大学', 'code': '10574', 'status': 'done'},
    {'name': '西安交通大学', 'code': '10698', 'status': 'skip(复试端仅个别学院公开,多数学复试成绩在登录系统内)'},
    {'name': '南开大学', 'code': '10055', 'status': 'done'},
    {'name': '暨南大学', 'code': '10559', 'status': 'skip(公示期后410撤下,镜像无附件)'},
    {'name': '中国矿业大学', 'code': '10290', 'status': 'skip(公开渠道未见双端名单)'},
    {'name': '深圳大学', 'code': '10590', 'status': 'done'},
    {'name': '天津师范大学', 'code': '10065', 'status': 'done(部分)'},
    {'name': '对外经济贸易大学', 'code': '10036', 'status': 'done(官方报录比统计表86行)'},
    {'name': '上海师范大学', 'code': '10270', 'status': 'done(部分:校级名单撤下,5学院一志愿双端)'},
    {'name': '浙江大学', 'code': '10335', 'status': 'skip(2026文件未被索引)'},
    {'name': '华南理工大学', 'code': '10561', 'status': 'done(部分:OCR录取端+42源复试端,多学院复试端撤下)'},
    {'name': '上海财经大学', 'code': '10272', 'status': 'done'},
    {'name': '武汉大学', 'code': '10486', 'status': 'done'},
    {'name': '云南大学', 'code': '10673', 'status': 'done'},
    {'name': '东华大学', 'code': '10255', 'status': 'skip(复试端不公开,仅系统告知本人)'},
    {'name': '浙江师范大学', 'code': '10345', 'status': 'done'},
    {'name': '湖南师范大学', 'code': '10542', 'status': 'done'},
    {'name': '大连理工大学', 'code': '10141', 'status': 'done(部分:4附件撤权,12学院仅复试端)'},
    {'name': '南京农业大学', 'code': '10307', 'status': 'done(官方报录比109行)'},
    {'name': '西南财经大学', 'code': '10651', 'status': 'done'},
    {'name': '江苏大学', 'code': '10299', 'status': 'done'},
    {'name': '江西师范大学', 'code': '10414', 'status': 'done'},
    {'name': '兰州大学', 'code': '10730', 'status': 'done'},
    {'name': '东南大学', 'code': '10286', 'status': 'done(部分:41院系页公示期后撤下,仅3院系7组自洽)'},
    {'name': '苏州大学', 'code': '10285', 'status': 'done'},
    {'name': '中央财经大学', 'code': '10034', 'status': 'done'},
    {'name': '同济大学', 'code': '10247', 'status': 'done'},
    {'name': '西北师范大学', 'code': '10736', 'status': 'done'},
    {'name': '华侨大学', 'code': '10385', 'status': 'done'},
    {'name': '南京邮电大学', 'code': '10293', 'status': 'done'},
    {'name': '上海海事大学', 'code': '10254', 'status': 'skip(校级复试名单从未公示)'},
    {'name': '北京航空航天大学', 'code': '10006', 'status': 'done'},
    {'name': '福建师范大学', 'code': '10394', 'status': 'done'},
    {'name': '华东师范大学', 'code': '10269', 'status': 'done'},
    {'name': '重庆工商大学', 'code': '11799', 'status': 'done'},
    {'name': '河南师范大学', 'code': '10476', 'status': 'done(部分)'},
    {'name': '首都经济贸易大学', 'code': '10038', 'status': 'done'},
    {'name': '北京林业大学', 'code': '10022', 'status': 'skip(录取端全面缺失)'},
    {'name': '浙江工商大学', 'code': '10353', 'status': 'done'},
    {'name': '南昌航空大学', 'code': '10406', 'status': 'done'},
    {'name': '上海外国语大学', 'code': '10271', 'status': 'done'},
    {'name': '北京邮电大学', 'code': '10013', 'status': 'done(部分:瑞数拦截仅1学院1行)'},
    {'name': '佛山大学', 'code': '11847', 'status': 'done'},
    {'name': '国防科技大学', 'code': '91002', 'status': 'skip(军校无公开名单)'},
    {'name': '中国地质大学(武汉)', 'code': '10491', 'status': 'done'},
    # 补录 5 校（热门、公示规范）
    {'name': '中山大学', 'code': '10558', 'status': 'done'},
    {'name': '北京师范大学', 'code': '10027', 'status': 'skip(无公开名单)'},
    {'name': '复旦大学', 'code': '10246', 'status': 'done'},
    {'name': '中国人民大学', 'code': '10002', 'status': 'done'},
    {'name': '华中科技大学', 'code': '10487', 'status': 'done'},
]

if __name__ == '__main__':
    print('试点校数:', len(SCHOOLS))
    from collections import Counter
    print(Counter(s['status'] for s in SCHOOLS))
