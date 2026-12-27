#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""华中农业大学 复试端文件批量下载（幂等：已存在则跳过）。"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source

SCHOOL = '华中农业大学'
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '原始件', SCHOOL)

# (保存文件名, URL)
FILES = []
# 301 植科 复试结果公示 PDF
cpst = ['26KCXS','26KCZS','26BLXS','26BLZS','26ZPXS','26ZPZS','26ZHX','26ZHZ',
        '26YY','26YYZW','26NY','26YZ','26LSYZ','26JJYZG']
for f in cpst:
    FILES.append((f'301_{f}.pdf', f'https://cpst.hzau.edu.cn/{f}.pdf'))
# 302 动医 复试成绩公示 PDF
my = ['dongwuyichuanyuzhongyufanzhizhuanye0105fangxianggongshi',
      'dongwuyichuanyuzhongyufanzhi02fangxianggongshi',
      'dongwuyichuanyuzhongyufanzhizhuanye03fangxianggongshi',
      'dongwuyingyangyusiliaokexuechengjigongshi',
      'jichushouyixue0103fangxiangjigongshi',
      'jichushouyixue0407fangxiangchengjigongshi',
      'yufangshouyixue010509fangxianggongshijiabeizhu',
      'yufangshouyixue0607fangxianggongshi',
      'yufangshouyixue08fangxianggongshi',
      'shouyigonggongweishengyushipinanquangongshi',
      'linchuangshouyixuegongshi',
      'chumuzhuanshuogongshi',
      'shouyizhuanshuogongshi',
      '2026nianshouyizhuanyebulugongshi2']
for f in my:
    FILES.append((f'302_{f}.pdf', f'https://my.hzau.edu.cn/{f}.pdf'))
# 303 资环
FILES += [
    ('303_26zscj.pdf', 'https://zyhj.hzau.edu.cn/26zscj.pdf'),
    ('303_bulu.pdf', 'https://zyhj.hzau.edu.cn/2026nianhuazhongnongyedaxueziyuanyuhuanjingxueyuanyanjiushengzengbuluquqingkuanggongshi.pdf'),
    ('303_ZBTJ_MD.pdf', 'https://zyhj.hzau.edu.cn/ZBTJ_MD.pdf'),
]
# 304 生科 名单页
FILES += [
    ('304_学硕名单_31691.html', 'https://lst.hzau.edu.cn/info/1047/31691.htm'),
    ('304_生物与医药名单_31701.html', 'https://lst.hzau.edu.cn/info/1047/31701.htm'),
]
# 305 园艺 复试线名单 (VSB 附件)
FILES += [
    ('305_复试线名单.pdf', 'https://chfs.hzau.edu.cn/system/_content/download.jsp?urltype=news.DownloadAttachUrl&owner=1394512590&wbfileid=184'),
]
# 306 经管
FILES += [
    ('306_一志愿复试结果_19243.html', 'https://emc.hzau.edu.cn/info/1174/19243.htm'),
    ('306_调剂复试结果_19393.html', 'https://emc.hzau.edu.cn/info/1174/19393.htm'),
    ('306_追加计划_19493.html', 'https://emc.hzau.edu.cn/info/1174/19493.htm'),
    ('306_信息汇总_19603.html', 'https://emc.hzau.edu.cn/info/1174/19603.htm'),
]
# 307 工 综合成绩
FILES += [
    ('307_一志愿综合成绩.pdf', 'https://cet.hzau.edu.cn/__local/8/A2/FF/605174DFF4E19875CFC7A957845_7CBBEAB4_32950.pdf'),
]
# 308 水产 复试成绩 PDF
FILES += [
    ('308_水生生物学.pdf', 'https://cf.hzau.edu.cn/__local/3/2F/BB/66C94264F3ADC67263178B6BF69_6017D2AE_F7E2.pdf'),
    ('308_渔业发展.pdf', 'https://cf.hzau.edu.cn/__local/7/DD/D4/E205808FDF11E017B99B56BCACA_360182A8_EC6B.pdf'),
    ('308_水产.pdf', 'https://cf.hzau.edu.cn/__local/1/82/DF/8E68552A4F632A96F3E6B71CB56_71AC7046_F31D.pdf'),
]
# 309 食品 成绩公示页（附件链接需展开）
FILES += [
    ('309_成绩公示页_2891.html', 'https://ecdlab.hzau.edu.cn/info/1032/2891.htm'),
]
# 310 化学
FILES += [
    ('310_复试成绩.pdf', 'https://chem.hzau.edu.cn/huaxuexueyuan2026nianshuoshiyanjiushengfushichengjizuizhongban0329.pdf'),
    ('310_复试名单.pdf', 'https://chem.hzau.edu.cn/0325HXFSMD.pdf'),
]
# 311 文法
FILES += [
    ('311_法学成绩_19638.html', 'https://wf.hzau.edu.cn/info/1098/19638.htm'),
    ('311_社工成绩_19658.html', 'https://wf.hzau.edu.cn/info/1098/19658.htm'),
    ('311_社会学调剂成绩_19848.html', 'https://wf.hzau.edu.cn/info/1098/19848.htm'),
]
# 314 马院 方案+名单
FILES += [
    ('314_方案名单_15348.html', 'https://mks.hzau.edu.cn/info/1034/15348.htm'),
]
# 315 公管
FILES += [
    ('315_行管成绩_10667.html', 'https://ggxy.hzau.edu.cn/info/1045/10667.htm'),
    ('315_土管成绩_10697.html', 'https://ggxy.hzau.edu.cn/info/1045/10697.htm'),
    ('315_MPA通知栏.html', 'https://mpa.hzau.edu.cn/tzgg.htm'),
]
# 317 信息
FILES += [
    ('317_综合成绩_61591.html', 'https://coi.hzau.edu.cn/info/1611/61591.htm'),
    ('317_拟录取一批_61661.html', 'https://coi.hzau.edu.cn/info/1611/61661.htm'),
    ('317_拟录取二批_61731.html', 'https://coi.hzau.edu.cn/info/1611/61731.htm'),
]
# 312 外语 通知栏探测
FILES += [
    ('312_通知栏.html', 'https://wgy.hzau.edu.cn/index/tzgg.htm'),
]

fail = []
for fn, url in FILES:
    local = os.path.join(RAW, fn)
    if os.path.exists(local) and os.path.getsize(local) > 100:
        print('cached', fn)
        continue
    try:
        data = fetch(url, timeout=30, retries=1)
        save_raw(SCHOOL, fn, data)
        print('OK', fn, len(data))
        log_source(SCHOOL, [f'[fetch] {fn} <- {url}'])
    except Exception as e:
        print('FAIL', fn, str(e)[:60])
        fail.append((fn, url, str(e)[:80]))
print('fail count:', len(fail))
for f in fail:
    print(' ', f)
