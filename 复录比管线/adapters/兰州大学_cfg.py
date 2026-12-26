# -*- coding: utf-8 -*-
"""兰州大学 2026 复录比推算 config（部分学院覆盖，学院级单表双端）。
覆盖: 艺术/经济/大气科学/草地农业科技/法 5 个学院（搜索引擎可发现部分），非全校完整。
"""
SCHOOL = '兰州大学'
CODE = '10730'
SITE = '兰州大学各学院官网'
LABEL = '兰州大学2026年硕士研究生第一志愿考生复试成绩及拟录取名单(部分学院)'
TITLE = '兰州大学2026年硕士研究生第一志愿考生复试成绩及拟录取名单公示'
SCOPE_EXTRA = ('学院级单表含复试成绩+录取结果两端;名单为一志愿批次;'
               '覆盖:艺术/经济/大气科学/草业/法学5学院,非全校完整覆盖')

SOURCES = [
    {'url': 'https://art.lzu.edu.cn/hdupf/fil/202603/202603311774950705238916.pdf',
     'college': '艺术学院', 'file': 'art_艺术.pdf', 'direction': '全日制'},
    {'url': 'https://jjxy.lzu.edu.cn/hdupf/fil/202603/202603311774943505766895.pdf',
     'college': '经济学院', 'file': 'jjxy_经济.pdf'},
    {'url': 'https://atmos.lzu.edu.cn/upload/1/cms/content/editor/1775220810736.pdf',
     'college': '大气科学学院', 'file': 'atmos_大气.pdf', 'direction': '全日制'},
    {'url': 'https://caoye.lzu.edu.cn/caoyenew/upload/files/20260329/dd61c90aaadf4387a69a264354840a6b.pdf',
     'college': '草地农业科技学院', 'file': 'caoye_草业.pdf', 'direction': '全日制'},
    {'url': 'https://laws.lzu.edu.cn/laws/upload/files/20260331/55ab5947baaa42888bf9f33fa581291e.pdf',
     'college': '法学院', 'file': 'laws_法学.pdf', 'direction': '全日制'},
]
