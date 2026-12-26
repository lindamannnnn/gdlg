# -*- coding: utf-8 -*-
"""南开大学 2026 复录比推算 config（部分学院覆盖，学院级复试结果单表双端）。
覆盖学院: 信息与传播/人工智能/计算机/密码与网络空间安全(一志愿+调剂)/社会(学硕+社会政策调剂)/
          旅游与服务/周恩来政府管理/电子信息与光学工程(二)/化学(物理化学)
注: 南开无全校汇总页,名单分散在各学院站(VSB),本批为搜索引擎可发现的部分,覆盖不完整已标注。
"""
SCHOOL = '南开大学'
CODE = '10055'
SITE = '南开大学各学院官网'
LABEL = '南开大学2026年硕士研究生招生考试复试结果公示(部分学院)'
TITLE = '南开大学2026年硕士研究生招生考试复试结果公示'
SCOPE_EXTRA = ('学院级单表含复试+拟录取两端;备注/编号前5位识别调剂;'
               '覆盖:信息与传播/人工智能/计算机/密码网安/社会/旅游/周政院/电光/化学(部分),非全校完整覆盖')

SOURCES = [
    {'url': 'https://ic.nankai.edu.cn/_upload/article/files/63/f4/3b6eca244b76bd2e22b2b3858fb8/d8611784-4eb6-410f-8e15-a651ccfc42fd.pdf',
     'college': '信息与传播学院', 'file': 'ic_信息与传播.pdf', 'direction': '全日制'},
    {'url': 'https://ai.nankai.edu.cn/info/1024/6491.htm',
     'college': '人工智能学院', 'file': 'ai_人工智能.html', 'direction': '全日制'},
    {'url': 'https://cc.nankai.edu.cn/2026/0401/c13297a597350/page.htm',
     'college': '计算机学院', 'file': 'cc_计算机.html', 'direction': '全日制'},
    {'url': 'https://cc.nankai.edu.cn/2026/0401/c13297a597351/page.htm',
     'college': '密码与网络空间安全学院', 'file': 'cc_密码网安.html', 'direction': '全日制'},
    {'url': 'https://cyber.nankai.edu.cn/2026/0410/c13348a592780/page.htm',
     'college': '密码与网络空间安全学院', 'file': 'cyber_密码网安调剂.html'},
    {'url': 'https://shxy.nankai.edu.cn/__local/F/11/1B/0701126899B4EBCB67726A86595_C72878E7_12CDF.pdf',
     'college': '社会学院', 'file': 'shxy_社会_学硕.pdf', 'direction': '全日制'},
    {'url': 'https://shxy.nankai.edu.cn/__local/3/5C/83/48C9FF51F5DC0650C3E101C86C3_B7AEB171_17C58.pdf',
     'college': '社会学院', 'file': 'shxy_社会_社会政策调剂.pdf'},
    {'url': 'https://tas.nankai.edu.cn/__local/3/66/74/0723A388A1A859A2432199BDC2E_EC278C47_87C4A.pdf',
     'college': '旅游与服务学院', 'file': 'tas_旅游.pdf'},
    {'url': 'https://zfxy.nankai.edu.cn/__local/B/59/F7/C2B774637E01D16BA7A590013D1_89337EB0_29BA1.pdf',
     'college': '周恩来政府管理学院', 'file': 'zfxy_周政院.pdf'},
    {'url': 'https://ceo.nankai.edu.cn/__local/3/71/95/15406D58445CED5D8AD40AA0ED0_46D942FB_1AF84.pdf',
     'college': '电子信息与光学工程学院', 'file': 'ceo_电光_二.pdf', 'direction': '全日制'},
    {'url': 'https://chem.nankai.edu.cn/_upload/article/files/41/00/5976b66b4f1a88498546195267c5/6bdc92c1-5254-4b7e-878b-8b10c91c3a96.pdf',
     'college': '化学学院', 'file': 'chem_化学_物化.pdf', 'direction': '全日制'},
]
