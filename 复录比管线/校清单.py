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
    {'name': '华南师范大学', 'code': '10574', 'status': 'pending'},
    {'name': '西安交通大学', 'code': '10698', 'status': 'pending'},
    {'name': '南开大学', 'code': '10055', 'status': 'pending'},
    {'name': '暨南大学', 'code': '10559', 'status': 'pending'},
    {'name': '中国矿业大学', 'code': '10290', 'status': 'pending'},
    {'name': '深圳大学', 'code': '10590', 'status': 'pending'},
    {'name': '天津师范大学', 'code': '10065', 'status': 'pending'},
    {'name': '对外经济贸易大学', 'code': '10036', 'status': 'pending'},
    {'name': '上海师范大学', 'code': '10270', 'status': 'pending'},
    {'name': '浙江大学', 'code': '10335', 'status': 'pending'},
    {'name': '华南理工大学', 'code': '10561', 'status': 'pending'},
    {'name': '上海财经大学', 'code': '10272', 'status': 'pending'},
    {'name': '武汉大学', 'code': '10486', 'status': 'pending'},
    {'name': '云南大学', 'code': '10673', 'status': 'pending'},
    {'name': '东华大学', 'code': '10255', 'status': 'pending'},
    {'name': '浙江师范大学', 'code': '10345', 'status': 'pending'},
    {'name': '湖南师范大学', 'code': '10542', 'status': 'pending'},
    {'name': '大连理工大学', 'code': '10141', 'status': 'pending'},
    {'name': '南京农业大学', 'code': '10307', 'status': 'pending'},
    {'name': '西南财经大学', 'code': '10651', 'status': 'pending'},
    {'name': '江苏大学', 'code': '10299', 'status': 'pending'},
    {'name': '江西师范大学', 'code': '10414', 'status': 'pending'},
    {'name': '兰州大学', 'code': '10730', 'status': 'pending'},
    {'name': '东南大学', 'code': '10286', 'status': 'pending'},
    {'name': '苏州大学', 'code': '10285', 'status': 'pending'},
    {'name': '中央财经大学', 'code': '10034', 'status': 'pending'},
    {'name': '同济大学', 'code': '10247', 'status': 'pending'},
    {'name': '西北师范大学', 'code': '10736', 'status': 'pending'},
    {'name': '华侨大学', 'code': '10385', 'status': 'pending'},
    {'name': '南京邮电大学', 'code': '10293', 'status': 'pending'},
    {'name': '上海海事大学', 'code': '10254', 'status': 'pending'},
    {'name': '北京航空航天大学', 'code': '10006', 'status': 'pending'},
    {'name': '福建师范大学', 'code': '10394', 'status': 'pending'},
    {'name': '华东师范大学', 'code': '10269', 'status': 'pending'},
    {'name': '重庆工商大学', 'code': '11799', 'status': 'pending'},
    {'name': '河南师范大学', 'code': '10476', 'status': 'pending'},
    {'name': '首都经济贸易大学', 'code': '10038', 'status': 'pending'},
    {'name': '北京林业大学', 'code': '10022', 'status': 'pending'},
    {'name': '浙江工商大学', 'code': '10353', 'status': 'pending'},
    {'name': '南昌航空大学', 'code': '10406', 'status': 'pending'},
    {'name': '上海外国语大学', 'code': '10271', 'status': 'pending'},
    {'name': '北京邮电大学', 'code': '10013', 'status': 'pending'},
    {'name': '佛山大学', 'code': '11847', 'status': 'pending'},
    {'name': '国防科技大学', 'code': '91002', 'status': 'pending'},
    {'name': '中国地质大学(武汉)', 'code': '10491', 'status': 'pending'},
    # 补录 5 校（热门、公示规范）
    {'name': '中山大学', 'code': '10558', 'status': 'pending'},
    {'name': '北京师范大学', 'code': '10027', 'status': 'pending'},
    {'name': '复旦大学', 'code': '10246', 'status': 'pending'},
    {'name': '中国人民大学', 'code': '10002', 'status': 'pending'},
    {'name': '华中科技大学', 'code': '10487', 'status': 'pending'},
]

if __name__ == '__main__':
    print('试点校数:', len(SCHOOLS))
    from collections import Counter
    print(Counter(s['status'] for s in SCHOOLS))
