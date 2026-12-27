#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E5 第四批扩展 25 校清单（2026-12-27 立项）。
选取原则：fenshu 2025 年有线、前三批未覆盖，按专业数排序，211/双一流优先混入。
迁移号段（每 agent 一个 10 号段）：
  N: 0210-0219  O: 0220-0229  P: 0230-0239  Q: 0240-0249  R: 0250-0259
  S1(收尾): 0260-0269  S2(收尾): 0270-0279  S3(收尾): 0280-0289
状态说明（2026-12-27 19:35 更新）：
  入库 12 校 / skip 3 校 / 收尾 S1-S3 组在跑 10 校
"""

SCHOOLS4 = [
    # N 组（迁移 0210-0219）——211/双一流优先
    {'name': '广西大学', 'code': '10593', 'agent': 'N→S1', 'status': 'skip',
     'note': '校级拟录取公示404, chinakaoyan/kybgz/educity镜像全失效'},
    {'name': '华中师范大学', 'code': '10511', 'agent': 'N→T1', 'status': 'done', 'rows': 88, 'mig': '0262',
     'note': 'partial：缺006公共管理/017音乐/026法学/037伍伦贡4单位(captcha拦截)'},
    {'name': '安徽大学', 'code': '10357', 'agent': 'N→T1', 'status': 'done', 'rows': 121, 'mig': '0261',
     'note': '0260系旧年文件误产已整体替换; 0261=2026届真实双端(复试笔试考场xlsx+成绩总表pdf)'},
    {'name': '太原理工大学', 'code': '10112', 'agent': 'N', 'status': 'done', 'rows': 87, 'mig': '0213'},
    {'name': '东北农业大学', 'code': '10224', 'agent': 'N', 'status': 'done', 'rows': 89, 'mig': '0214'},
    # O 组（迁移 0220-0229）
    {'name': '石河子大学', 'code': '10759', 'agent': 'O', 'status': 'done', 'rows': 17, 'mig': '0220'},
    {'name': '南京信息工程大学', 'code': '10300', 'agent': 'O', 'status': 'done', 'rows': 107, 'mig': '0221'},
    {'name': '华南农业大学', 'code': '10564', 'agent': 'O', 'status': 'done', 'rows': 82, 'mig': '0222'},
    {'name': '新疆医科大学', 'code': '10760', 'agent': 'O', 'status': 'done', 'rows': 135, 'mig': '0223'},
    {'name': '福建农林大学', 'code': '10389', 'agent': 'O→T2', 'status': 'done', 'rows': 10, 'mig': '0270',
     'note': 'partial：仅食品/植保2学院双端齐全; 校级拟录取410撤页'},
    # P 组（迁移 0230-0239）
    {'name': '新疆师范大学', 'code': '10762', 'agent': 'P', 'status': 'done', 'rows': 74, 'mig': '0230'},
    {'name': '安徽医科大学', 'code': '10366', 'agent': 'P→T2', 'status': 'done', 'rows': 53, 'mig': '0271',
     'note': 'partial：6/28单位双端(一附院456/318); 余缺端记problems'},
    {'name': '云南民族大学', 'code': '10691', 'agent': 'P', 'status': 'done', 'rows': 23, 'mig': '0232',
     'note': 'partial：仅文/教育/社会/马克思 4 学院双端公示'},
    {'name': '宁夏医科大学', 'code': '10752', 'agent': 'P→T2', 'status': 'done', 'rows': 92, 'mig': '0272'},
    {'name': '内蒙古民族大学', 'code': '10136', 'agent': 'P→T2', 'status': 'done', 'rows': 4, 'mig': '0273',
     'note': '严重残缺：校级404, 仅4学院21人; educity证实完整名单在小程序内不可得'},
    # Q 组（迁移 0240-0249）
    {'name': '山东第二医科大学', 'code': '10438', 'agent': 'Q→T3b', 'status': 'skip',
     'note': '校+学院2026名单公示结束整体撤件; 镜像打码/付费墙'},
    {'name': '佳木斯大学', 'code': '10222', 'agent': 'Q→T3b', 'status': 'skip',
     'note': '录取端519人有效但校级从未公布复试名单, 学院级全撤'},
    {'name': '广东外语外贸大学', 'code': '11846', 'agent': 'Q', 'status': 'done', 'rows': 218, 'mig': '0242'},
    {'name': '广西医科大学', 'code': '10598', 'agent': 'Q→T3b', 'status': 'skip',
     'note': '校级复试名单无专业字段无法聚合; 拟录取公示删页'},
    {'name': '安徽师范大学', 'code': '10370', 'agent': 'Q', 'status': 'done', 'rows': 127, 'mig': '0244',
     'note': 'agent改已应用迁移+5行, 已重放同步(122→127)'},
    # R 组（迁移 0250-0259）
    {'name': '燕山大学', 'code': '10216', 'agent': 'R', 'status': 'skip', 'note': '公示撤页'},
    {'name': '武汉科技大学', 'code': '10488', 'agent': 'R2', 'status': 'done', 'rows': 26, 'mig': '0251'},
    {'name': '内蒙古农业大学', 'code': '10129', 'agent': 'R2', 'status': 'done', 'rows': 4, 'mig': '0252',
     'note': 'partial：多数学院撤页'},
    {'name': '西南医科大学', 'code': '10632', 'agent': 'R', 'status': 'skip', 'note': '公示撤页'},
    {'name': '山东财经大学', 'code': '10456', 'agent': 'R', 'status': 'skip',
     'note': '年份错配：可下载文件经考生编号鉴定为 2020/2021/2025 届，2026 届未公示'},
]

if __name__ == '__main__':
    from collections import Counter
    print('第四批校数:', len(SCHOOLS4))
    print(Counter(s['status'] for s in SCHOOLS4))
