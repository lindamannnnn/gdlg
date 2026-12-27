#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E5 第二批扩展 25 校清单（2026-12-27 立项）。
选取原则：fenshu 2025 年有线且专业数多、第一批 50 校未覆盖；
优先 985/211/双一流 + 热门双非（用户关注度高）。
code = 教育部学校代码 5 位（调剂识别用：考生编号前 5 位 != code → 调剂生）。
status: pending/done/partial/skip（skip 记原因）——由项目负责人统一更新。
迁移号段（AGENT 并行隔离，每 agent 一个 10 号段）：
  A: 0110-0119  B: 0120-0129  C: 0130-0139  D: 0140-0149  E: 0150-0159
"""

SCHOOLS2 = [
    # A 组（迁移 0110-0119）
    {'name': '厦门大学', 'code': '10384', 'agent': 'A', 'status': 'partial(16行,复试端大面积撤页)'},
    {'name': '中国海洋大学', 'code': '10423', 'agent': 'A', 'status': 'skip(录取端撤页+论坛付费附件)'},
    {'name': '中南财经政法大学', 'code': '10520', 'agent': 'A', 'status': 'done(91行)'},
    {'name': '陕西师范大学', 'code': '10718', 'agent': 'A', 'status': 'done(85行)'},
    {'name': '郑州大学', 'code': '10459', 'agent': 'A', 'status': 'partial(26行,验证码门)'},
    # B 组（迁移 0120-0129）
    {'name': '南京师范大学', 'code': '10319', 'agent': 'B', 'status': 'partial(27行)'},
    {'name': '东北师范大学', 'code': '10200', 'agent': 'B', 'status': 'done(69行)'},
    {'name': '西南大学', 'code': '10635', 'agent': 'B', 'status': 'skip(公示撤页)'},
    {'name': '福州大学', 'code': '10386', 'agent': 'B', 'status': 'done(109行)'},
    {'name': '南昌大学', 'code': '10403', 'agent': 'B', 'status': 'done(208行)'},
    # C 组（迁移 0130-0139）
    {'name': '辽宁大学', 'code': '10140', 'agent': 'C', 'status': 'done(130行)'},
    {'name': '贵州大学', 'code': '10657', 'agent': 'C', 'status': 'skip(拟录取五批撤稿404)'},
    {'name': '江南大学', 'code': '10295', 'agent': 'C', 'status': 'done(35行)'},
    {'name': '合肥工业大学', 'code': '10359', 'agent': 'C', 'status': 'partial(6行,代码空)'},
    {'name': '华中农业大学', 'code': '10504', 'agent': 'C', 'status': 'done(65行)'},
    # D 组（迁移 0140-0149）
    {'name': '南京理工大学', 'code': '10288', 'agent': 'D', 'status': 'skip(410撤页)'},
    {'name': '河南大学', 'code': '10475', 'agent': 'D', 'status': 'partial(88行,26/41单位)'},
    {'name': '山西大学', 'code': '10108', 'agent': 'D', 'status': 'done(139行)'},
    {'name': '首都师范大学', 'code': '10028', 'agent': 'D', 'status': 'skip(撤页未存档)'},
    {'name': '宁波大学', 'code': '11646', 'agent': 'D', 'status': 'done(138行,官方报录比)'},
    # E 组（迁移 0150-0159）
    {'name': '青岛大学', 'code': '11065', 'agent': 'E', 'status': 'skip(录取端撤页)'},
    {'name': '河北大学', 'code': '10075', 'agent': 'E', 'status': 'done(134行)'},
    {'name': '扬州大学', 'code': '11117', 'agent': 'E', 'status': 'done(142行)'},
    {'name': '广州大学', 'code': '11078', 'agent': 'E', 'status': 'done(102行)'},
    {'name': '山东师范大学', 'code': '10445', 'agent': 'E', 'status': 'done(129行)'},
]

if __name__ == '__main__':
    print('第二批校数:', len(SCHOOLS2))
