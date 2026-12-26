# -*- coding: utf-8 -*-
"""武汉大学 2026 复录比推算 config（学院页+附件自动展开，学院级单表双端）。
覆盖: 马院/护理/政管(学硕+MPA非全)/集成电路/法学/机器人/土建/电气 8 学院，非全校完整。
"""
SCHOOL = '武汉大学'
CODE = '10486'
SITE = '武汉大学各学院官网'
LABEL = '武汉大学2026年硕士研究生复试成绩及拟录取名单公示(部分学院)'
TITLE = '武汉大学2026年硕士研究生复试结果及拟录取名单公示'
SCOPE_EXTRA = ('学院级单表含复试成绩+录取结果两端;'
               '覆盖:马克思主义/护理/政管(学硕+MPA)/集成电路/法学/机器人/土建/电气8学院,非全校完整覆盖')
EXPAND_ATTACHMENTS = True

SOURCES = [
    {'url': 'https://marx.whu.edu.cn/info/1221/58781.htm', 'college': '马克思主义学院'},
    {'url': 'https://sns.whu.edu.cn/info/1081/38973.htm', 'college': '护理学院'},
    {'url': 'https://pspa.whu.edu.cn/info/1118/64261.htm', 'college': '政治与公共管理学院'},
    {'url': 'https://pspa.whu.edu.cn/info/1095/64251.htm', 'college': '政治与公共管理学院', 'direction': '非全日制'},
    {'url': 'https://ic.whu.edu.cn/info/1441/3911.htm', 'college': '集成电路学院'},
    {'url': 'https://golaw.whu.edu.cn/info/1004/13597.htm', 'college': '法学院'},
    {'url': 'https://robotics.whu.edu.cn/info/1371/5901.htm', 'college': '机器人学院'},
    {'url': 'https://civ.whu.edu.cn/info/1188/71011.htm', 'college': '土木建筑工程学院'},
    {'url': 'https://eea.whu.edu.cn/info/1052/81841.htm', 'college': '电气与自动化学院'},
]
