#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""杭师大 probe3：从已知一志愿复试名单页的导航找招生列表页，再发现拟录取名单页。"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch

# (学院, 复试名单页URL)
FUSHI = {
    '经济学院': 'https://jjxy.hznu.edu.cn/c/2026-03-28/3181809.shtml',
    '公共管理学院': 'https://ggxy.hznu.edu.cn/c/2026-03-28/3184079.shtml',
    '阿里巴巴商学院': 'https://abs.hznu.edu.cn/c/2026-03-27/3183666.shtml',
    '阿里巴巴商学院MBA': 'https://alimba.hznu.edu.cn/c/2026-03-27/3183796.shtml',
    '沈钧儒法学院': 'https://fxy.hznu.edu.cn/c/2026-03-27/3183490.shtml',
    '马克思主义学院': 'https://marxism.hznu.edu.cn/c/2026-03-27/3183882.shtml',
    '经亨颐教育学院': 'https://jyxy.hznu.edu.cn/c/2026-04-01/3185627.shtml',
    '体育学院': 'https://ty.hznu.edu.cn/c/2026-03-27/3183686.shtml',
    '人文学院': 'https://rwxy.hznu.edu.cn/c/2026-03-28/3184024.shtml',
    '外国语学院': 'https://wgyxy.hznu.edu.cn/c/2026-03-28/3184117.shtml',
    '数学学院': 'https://sxxy.hznu.edu.cn/c/2026-03-27/3183679.shtml',
    '物理学院': 'https://wlxy.hznu.edu.cn/c/2026-03-29/3184129.shtml',
    '材料与化学化工学院-材料与化工': 'https://ch.hznu.edu.cn/c/2026-03-28/3184010.shtml',
    '材料与化学化工学院-化学': 'https://ch.hznu.edu.cn/c/2026-03-28/3184009.shtml',
    '生命与环境科学学院': 'https://cls.hznu.edu.cn/c/2026-03-27/3183708.shtml',
    '信息科学与技术学院': 'https://hise.hznu.edu.cn/c/2026-03-27/3183215.shtml',
    '工学院': 'https://eng.hznu.edu.cn/c/2026-03-28/3183988.shtml',
    '基础医学院': 'https://bms.hznu.edu.cn/c/2026-03-27/3183840.shtml',
    '公共卫生与护理学院': 'https://gwhl.hznu.edu.cn/c/2026-03-27/3183591.shtml',
    '药学院': 'https://pharmacy.hznu.edu.cn/c/2026-03-28/3183989.shtml',
    '音乐学院': 'https://yyxy.hznu.edu.cn/c/2026-03-27/3183604.shtml',
    '美术学院': 'https://msxy.hznu.edu.cn/c/2026-03-28/3184078.shtml',
    '文化创意与传媒学院': 'https://ccc.hznu.edu.cn/c/2026-03-26/3183154.shtml',
    '李叔同美育学院': 'https://myxy.hznu.edu.cn/c/2026-03-27/3183328.shtml',
    '附属医院-口腔': 'https://lcyxy.hznu.edu.cn/c/2026-03-27/3183419.shtml',
    '附属医院-心理': 'https://lcyxy.hznu.edu.cn/c/2026-03-27/3183331.shtml',
    '附属医院-临床': 'https://lcyxy.hznu.edu.cn/c/2026-03-27/3183223.shtml',
}

def links(html, base):
    out = []
    for m in re.finditer(r'<a[^>]+href="([^"]+)"[^>]*>([\s\S]*?)</a>', html):
        u, t = m.group(1), re.sub(r'<[^>]+>|\s+', ' ', m.group(2)).strip()
        if u.startswith('/'):
            u = base + u
        out.append((u, t))
    return out

for cname, furl in FUSHI.items():
    base = re.match(r'(https://[^/]+)', furl).group(1)
    try:
        h = fetch(furl).decode('utf-8', 'ignore')
    except Exception as e:
        print(f'--- {cname} FUSHI ERR {e}')
        continue
    # 列表页候选：本站路径型链接（非 /c/ 文章页、非 #）
    cand = []
    for u, t in links(h, base):
        if u.startswith(base) and '/c/' not in u and u.rstrip('/') != base \
           and not u.lower().endswith(('.shtml', '.htm', '.pdf', '.jpg', '.css', '.js')):
            cand.append(u)
    cand = list(dict.fromkeys(cand))
    found = []
    for lu in cand[:12]:
        try:
            lh = fetch(lu).decode('utf-8', 'ignore')
        except Exception:
            continue
        for u, t in links(lh, base):
            t2 = t.replace('&#32;', ' ').replace('　', '')
            if '拟录取' in t2 and '2026' in t2 and '推免' not in t2 and '转专业' not in t2 \
               and '政审' not in t2 and '博士' not in t2:
                found.append((u, t2))
        if found:
            break
    print(f'--- {cname}')
    for u, t in found[:6]:
        print(f'   {u} | {t[:48]}')
