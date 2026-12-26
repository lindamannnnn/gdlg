# -*- coding: utf-8 -*-
"""中国人民大学 2026 复录比推算(定制适配器)
路线 c 变体:
  复试端 = 校研究生院统一发布的分学院《2026年硕士复试成绩》PDF(46个文件,
    pgs.ruc.edu.cn/2026/ssfscj/...), parse_fushi.py 按序号锚点切行+
    学习形式纵排列字符按最近锚点归属(修复'非'字跨行带归属), 剔除缺考/放弃/
    管理类联考0-0-0未到考行, 得 3850 条/129 组(fushi.json)。
  录取端 = 官方《2026年硕士拟录取名单》两个公示页(2026slqmd.htm、info/1043/3567.htm)
    公示期后均已撤稿(404), Wayback/archive.ph 不可达, 研硕网存档需付费;
    降级为考研机构二手统计(师兄师姐帮/三人行/幂学/众凯/希赛/众合/胡师姐新传/
    MBA大师/数经考研等公众号转载名单计数), 仅覆盖 31 组, 其余 98 组不产出。
调剂: 机构统计口径均为统考拟录取(不含推免), 调剂无法识别按 0 计(ratio 偏保守)。
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import emit_migration, out_json, log_source

SCHOOL = '中国人民大学'
CODE = '10002'
MIG_NO = 54

# 录取端机构统计: (college|sub, code, form) -> (统考拟录取人数, 来源注记)
LUQU = {
    ('财政金融学院|', '025100', '全日制'): (129, '金融=证投105+金科24(师兄师姐帮名单计数)'),
    ('财政金融学院|', '025300', '全日制'): (30, '新祥旭:进复试47/录30'),
    ('财政金融学院|', '025500', '全日制'): (9, '保险:录8+少骨1(师兄师姐帮)'),
    ('财政金融学院|工商管理', '125100', '非全日制'): (22, '金融创新MBA 22/22(机构)'),
    ('商学院|会计', '125300', '全日制'): (56, 'MPAcc全:录48+专项8(幂学/众凯一致)'),
    ('商学院|工商管理', '125100', '全日制'): (122, 'MBA全:录122-123(希赛/MBA大师)'),
    ('商学院|工商管理', '125100', '非全日制'): (210, 'MBA非全:录210-212(希赛/MBA大师)'),
    ('公共管理学院|专硕', '125200', '全日制'): (20, 'MPA新疆定向:录20(希赛/雄松华章)'),
    ('公共管理学院|专硕', '125200', '非全日制'): (483, 'MPA非全:录483(希赛,含立功17进2)'),
    ('法学院|', '030100', '全日制'): (60, '法学学硕:统考计划60(10方向合计,计划口径)'),
    ('法学院|法硕(法学)', '035102', '全日制'): (31, '众合:40复试/录31'),
    ('法学院|法硕(非法学)', '035101', '全日制'): (110, '众合:135复试/录110'),
    ('法学院|涉外法治MBA', '125100', '非全日制'): (10, '涉外法治MBA 10/10(机构)'),
    ('新闻学院|', '050300', '全日制'): (38, '胡师姐新传:82复试/录38'),
    ('新闻学院|', '055200', '非全日制'): (88, '胡师姐新传:143复试/录88(扩招28)'),
    ('新闻学院|', '125100', '非全日制'): (3, '国际传播MBA:录3(机构)'),
    ('经济学院|', '020100', '全日制'): (26, '理论经济学=政经8+西经13+世经4+思想史1(机构分方向)'),
    ('经济学院|', '020200', '全日制'): (6, '数量经济学:8复试/录6(机构)'),
    ('经济学院|专硕', '025800', '全日制'): (29, '数字经济:录29(数经考研名单截图;三人行21存疑)'),
    ('应用经济学院|', '020200', '全日制'): (4, '应用经济学:8复试/录4(三人行)'),
    ('应用经济学院|', '0259S1', '全日制'): (39, '碳经济:47复试/录39(三人行)'),
    ('应用经济学院|', '149902', '全日制'): (6, '低空:12复试/录6(三人行)'),
    ('应用经济学院|', '125100', '非全日制'): (13, '绿色经济MBA:14复试/录13(机构)'),
    ('智慧治理学院|', '025100', '全日制'): (67, '金融:70复试/录67(师兄师姐帮)'),
    ('智慧治理学院|', '025800', '全日制'): (33, '数字经济:43复试/录33(三人行)'),
    ('智慧治理学院|', '149902', '全日制'): (15, '低空:15/15(三人行)'),
    ('国际关系学院|', '020100', '全日制'): (2, '理论经济学:3复试/录2(机构)'),
    ('公共管理学院|', '020200', '全日制'): (1, '应用经济学:1/1(机构)'),
    ('公共管理学院|', '149902', '全日制'): (6, '低空:7复试/录6(机构)'),
    ('人口与健康学院|', '020106', '全日制'): (1, '人口资源与环境经济学:1/1(机构)'),
    ('生态环境学院|', '020106', '全日制'): (7, '人口资源与环境经济学:7/7(机构)'),
}

def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    fushi = json.load(open(os.path.join(here, '原始件', '中国人民大学', 'fushi.json'),
                           encoding='utf-8'))
    agg, problems = {}, []
    used = set()
    for key, rows in fushi.items():
        for r in rows:
            k = (key, r['code'], r['form'])
            if k not in LUQU:
                continue
            used.add(k)
            lq, note = LUQU[k]
            fs = r['fushi']
            college = key.split('|')[0]
            if fs < lq:
                problems.append(f"录取>复试 {college}{r['major']}({r['form']}) 复试{fs}/录取{lq}, 不产出")
                continue
            agg[(college, r['code'], r['major'], r['form'])] = {
                'fushi': fs, 'luqu': lq, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0}
    for k, (lq, note) in LUQU.items():
        if k not in used:
            problems.append(f'录取端有数据但复试端未配对: {k} 录取{lq} ({note})')
    # 未覆盖组按学院合并记录
    uncovered = {}
    for key, rows in fushi.items():
        for r in rows:
            k = (key, r['code'], r['form'])
            if k not in LUQU:
                uncovered.setdefault(key.split('|')[0], []).append(f"{r['major']}({r['form']}){r['fushi']}")
    for c, lst in sorted(uncovered.items()):
        problems.append(f'{c}: 无机构录取数据, {len(lst)}组不产出[{";".join(lst[:6])}{"..." if len(lst) > 6 else ""}]')

    scope = ('复试端=校研究生院统一发布分学院2026年硕士复试成绩PDF(46文件,3850条/129组,'
             '缺考/放弃/管理类联考0分未到考行剔除,学习形式纵排解析);'
             '录取端=官方拟录取名单公示页已撤稿(404),采用考研机构二手名单统计(仅31组可得),'
             '调剂无法识别按0计;MPAcc非全/经济学院国商/统计/信息/高瓴/文科学院等98组无录取端数据未覆盖,'
             '详见 输出/中国人民大学/聚合.json problems')
    path, nrows = emit_migration(SCHOOL, CODE, agg, {
        'site': 'pgs.ruc.edu.cn + 考研机构二手统计',
        'label': '中国人民大学2026年硕士研究生复试成绩(校级统一PDF,46学院)+拟录取机构统计(官方名单公示期后撤稿)',
        'article_url': 'https://pgs.ruc.edu.cn/2026/2026slqmd/2026slqmd.htm',
        'title': '中国人民大学2026年硕士复试成绩PDF(各学院)+拟录取名单公示(已撤稿,录取端机构转载)',
        'file': '复录比管线/原始件/中国人民大学/',
    }, MIG_NO, scope_extra=scope)
    out_json(SCHOOL, {'problems': problems, 'mig': MIG_NO, 'rows': nrows,
                      '覆盖组数': len(agg), '复试总组数': sum(len(v) for v in fushi.values()),
                      '复试合计': sum(a['fushi'] for a in agg.values()),
                      '拟录取合计': sum(a['luqu'] for a in agg.values()),
                      '录取端注记': {str(k): v[1] for k, v in LUQU.items()}})
    print('groups:', len(agg), 'fushi:', sum(a['fushi'] for a in agg.values()),
          'luqu:', sum(a['luqu'] for a in agg.values()))
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', nrows)
    log_source(SCHOOL, ['[run] 路线c变体 复试官方PDF46个+录取机构统计31组 -> %s rows, mig %04d' % (nrows, MIG_NO),
                        'https://pgs.ruc.edu.cn/2026/ssfscj/ | 分学院硕士复试成绩PDF(46个,清单见ruc_all_urls.json)',
                        'https://pgs.ruc.edu.cn/2026/2026slqmd/2026slqmd.htm | 拟录取名单公示(公示期后撤稿404)',
                        'https://pgs.ruc.edu.cn/info/1043/3567.htm | 统考拟录取公示(已撤稿404)',
                        '录取端机构来源: 师兄师姐帮/三人行考研/幂学/众凯/希赛educity/众合/胡师姐新传/MBA大师/数经考研(详见聚合.json)'])


if __name__ == '__main__':
    main()
