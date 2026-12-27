#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E5 第三批扩展 25 校清单（2026-12-27 立项，待 F/G 收尾组完成后开跑）。
选取原则：fenshu 2025 年有线、前两批未覆盖；全部 985/211 优先 + 按专业数排序的热门双非。
code = 教育部学校代码 5 位（调剂识别用）。
迁移号段（每 agent 一个 10 号段）：
  H: 0160-0169  I: 0170-0179  J: 0180-0189  K: 0190-0199  L: 0200-0209
"""

SCHOOLS3 = [
    # H 组（迁移 0160-0169）——985/211
    {'name': '上海交通大学', 'code': '10248', 'agent': 'H', 'status': 'done(28行)'},
    {'name': '西北农林科技大学', 'code': '10712', 'agent': 'H', 'status': 'done(14行)'},
    {'name': '西南交通大学', 'code': '10613', 'agent': 'H', 'status': 'done(28行)'},
    {'name': '武汉理工大学', 'code': '10497', 'agent': 'H', 'status': 'done(103行)'},
    {'name': '上海大学', 'code': '10280', 'agent': 'H', 'status': 'partial(8行)'},
    # I 组（迁移 0170-0179）
    {'name': '青海大学', 'code': '10743', 'agent': 'I', 'status': 'done(78行)'},
    {'name': '海南大学', 'code': '10589', 'agent': 'I', 'status': 'done(87行)'},
    {'name': '昆明理工大学', 'code': '10674', 'agent': 'I', 'status': 'done(176行)'},
    {'name': '黑龙江大学', 'code': '10212', 'agent': 'I', 'status': 'done(166行)'},
    {'name': '南通大学', 'code': '10304', 'agent': 'I', 'status': 'done(38行)'},
    # J 组（迁移 0180-0189）
    {'name': '云南师范大学', 'code': '10681', 'agent': 'J', 'status': 'done(141行)'},
    {'name': '贵州师范大学', 'code': '10663', 'agent': 'J', 'status': 'partial(15行)'},
    {'name': '北华大学', 'code': '10201', 'agent': 'J', 'status': 'done(38行)'},
    {'name': '河南科技大学', 'code': '10464', 'agent': 'J', 'status': 'done(60行)'},
    {'name': '华北理工大学', 'code': '10081', 'agent': 'J', 'status': 'skip(公示撤页零快照)'},
    # K 组（迁移 0190-0199）
    {'name': '杭州师范大学', 'code': '10346', 'agent': 'K', 'status': 'partial(1行,断档薄产)'},
    {'name': '辽宁师范大学', 'code': '10165', 'agent': 'K', 'status': 'done(116行)'},
    {'name': '长江大学', 'code': '10489', 'agent': 'K', 'status': 'partial(15行)'},
    {'name': '沈阳师范大学', 'code': '10166', 'agent': 'K', 'status': 'skip(附件撤空)'},
    {'name': '河北师范大学', 'code': '10094', 'agent': 'K', 'status': 'done(111行,官方报录比)'},
    # L 组（迁移 0200-0209）
    {'name': '武汉工程大学', 'code': '10490', 'agent': 'L', 'status': 'done(50行)'},
    {'name': '兰州理工大学', 'code': '10731', 'agent': 'L', 'status': 'done(22行)'},
    {'name': '中国社会科学院大学', 'code': '14596', 'agent': 'L', 'status': 'done(12行)'},
    {'name': '重庆医科大学', 'code': '10631', 'agent': 'L', 'status': 'done(131行)'},
    {'name': '内蒙古科技大学', 'code': '10127', 'agent': 'L', 'status': 'done(43行)'},
]

if __name__ == '__main__':
    print('第三批校数:', len(SCHOOLS3))
