#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""E5 第五批扩展 25 校清单（2026-12-27 立项）。
选取原则：fenshu.lines 2025 年有线、前四批+官方报录比（126 校）未覆盖，
按专业数排序，211/双一流优先混入（河海/西藏大学/川农/华理/中央民大/南林）。
剔除：陆军军医大学（军校编号规则不同）、滨州医学院（schools 表无 id_code 待补）。
迁移号段（每 agent 一个 10 号段）：
  U: 0300-0309  V: 0310-0319  W: 0320-0329  X: 0330-0339  Y: 0340-0349
决算（2026-12-28）：20 入库（含南林官方143行）+ 5 skip；作废迁移隔离 _作废/（0301/0303/0313/0315）；0343 未使用
"""

SCHOOLS5 = [
    # U 组（迁移 0300-0309）——医科重镇
    {'name': '徐州医科大学', 'code': '10313', 'agent': 'U', 'status': 'done', 'rows': 1, 'mig': '0300',
     'note': 'partial：校级双端打码无专业列(死穴),全校单组1.14'},
    {'name': '内蒙古医科大学', 'code': '10132', 'agent': 'U', 'status': 'done', 'rows': 96, 'mig': '0302',
     'note': '0301调剂PDF列布局误解析已作废(_作废/),以0302为准'},
    {'name': '锦州医科大学', 'code': '10160', 'agent': 'U', 'status': 'done', 'rows': 16, 'mig': '0305',
     'note': '0303作废;12组录取>复试+21组仅录取已剔'},
    {'name': '大连医科大学', 'code': '10161', 'agent': 'U', 'status': 'done', 'rows': 89, 'mig': '0304',
     'note': '统考955与官方通报一致;修复8院系PDF无备注列漏行'},
    {'name': '贵州医科大学', 'code': '10660', 'agent': 'U', 'status': 'skip',
     'note': '一志愿复试页404,wayback被墙,学院仅QQ群通知'},
    # V 组（迁移 0310-0319）——211/双一流
    {'name': '河海大学', 'code': '10294', 'agent': 'V', 'status': 'done', 'rows': 29, 'mig': '0312',
     'note': 'agent连写3版修正(0310/0311/0312),以0312为准'},
    {'name': '西藏大学', 'code': '10694', 'agent': 'V', 'status': 'skip',
     'note': '研招站持续502,镜像打码/小程序付费墙,wayback被封'},
    {'name': '四川农业大学', 'code': '10626', 'agent': 'V', 'status': 'done', 'rows': 19, 'mig': '0316',
     'note': 'VSB验证码绕过;23单位拟录取源失效记problems;0315前身入_作废'},
    {'name': '华东理工大学', 'code': '10251', 'agent': 'V', 'status': 'done', 'rows': 16, 'mig': '0314',
     'note': 'MPAcc128/103=1.24;0313前身入_作废'},
    {'name': '中央民族大学', 'code': '10052', 'agent': 'V', 'status': 'skip',
     'note': '校级双端公示撤页,学院级验证码墙,转载打码'},
    # W 组（迁移 0320-0329）——师范/民族
    {'name': '南宁师范大学', 'code': '10603', 'agent': 'W', 'status': 'skip',
     'note': '校级双端公示全撤(2956-2978区间404),镜像编号脱敏不可用'},
    {'name': '闽南师范大学', 'code': '10402', 'agent': 'W2', 'status': 'done', 'rows': 44, 'mig': '0321',
     'note': '校级撤页→学院级38页拼接;25个无复试端专业组依规不出行'},
    {'name': '曲阜师范大学', 'code': '10446', 'agent': 'W', 'status': 'done', 'rows': 129, 'mig': '0322'},
    {'name': '湖北师范大学', 'code': '10513', 'agent': 'W', 'status': 'done', 'rows': 54, 'mig': '0323'},
    {'name': '哈尔滨师范大学', 'code': '10231', 'agent': 'W', 'status': 'done', 'rows': 66, 'mig': '0324'},
    # X 组（迁移 0330-0339）
    {'name': '南京林业大学', 'code': '10298', 'agent': 'X', 'status': 'done', 'rows': 143, 'mig': '0330',
     'note': '官方报考/推免/统考录取统计表, data_kind=官方'},
    {'name': '兰州交通大学', 'code': '10732', 'agent': 'W2', 'status': 'done', 'rows': 10, 'mig': '0325',
     'note': 'partial：WAF412+校级撤页, __local附件拼5学院; 弃用2份旧届次PDF'},
    {'name': '中南民族大学', 'code': '10524', 'agent': 'W2', 'status': 'done', 'rows': 24, 'mig': '0326',
     'note': 'partial：13学院404; 法学院附件鉴定为2018旧届次弃用'},
    {'name': '山东科技大学', 'code': '10424', 'agent': 'X2', 'status': 'done', 'rows': 38, 'mig': '0331',
     'note': '6学院双端单表; 地科学院404已记'},
    {'name': '西北民族大学', 'code': '10742', 'agent': 'X2', 'status': 'done', 'rows': 64, 'mig': '0332',
     'note': '三计划复试+拟录取配对, VSB验证码下载6PDF, 0 problem'},
    # Y 组（迁移 0340-0349）
    {'name': '渤海大学', 'code': '10167', 'agent': 'X2', 'status': 'done', 'rows': 53, 'mig': '0333',
     'note': '扫描件OCR1086行+1614人配对, 300dpi重OCR双核验'},
    {'name': '沈阳农业大学', 'code': '10157', 'agent': 'Y', 'status': 'skip',
     'note': '8664页拟录取附件公示期满被撤,存档/镜像均无法恢复'},
    {'name': '浙江中医药大学', 'code': '10344', 'agent': 'Y', 'status': 'done', 'rows': 56, 'mig': '0340'},
    {'name': '河北医科大学', 'code': '10089', 'agent': 'Y', 'status': 'done', 'rows': 68, 'mig': '0341'},
    {'name': '川北医学院', 'code': '10634', 'agent': 'Y', 'status': 'done', 'rows': 41, 'mig': '0342',
     'note': '13院系复试端全补齐(6验证码附件+25幅图片人工读数+kdocs渲染)'},
]

if __name__ == '__main__':
    from collections import Counter
    print('第五批校数:', len(SCHOOLS5))
    print(Counter(s['status'] for s in SCHOOLS5))
