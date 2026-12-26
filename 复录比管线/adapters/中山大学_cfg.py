# -*- coding: utf-8 -*-
"""中山大学 2026 复录比推算 config（学院级单表双端，部分学院覆盖）。
覆盖: 计算机/艺术/网安/化学/材料/遥感/社会学(第2批)/岭南/中法核/化学工程 10 学院。
"""
SCHOOL = '中山大学'
CODE = '10558'
SITE = '中山大学各学院官网'
LABEL = '中山大学2026年硕士研究生复试结果公示(部分学院)'
TITLE = '中山大学2026年硕士研究生复试结果公示'
SCOPE_EXTRA = ('学院级单表含复试总成绩+拟录取结果两端;'
               '覆盖:计算机/艺术/网安/化学/材料/遥感/社会学/岭南/中法核/化学工程10学院,非全校完整覆盖')
EXPAND_ATTACHMENTS = True

SOURCES = [
    {'url': 'https://cse.sysu.edu.cn/article/3477', 'college': '计算机学院'},
    {'url': 'https://art.sysu.edu.cn/sites/default/files/2026-03/%E8%89%BA%E6%9C%AF%E5%AD%A6%E9%99%A22026%E5%B9%B4%E7%A1%95%E5%A3%AB%E7%A0%94%E7%A9%B6%E7%94%9F%E5%A4%8D%E8%AF%95%E7%BB%93%E6%9E%9C.pdf',
     'college': '艺术学院', 'file': 'art_艺术.pdf'},
    {'url': 'https://scst.sysu.edu.cn/node/429', 'college': '网络空间安全学院'},
    {'url': 'https://ce.sysu.edu.cn/zh-hans/node/9105', 'college': '化学学院'},
    {'url': 'https://mse.sysu.edu.cn/node/3594', 'college': '材料科学与工程学院'},
    {'url': 'https://sges.sysu.edu.cn/node/1672', 'college': '遥感科学与技术学院'},
    {'url': 'https://ssa.sysu.edu.cn/node/4045', 'college': '社会学与人类学学院'},
    {'url': 'https://lingnan.sysu.edu.cn/LNPM/sites/default/files/2026-03/%E5%B2%AD%E5%8D%97%E5%AD%A6%E9%99%A2%EF%BC%88%E6%B7%B1%E5%9C%B3%E7%BB%8F%E6%B5%8E%E7%A0%94%E7%A9%B6%E9%99%A2%EF%BC%892026%E5%B9%B4%E7%A1%95%E5%A3%AB%E7%A0%94%E7%A9%B6%E7%94%9F%E5%A4%8D%E8%AF%95%E7%BB%93%E6%9E%9C.pdf',
     'college': '岭南学院', 'file': 'lingnan_岭南.pdf'},
    {'url': 'https://ifcen.sysu.edu.cn/node/1581', 'college': '中法核工程与技术学院'},
    {'url': 'https://cet.sysu.edu.cn/node/1893', 'college': '化学工程与技术学院'},
]
