#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E5 第四批扩展 25 校清单（2026-12-27 立项）。
选取原则：fenshu 2025 年有线、前三批未覆盖，按专业数排序，211/双一流优先混入。
迁移号段（每 agent 一个 10 号段）：
  N: 0210-0219  O: 0220-0229  P: 0230-0239  Q: 0240-0249  R: 0250-0259
"""

SCHOOLS4 = [
    # N 组（迁移 0210-0219）——211/双一流优先
    {'name': '广西大学', 'code': '10593', 'agent': 'N', 'status': 'pending'},
    {'name': '华中师范大学', 'code': '10511', 'agent': 'N', 'status': 'pending'},
    {'name': '安徽大学', 'code': '10357', 'agent': 'N', 'status': 'pending'},
    {'name': '太原理工大学', 'code': '10112', 'agent': 'N', 'status': 'pending'},
    {'name': '东北农业大学', 'code': '10224', 'agent': 'N', 'status': 'pending'},
    # O 组（迁移 0220-0229）
    {'name': '石河子大学', 'code': '10759', 'agent': 'O', 'status': 'pending'},
    {'name': '南京信息工程大学', 'code': '10300', 'agent': 'O', 'status': 'pending'},
    {'name': '华南农业大学', 'code': '10564', 'agent': 'O', 'status': 'pending'},
    {'name': '新疆医科大学', 'code': '10760', 'agent': 'O', 'status': 'pending'},
    {'name': '福建农林大学', 'code': '10389', 'agent': 'O', 'status': 'pending'},
    # P 组（迁移 0230-0239）
    {'name': '新疆师范大学', 'code': '10762', 'agent': 'P', 'status': 'pending'},
    {'name': '安徽医科大学', 'code': '10366', 'agent': 'P', 'status': 'pending'},
    {'name': '云南民族大学', 'code': '10691', 'agent': 'P', 'status': 'pending'},
    {'name': '宁夏医科大学', 'code': '10752', 'agent': 'P', 'status': 'pending'},
    {'name': '内蒙古民族大学', 'code': '10136', 'agent': 'P', 'status': 'pending'},
    # Q 组（迁移 0240-0249）
    {'name': '山东第二医科大学', 'code': '10438', 'agent': 'Q', 'status': 'pending'},
    {'name': '佳木斯大学', 'code': '10222', 'agent': 'Q', 'status': 'pending'},
    {'name': '广东外语外贸大学', 'code': '11846', 'agent': 'Q', 'status': 'pending'},
    {'name': '广西医科大学', 'code': '10598', 'agent': 'Q', 'status': 'pending'},
    {'name': '安徽师范大学', 'code': '10370', 'agent': 'Q', 'status': 'pending'},
    # R 组（迁移 0250-0259）
    {'name': '燕山大学', 'code': '10216', 'agent': 'R', 'status': 'pending'},
    {'name': '武汉科技大学', 'code': '10488', 'agent': 'R', 'status': 'pending'},
    {'name': '内蒙古农业大学', 'code': '10129', 'agent': 'R', 'status': 'pending'},
    {'name': '西南医科大学', 'code': '10632', 'agent': 'R', 'status': 'pending'},
    {'name': '山东财经大学', 'code': '10456', 'agent': 'R', 'status': 'pending'},
]

if __name__ == '__main__':
    print('第四批校数:', len(SCHOOLS4))
