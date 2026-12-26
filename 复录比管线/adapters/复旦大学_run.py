# -*- coding: utf-8 -*-
"""复旦大学 2026 复录比推算(定制适配器)
路线 c: 录取端=校级统一公示《2026年硕士研究生招生考试拟录取名单》(不含推免,
        考生编号脱敏仅后5位, nilu_rows.json 4819人/45院系, pymupdf 按 y 坐标聚类重组);
        复试端=各学院「2026年硕士研究生招生考试进入复试考生名单」(PDF/HTML,
        按 10246 开头 15 位考生编号去重计数)。
调剂: 复旦校级办法明确「原则上不开展调剂复试」, 拟录取名单编号脱敏无法识别调剂,
        按 luqu_tiaoji=0 处理(ratio 偏保守侧不放大)。
缺口: 国关(MPA 名单未公示)/管理学院(MBA 页空)/卓越工程师(名单撤稿)/未来信息(无官方源)/
        国际金融(仅 MBA+AMF 部分)/基础医学院(列表 JS 渲染未取到) 等不产出, 详见 来源.txt。
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import emit_migration, out_json, log_source

SCHOOL = '复旦大学'
CODE = '10246'
MIG_NO = 53

# 复试端计数(考生编号去重) —— 文件见 复录比管线/原始件/复旦大学/
FUSHI = {
    '法学院': 263,            # 非法学181 + 法律(法学)59 + 法学硕士23
    '经济学院': 342,
    '计算与智能创新学院': 507,  # 全日制421 + 非全日制86
    '公共卫生学院': 291,
    '社会发展与公共政策学院': 154,
    '大数据学院': 100,
    '集成电路与微纳电子创新学院': 187,  # 器件工艺39 + 设计CAD148
    '生命科学学院': 117,
    '智能材料与未来能源创新学院': 117,
    '药学院': 100,
    '临床医学院': 480,
    '环境科学与工程系': 76,
    '数学科学学院': 23,
    '上海数学中心': 8,
    '上海数学与交叉学科研究院': 36,
    '哲学学院': 102,
    '新闻学院': 80,
    '外国语言文学学院': 69,
    '护理学院': 58,
    '中国语言文学系': 67,
    '文物与博物馆学系': 25,
    '高分子科学系': 48,
    '大气与海洋科学系': 23,
    '马克思主义学院': 26,
    '智能机器人与先进制造创新学院': 107,
    '旅游学系': 77,
    '生物医学工程与技术创新学院': 51,
}

PROBLEMS = [
    '国际关系与公共事务学院(拟录取548): MPA非全/西藏班复试名单未公示, 仅学硕63人可得, 院级复试<录取, 不产出',
    '管理学院(拟录取632): MBA名单页正文为空, MPAcc名单未公开可得, 不产出',
    '卓越工程师学院(拟录取234): 复试名单(ciram站2026-03-24发布)公示期后撤稿, 不产出',
    '未来信息创新学院(拟录取176): 统考复试名单未检索到官方完整源, 不产出',
    '国际金融学院(拟录取202): 仅得MBA类112人+AMF非全约30人名单, 全日制EMF名单未得, 复试<录取, 不产出',
    '基础医学院(拟录取36): 名单文章存在但列表JS渲染未取到文章URL, 不产出',
    '脑科学研究院/化学系/历史学系/高教所/国交学院/文献信息中心/影像所等小体量院系名单未逐一补采',
    '拟录取名单考生编号脱敏(仅后5位), 无法识别调剂; 按校级办法「原则上不开展调剂复试」取 luqu_tiaoji=0',
]


def main():
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    rows = json.load(open(os.path.join(here, '原始件', '复旦大学', 'nilu_rows.json'),
                          encoding='utf-8'))
    luqu = {}
    for r in rows:
        luqu[r[2]] = luqu.get(r[2], 0) + 1

    agg, problems = {}, list(PROBLEMS)
    for college, fs in FUSHI.items():
        lq = luqu.get(college, 0)
        if lq == 0:
            problems.append(f'{college}: 拟录取端无记录, 跳过')
            continue
        if fs < lq:
            problems.append(f'录取>复试 {college} 复试{fs}/拟录取{lq}, 不产出')
            continue
        agg[(college, '', '（院级汇总）', '')] = {
            'fushi': fs, 'luqu': lq, 'luqu_tiaoji': 0, 'luqu_unknown_id': 0}

    scope = ('复试端=各学院2026年硕士研究生招生考试进入复试考生名单(PDF/HTML,按考生编号去重计数);'
             '录取端=校级统一公示拟录取名单(不含推免,编号脱敏仅后5位,按院系统计);'
             '复旦原则上不开展调剂复试,调剂剔除按0计;'
             '覆盖27个学院级单位;国关/管理/卓越工程师/未来信息/国际金融/基础医学院等复试端缺失未覆盖,'
             '各学院名单链接见 复录比管线/原始件/复旦大学/来源.txt')
    path, nrows = emit_migration(SCHOOL, CODE, agg, {
        'site': 'fudan.edu.cn 各学院网站',
        'label': '复旦大学2026年硕士研究生招生考试进入复试考生名单(各学院)+校级拟录取名单公示',
        'article_url': 'https://gsao.fudan.edu.cn/e6/ec/c15906a780012/page.htm',
        'title': '复旦大学2026年硕士研究生招生考试复试名单(学院级)+拟录取名单公示(校级)',
        'file': '复录比管线/原始件/复旦大学/',
    }, MIG_NO, scope_extra=scope)
    out_json(SCHOOL, {'problems': problems, 'mig': MIG_NO, 'rows': nrows,
                      '覆盖院系': len(agg),
                      '复试合计': sum(a['fushi'] for a in agg.values()),
                      '拟录取合计': sum(a['luqu'] for a in agg.values())})
    print('groups:', len(agg), 'fushi:', sum(a['fushi'] for a in agg.values()),
          'luqu:', sum(a['luqu'] for a in agg.values()))
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', nrows)
    log_source(SCHOOL, ['[run] 路线c 27院系配对 -> %s rows, mig %04d' % (nrows, MIG_NO),
                        'https://gsao.fudan.edu.cn/e6/ec/c15906a780012/page.htm | 全校拟录取公示',
                        '复录比管线/原始件/复旦大学/来源.txt | 各学院复试名单链接清单'])


if __name__ == '__main__':
    main()
