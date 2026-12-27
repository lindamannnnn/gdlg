# -*- coding: utf-8 -*-
"""西南交通大学 2026 复试端抓取 v2：download.jsp 附件"""
import sys, re, os, json, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import fetch, save_raw, log_source

PAGES = {
    '土木工程学院': 'https://civil.swjtu.edu.cn/info/1048/70062.htm',
    '机械工程学院_名单页': 'https://sme.swjtu.edu.cn/info/1098/63161.htm',
    '电气工程学院': 'https://dqxy.swjtu.edu.cn/info/2966/232369.htm',
    '经济管理学院_学硕': 'https://glxy.swjtu.edu.cn/info/1333/56465.htm',
    '经济管理学院_专硕名单': 'https://glxy.swjtu.edu.cn/info/1333/56485.htm',
    '经济管理学院_MBA': 'https://glxy.swjtu.edu.cn/info/1333/56475.htm',
    '经济管理学院_细则2': 'https://glxy.swjtu.edu.cn/info/1333/56445.htm',
    '交通运输与物流学院': 'https://ctt.swjtu.edu.cn/info/4321/225702.htm',
    '建筑学院': 'https://jzxy.swjtu.edu.cn/info/1031/23151.htm',
    '生命科学与工程学院': 'https://bioeng.swjtu.edu.cn/info/1020/19706.htm',
    '物理科学与技术学院': 'https://phys.swjtu.edu.cn/info/1034/51571.htm',
    '力学与航空航天学院': 'https://lixue.swjtu.edu.cn/info/1060/16643.htm',
    '外国语学院': 'https://sfl.swjtu.edu.cn/info/1271/36185.htm',
    '地球科学与工程学院': 'https://gsee.swjtu.edu.cn/info/1029/31373.htm',
    '体育学院': 'https://sports.swjtu.edu.cn/info/1422/24222.htm',
    '人文学院': 'https://rwxy.swjtu.edu.cn/info/1146/25634.htm',
    '公共管理学院': 'https://gg.swjtu.edu.cn/info/1010/29725.htm',
    '公共管理学院_MPA': 'https://gg.swjtu.edu.cn/info/1319/29735.htm',
    '轨道交通运载系统全国重点实验室': 'https://rvl.swjtu.edu.cn/info/1046/19428.htm',
    '数学学院': 'https://maths.swjtu.edu.cn/info/1030/24784.htm',
    '心理研究与咨询中心': 'https://xinli.swjtu.edu.cn/info/1532/47016.htm',
    '马克思主义学院': 'https://zzxy.swjtu.edu.cn/info/1067/21141.htm',
    '医学院': 'https://cm.swjtu.edu.cn/info/1032/29811.htm',
    '唐山研究院': 'https://tsyjy.swjtu.edu.cn/info/1045/12596.htm',
    '设计艺术学院': 'https://design.swjtu.edu.cn/info/1039/13399.htm',
    '化学学院': 'https://chem.swjtu.edu.cn/info/1120/13629.htm',
    '宜宾研究院': 'https://ybyjy.swjtu.edu.cn/info/1185/4492.htm',
    '环境科学与工程学院': 'https://ese.swjtu.edu.cn/info/1941/19061.htm',
    '集成电路科学与工程学院': 'https://sic.swjtu.edu.cn/info/1321/5811.htm',
    '智慧城市与交通学院': 'https://iscit.swjtu.edu.cn/info/1102/14610.htm',
}
DIRECT = {
    '信息科学与技术学院': ('https://sist.swjtu.edu.cn/attached/2026/03/21/329f1d84-4d33-43b3-998f-f96cc14db059.pdf', '.pdf'),
    '联合培养专项_细则': ('http://yz.swjtu.edu.cn//download/ueditor/jsp/upload/file/20260323/1774249566772042023.pdf', '.pdf'),
    '土木工程学院_名单xls': ('https://civil.swjtu.edu.cn/__local/4/A4/10/F7123C094DF544A4C809003B22D_A440EC48_12A00.xls?e=.xls', '.xls'),
}
JSP_RE = re.compile(r'href="(/system/_content/download\.jsp\?urltype=news\.DownloadAttachUrl[^"]*)"[^>]*>([^<]{0,90})', re.I)

def absu(base, u):
    m = re.match(r'(https?://[^/]+)', base)
    return m.group(1) + u

srclines = []
report = {}
for name, url in PAGES.items():
    try:
        r = fetch(url)
        save_raw('西南交通大学', f'page_{name}.html', r)
        html = r.decode('utf-8', 'ignore')
        atts = [(absu(url, u), re.sub(r'\s+', '', t)) for u, t in JSP_RE.findall(html)]
        picked = [(u, t) for u, t in atts if re.search(r'名单|复试|拟录取|成绩', t) and not re.search(r'承诺书|考核表|自述|登记表', t)]
        if not picked:
            picked = atts
        report[name] = {'page': url, 'atts': picked}
        print(name, '->', [(t) for _, t in picked])
        for au, label in picked:
            fid = re.search(r'wbfileid=([0-9A-F]+)', au)
            fid = fid.group(1)[:8] if fid else str(abs(hash(au)) % 10**8)
            fn = f'att_{name}_{fid}.bin'
            try:
                ar = fetch(au, referer=url)
                head = ar[:8]
                ext = '.pdf' if head.startswith(b'%PDF') else ('.zip' if head[:2] == b'PK' else ('.xls' if head[:4] == b'\xd0\xcf\x11\xe0' else '.bin'))
                fn = fn[:-4] + ext
                save_raw('西南交通大学', fn, ar)
                srclines.append(f'{au}\t{fn}\t{name} {label}')
                print('   got', fn, len(ar))
            except Exception as e:
                print('   att ERR', label, e)
        time.sleep(0.2)
    except Exception as e:
        print(name, 'PAGE ERR', e)
        report[name] = {'page': url, 'error': str(e)}

for name, (url, ext) in DIRECT.items():
    try:
        r = fetch(url)
        fn = f'fushi_{name}{ext}'
        save_raw('西南交通大学', fn, r)
        srclines.append(f'{url}\t{fn}\t直链名单 {name}')
        print('DIRECT', fn, len(r))
    except Exception as e:
        print('DIRECT ERR', name, e)

log_source('西南交通大学', srclines)
json.dump(report, open('原始件/西南交通大学/fetch_report.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('done, src lines:', len(srclines))
