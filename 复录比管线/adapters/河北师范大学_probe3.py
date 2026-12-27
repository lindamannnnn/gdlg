#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""河北师大 probe3：各学院通知公告列表页搜 2026 复试结果/拟录取 文章。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw

COLS = {
    '马克思主义学院': 'https://mayuan.hebtu.edu.cn/a/tzgg/index.html',
    '法政与公共管理学院': 'https://fzyggxy.hebtu.edu.cn/a/kxyj/tzgg/index.html',
    '商学院': 'https://sxy.hebtu.edu.cn/a/tzgg/index.html',
    '教育学院': 'https://jyxy.hebtu.edu.cn/a/yjsjy/ssspy/index.html',
    '职业技术学院中燃工学院': 'https://zjxy.hebtu.edu.cn/a/tzgg/index.html',
    '体育学院': 'https://tyxy.hebtu.edu.cn/a/zsjy/bkzs/',
    '文学院': 'https://wxy.hebtu.edu.cn/a/zsjy/zsxx/zsjh/',
    '外国语学院': 'https://wyxy.hebtu.edu.cn/a/yjspy/tztg/index.html',
    '新闻传播学院': 'https://xwcbxy.hebtu.edu.cn/a/jxgz/yjsjy/zyjs/index.html',
    '音乐学院': 'https://music.hebtu.edu.cn/a/tzgg/index.html',
    '美术与设计学院': 'https://msxy.hebtu.edu.cn/a/tzgg/index.html',
    '历史文化学院': 'https://lswhxy.hebtu.edu.cn/a/tzgg/index.html',
    '数学科学学院': 'https://sxxy.hebtu.edu.cn/a/newyjsyy/newyjszs/index.html',
    '物理学院': 'https://phys.hebtu.edu.cn/a/yjsjy/index.html',
    '化学与材料科学学院': 'https://huaxue.hebtu.edu.cn/a/yjsjy/index.html',
    '地理科学学院': 'https://zhxy.hebtu.edu.cn/a/newrcpy/yjsjy/index.html',
    '生命科学学院': 'https://cls.hebtu.edu.cn/a/yjsjy/index.html',
    '计算机与网络空间安全学院': 'https://it.hebtu.edu.cn/a/yanjiushengjiaoyu/zyjs/index.html',
    '旅游学院': 'https://lyxy.hebtu.edu.cn/a/yjsjy/zsjy/',
    '教师教育学院': 'https://jsjyxy.hebtu.edu.cn/a/rcpy/yjs/index.html',
    '心理学院': 'https://psych.hebtu.edu.cn/a/rcpy/yjs/index.html',
    '家政学院': 'https://xbpjd.hebtu.edu.cn/a/tzgg/index.html',
}

for cname, url in COLS.items():
    try:
        h = fetch(url, retries=0, timeout=20).decode('utf-8', 'ignore')
    except Exception as e:
        print(f'{cname}: ERR {str(e)[:40]}')
        continue
    if len(h) < 20000:  # 可能是 404 模板
        pass
    hits = []
    for u, _ti, t in re.findall(r'href="([^"]+)"[^>]*(?:title="([^"]*)")?[^>]*>([^<]*)</a>', h):
        t = (t or '').strip()
        if re.search(r'(复试结果|拟录取|复试成绩|复试名单)', t) and ('2026' in t or True):
            hits.append((u, t))
    print(f'--- {cname} [{len(h)}B]')
    for u, t in hits[:8]:
        print('   ', u[:110], '|', t[:45])
