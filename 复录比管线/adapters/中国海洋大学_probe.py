#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""中国海洋大学(10423, 迁移号0112) 2026 复录比推算 —— 侦察记录 probe。
结论: skip(缺录取端)。本脚本不重跑采集, 仅固化侦察路径与证据, 供复核/后续补做参考。
复核时可手动重跑各 STEP 函数(均有网, 只读)。"""
import os, sys, json, re

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

SCHOOL = '中国海洋大学'
CODE = '10423'
MIG_NO = '0112'
RAW_DIR = os.path.join('原始件', SCHOOL)

RECON = {
    'school': SCHOOL, 'code': CODE, 'mig_no': MIG_NO,
    'status': 'skip',
    'reason': ('缺录取端: 全校拟录取名单公示(grad.ouc.edu.cn, 2026-05-19发布)已过公示期, 附件与页面内容均被撤下; '
               'wayback 仅有2026-06-07一个快照且已是"公示已结束"状态(附件链接已删); '
               '第三方转载(chinakaoyan只回指官方页; educity/微信转载名单打码考生编号且仅示前10行, 无法识别调剂); '
               '莱硕考研论坛 tid=45059 转载了官方拟录取名单PDF(1.36MB, 2026-5-19上传), 但Discuz附件需登录+考研币-15, 游客下载被拒("抱歉，只有特定用户可以下载本站附件")。'
               '复试端虽存活6个单位PDF, 但无录取端无法配对, 按指南"查不到双端名单标skip"。'),
    'problems': [
        '校级拟录取公示页(原始件/拟录取公示页.html)附件已删除, 页面标注公示已结束',
        'wayback availability API 仅1个快照(2026-06-07), 快照中附件链接已失效; web.archive.org 持续429, pipeline.fetch 经代理访问 archive.org 报502',
        '各学院"复试情况公布/拟录取名单"页内容被清空(公示期后撤下)',
        '莱硕论坛附件(aid=MzgxNjR8...|45059 拟录取名单1.36MB; aid=MzgwOTN8...|45015 管院一志愿复试名单)均需登录+考研币, 游客无法程序获取',
        '复试端已存活的单位: 一志愿复试名单(校级, 仅125601工程管理非全209人)/医药学院/信息科学与工程学部/法学院/数学科学学院/MBA金融方向(一志愿+同等学力); 管理学院仅有复试安排无名单',
    ],
    'assets': {
        '原始件': '复录比管线/原始件/中国海洋大学/',
        '复试端来源': [
            'https://grad.ouc.edu.cn 一志愿复试名单.pdf(209人, 全部125601工程管理非全)',
            '医药学院/信息科学与工程学部/法学院/数学科学学院 复试名单PDF(各学院官网)',
            'MBA金融方向一志愿/同等学力复试名单PDF(ibs/econ)',
        ],
        '录取端(已撤)': 'https://grad.ouc.edu.cn 2026年硕士研究生拟录取名单公示(2026-05-19发布, 公示期后撤下)',
        '论坛佐证': '原始件/laishuo_45059_拟录取公示帖.html(莱硕转载帖, 附件1.36MB但需登录)',
    },
    '若后续补做': '需注册莱硕考研论坛并充值考研币下载 tid=45059 附件(官方名单原版PDF), 或联系海大研招办0532-66782080, 或等次年信息公开',
    'checked_at': '2026-12-27',
}


def step_forum_attachment_blocked():
    """证据: 莱硕论坛附件游客下载被拒(2026-12-27 实测)。"""
    u = ('http://laishuokaoyan.com/forum.php?mod=attachment&'
         'aid=MzgxNjR8ZDk1N2UyMWZ8MTc5ODMzNDM0N3wwfDQ1MDU5')
    r = fetch(u)
    assert not r[:4] == b'%PDF', '附件可直接下载? 重新评估!'
    assert '只有特定用户可以下载' in r.decode('gbk', 'ignore')
    return 'blocked: 只有特定用户可以下载本站附件'


def main():
    os.makedirs(os.path.join('输出', SCHOOL), exist_ok=True)
    out = os.path.join('输出', SCHOOL, 'skip说明.json')
    with open(out, 'w', encoding='utf-8') as f:
        json.dump(RECON, f, ensure_ascii=False, indent=1)
    print('status: skip')
    print('reason:', RECON['reason'][:120], '...')
    print('written:', out)
    for p in RECON['problems']:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
