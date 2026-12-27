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
    {'name': '厦门大学', 'code': '10384', 'agent': 'A', 'status': 'pending'},
    {'name': '中国海洋大学', 'code': '10423', 'agent': 'A', 'status': 'pending'},
    {'name': '中南财经政法大学', 'code': '10520', 'agent': 'A', 'status': 'pending'},
    {'name': '陕西师范大学', 'code': '10718', 'agent': 'A', 'status': 'pending'},
    {'name': '郑州大学', 'code': '10459', 'agent': 'A', 'status': 'pending'},
    # B 组（迁移 0120-0129）
    {'name': '南京师范大学', 'code': '10319', 'agent': 'B', 'status': 'pending'},
    {'name': '东北师范大学', 'code': '10200', 'agent': 'B', 'status': 'pending'},
    {'name': '西南大学', 'code': '10635', 'agent': 'B', 'status': 'pending'},
    {'name': '福州大学', 'code': '10386', 'agent': 'B', 'status': 'pending'},
    {'name': '南昌大学', 'code': '10403', 'agent': 'B', 'status': 'pending'},
    # C 组（迁移 0130-0139）
    {'name': '辽宁大学', 'code': '10140', 'agent': 'C', 'status': 'pending'},
    {'name': '贵州大学', 'code': '10657', 'agent': 'C', 'status': 'pending'},
    {'name': '江南大学', 'code': '10295', 'agent': 'C', 'status': 'pending'},
    {'name': '合肥工业大学', 'code': '10359', 'agent': 'C', 'status': 'pending'},
    {'name': '华中农业大学', 'code': '10504', 'agent': 'C', 'status': 'pending'},
    # D 组（迁移 0140-0149）
    {'name': '南京理工大学', 'code': '10288', 'agent': 'D', 'status': 'pending'},
    {'name': '河南大学', 'code': '10475', 'agent': 'D', 'status': 'pending'},
    {'name': '山西大学', 'code': '10108', 'agent': 'D', 'status': 'pending'},
    {'name': '首都师范大学', 'code': '10028', 'agent': 'D', 'status': 'pending'},
    {'name': '宁波大学', 'code': '11646', 'agent': 'D', 'status': 'pending'},
    # E 组（迁移 0150-0159）
    {'name': '青岛大学', 'code': '11065', 'agent': 'E', 'status': 'pending'},
    {'name': '河北大学', 'code': '10075', 'agent': 'E', 'status': 'pending'},
    {'name': '扬州大学', 'code': '11117', 'agent': 'E', 'status': 'pending'},
    {'name': '广州大学', 'code': '11078', 'agent': 'E', 'status': 'pending'},
    {'name': '山东师范大学', 'code': '10445', 'agent': 'E', 'status': 'pending'},
]

if __name__ == '__main__':
    print('第二批校数:', len(SCHOOLS2))
