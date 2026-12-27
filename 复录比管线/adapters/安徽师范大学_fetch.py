#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""安徽师范大学：批量下载已枚举的复试结果页面/PDF + 探测缺失学院(新传/生科/经管调剂/文)。"""
import os, sys, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

SCHOOL = '安徽师范大学'

PAGES = {
    # --- 复试结果 HTML ---
    '教育_一志愿_38428.html':  'https://edu.ahnu.edu.cn/info/1058/38428.htm',
    '教育_调剂_38948.html':    'https://edu.ahnu.edu.cn/info/1058/38948.htm',
    '体育_一志愿_59627.html':  'https://ty.ahnu.edu.cn/info/1125/59627.htm',
    '外语_一志愿_47281.html':  'https://flc.ahnu.edu.cn/info/1090/47281.htm',
    '外语_调剂_47671.html':    'https://flc.ahnu.edu.cn/info/1090/47671.htm',
    '音乐_一志愿_23769.html':  'https://music.ahnu.edu.cn/info/1063/23769.htm',
    '美术_一志愿_17368.html':  'https://msxy.ahnu.edu.cn/info/1009/17368.htm',
    '美术_调剂_17638.html':    'https://msxy.ahnu.edu.cn/info/1009/17638.htm',
    '历史_一志愿_29970.html':  'https://history.ahnu.edu.cn/info/1063/29970.htm',
    '历史_调剂_30300.html':    'https://history.ahnu.edu.cn/info/1063/30300.htm',
    '物电_一志愿_22317.html':  'https://physics.ahnu.edu.cn/info/1094/22317.htm',
    '物电_调剂_22437.html':    'https://physics.ahnu.edu.cn/info/1094/22437.htm',
    '化学_一志愿_35296.html':  'https://chem.ahnu.edu.cn/info/1061/35296.htm',
    '化学_调剂_35616.html':    'https://chem.ahnu.edu.cn/info/1061/35616.htm',
    '化学_调剂二批_35626.html': 'https://chem.ahnu.edu.cn/info/1061/35626.htm',
    '化学_合肥高院_35536.html': 'https://chem.ahnu.edu.cn/info/1061/35536.htm',
    '地理_一志愿_24550.html':  'https://geography.ahnu.edu.cn/info/1063/24550.htm',
    '地理_调剂一轮_24740.html': 'https://geography.ahnu.edu.cn/info/1063/24740.htm',
    '地理_调剂二轮_24750.html': 'https://geography.ahnu.edu.cn/info/1063/24750.htm',
    '计算机_一志愿_17536.html': 'https://cs.ahnu.edu.cn/info/1139/17536.htm',
    '计算机_调剂_17756.html':  'https://cs.ahnu.edu.cn/info/1139/17756.htm',
    '图书馆_一志愿_195174.html': 'https://lib1.ahnu.edu.cn/info/2476/195174.htm',
    '生态_调剂_21255.html':    'https://envirsci.ahnu.edu.cn/info/1082/21255.htm',
    # --- PDF ---
    '生态_一志愿.pdf': 'https://envirsci.ahnu.edu.cn/__local/B/25/F7/909FFC961AEA5BB343C92092F3A_1D49BA89_D477.pdf',
    '经管_一志愿结果.pdf': 'https://jgxy.ahnu.edu.cn/__local/0/50/C0/06D33B7D7E0F2F599DFA706A0D4_9F22DA0F_22AF6.pdf',
    '经管_一志愿复试名单.pdf': 'https://jgxy.ahnu.edu.cn/__local/F/18/47/EC02AB1710658029DCFF6E347C5_FFB153BD_21DF1.pdf',
    '法学_1.pdf': 'https://law.ahnu.edu.cn/__local/1/7A/00/C85E22D498BA336FC3C6D721015_A5946853_215ED.pdf',
    '法学_2.pdf': 'https://law.ahnu.edu.cn/__local/F/83/AC/185ABF9B10EA433CEBDB695A71D_986998B4_19F71.pdf',
    '马院_1.pdf': 'https://marx.ahnu.edu.cn/__local/3/46/F9/D14F0C9790B2DCBF598A508F734_6472EBCB_15DB7.pdf',
    '马院_2.pdf': 'https://marx.ahnu.edu.cn/__local/A/92/E3/765C82B2DFD87E66D08A933238C_2C23B0DC_18880.pdf',
    '数学_1.pdf': 'https://math.ahnu.edu.cn/__local/B/0B/D0/F8138F4359EEAB17C0DF6D5B5F7_555880D0_19323.pdf',
    '数学_2.pdf': 'https://math.ahnu.edu.cn/__local/D/C9/68/A090942BC3FA76C66A7AFBC5B91_30889CF6_1228B.pdf',
    '文_一志愿复试名单.pdf': 'https://wxy.ahnu.edu.cn/__local/8/5B/E2/186DBDD8341E2DC945329390165_A049A5D4_6CC35.pdf',
    '文_附件.xls': 'https://wxy.ahnu.edu.cn/__local/9/69/2A/72ACA72F1F3B79C8825653A0468_C1A551A3_7600.xls?e=.xls',
}

# 探测列表页找缺失学院的复试结果
PROBES = {
    'probe_新传_tzgg.html': 'https://chm.ahnu.edu.cn/xwyzx/tzgg.htm',
    'probe_生科_tzgg.html': 'https://biology.ahnu.edu.cn/index/tzgg.htm',
    'probe_经管_tzgg.html': 'https://jgxy.ahnu.edu.cn/index/tzgg.htm',
    'probe_文_tzgg.html':   'https://wxy.ahnu.edu.cn/index/tzgg.htm',
    'probe_历史_tzgg.html': 'https://history.ahnu.edu.cn/tzgg.htm',
}

TITLE_RE = re.compile(r'<title>(.*?)</title>', re.S | re.I)


def main():
    for name, url in {**PAGES, **PROBES}.items():
        try:
            ref = url.split('/info/')[0] + '/' if '/info/' in url else None
            data = fetch(url, referer=ref)
            save_raw(SCHOOL, name, data)
            extra = ''
            if name.endswith('.html'):
                m = TITLE_RE.search(data.decode('utf-8', 'ignore'))
                extra = ' | title=' + (m.group(1).strip()[:60] if m else '?')
            print(f'OK {name} {len(data)}B{extra}')
        except Exception as e:
            print(f'ERR {name} {e}')


if __name__ == '__main__':
    main()
