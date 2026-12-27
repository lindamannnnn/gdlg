#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""海南大学 2026 复录比推算 - 抓取器(迁移号 0171 前置)。

复试端: 29 个学院各自官网《2026年硕士研究生复试录取工作实施细则》页 + 附件名单。
录取端: 全校拟录取名单(不含推免生) PDF (gs.hainanu.edu.cn, 已缓存)。
产出: 原始件/海南大学/manifest.json  {学院代码: {name, fushi_page, atts:[...]}}
"""
import os, re, sys, json, time, urllib.request, urllib.parse

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '海南大学')
os.makedirs(RAW, exist_ok=True)

UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'}

# 学院代码 -> (学院名, [细则页URL...])
PAGES = {
    '107': ('药学院', ['https://pharm.hainanu.edu.cn/info/1014/13393.htm']),
    '121': ('国际商学院', ['https://ibs.hainanu.edu.cn/info/1016/21761.htm',
                        'https://ibs.hainanu.edu.cn/info/1016/22021.htm']),
    '127': ('国际旅游与公共管理学院', ['https://citpa.hainanu.edu.cn/info/1043/79531.htm']),
    '301': ('法学院', ['https://law.hainanu.edu.cn/info/1081/18827.htm']),
    '305': ('马克思主义学院', ['https://marxism.hainanu.edu.cn/info/1065/12332.htm']),
    '308': ('纪检监察学院', ['https://dis.hainanu.edu.cn/info/1091/2091.htm']),
    '501': ('人文学院', ['https://humanities.hainanu.edu.cn/zsjy/yjszs.htm']),
    '502': ('外国语学院', ['https://sis.hainanu.edu.cn/info/1027/19682.htm']),
    '503': ('国际传播与艺术学院', ['https://gjcbyys.hainanu.edu.cn/info/1094/10832.htm']),
    '701': ('数学与统计学院', ['https://sms.hainanu.edu.cn/__local/F/91/CF/B9BC5F69077F1BCBBDD721EFDCB_E415B4ED_25A28.pdf']),
    '702': ('物理与光电工程学院', ['https://spoe.hainanu.edu.cn/info/1941/31401.htm']),
    '703': ('化学化工学院', ['https://scce.hainanu.edu.cn/info/1054/11793.htm']),
    '707': ('海洋科学学院', ['http://marine.hainanu.edu.cn/info/1231/5211.htm']),
    '710': ('生命健康学院', ['https://slhs.hainanu.edu.cn/info/1081/21993.htm']),
    '713': ('生态学院', ['https://ecology.hainanu.edu.cn/info/1014/12320.htm']),
    '802': ('机电工程学院', ['https://smee.hainanu.edu.cn/info/1062/8703.htm']),
    '805': ('材料科学与工程学院', ['https://mse.hainanu.edu.cn/info/1041/13663.htm']),
    '809': ('电子科学与技术学院', ['https://ee.hainanu.edu.cn/info/1611/5394.htm']),
    '810': ('信息与通信工程学院', ['https://sice.hainanu.edu.cn/info/1026/9883.htm']),
    '812': ('计算机科学与技术学院', ['https://cs.hainanu.edu.cn/info/1086/11860.htm']),
    '814': ('土木建筑工程学院', ['https://scea.hainanu.edu.cn/info/1062/13933.htm']),
    '824': ('海洋技术与装备学院', ['https://smse.hainanu.edu.cn/info/1091/6881.htm']),
    '830': ('环境科学与工程学院', ['https://sese.hainanu.edu.cn/info/1074/5384.htm']),
    '831': ('生物医学工程学院', ['https://bme.hainanu.edu.cn/__local/B/43/81/A54C8605D2A3D8FEDBA4EEB157B_E29105EA_3E8D5.pdf']),
    '832': ('食品科学与工程学院', ['https://foodsci.hainanu.edu.cn/info/1051/12894.htm']),
    '839': ('网络空间安全学院', ['https://scs.hainanu.edu.cn/info/1017/7802.htm']),
    '901': ('热带农林学院', ['https://staf.hainanu.edu.cn/info/1091/27531.htm']),
    '908': ('海洋生物与水产学院', ['https://smbf.hainanu.edu.cn/info/1029/8644.htm']),
    '911': ('南繁学院', ['https://nanfan.hainanu.edu.cn/info/1018/9586.htm']),
}

ATT_RE = re.compile(r'href="([^"]+?(?:\.pdf|\.xlsx?|\.docx?)(?:\?[^"]*)?)"[^>]*>([\s\S]*?)</a>', re.I)
# 只要"名单"类附件, 排除承诺书/考核表/模板/安排/协议
WANT = ('名单',)
SKIP = ('承诺', '考核表', '模板', '安排', '协议', '诚信', '登记表', '政审', '体检')


def fetch(url, binary=False, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            data = urllib.request.urlopen(req, timeout=40).read()
            return data if binary else data.decode('utf-8', 'ignore')
        except Exception as e:
            if i == tries - 1:
                raise
            time.sleep(2)


def main():
    manifest = {}
    mp = os.path.join(RAW, 'manifest.json')
    if os.path.exists(mp):
        manifest = json.load(open(mp, encoding='utf-8'))
    for code, (name, urls) in PAGES.items():
        ent = manifest.setdefault(code, {'name': name, 'pages': [], 'atts': [], 'errors': []})
        for u in urls:
            tag = u.rsplit('/', 1)[-1].replace('.htm', '').replace('.pdf', '')
            if u.endswith('.pdf'):
                # 直接是细则PDF(名单可能在其中或需另找)
                fn = f'{code}_{tag}_细则.pdf'
                fp = os.path.join(RAW, fn)
                if not os.path.exists(fp):
                    try:
                        open(fp, 'wb').write(fetch(u, binary=True))
                        print(code, name, '细则PDF', fn)
                    except Exception as e:
                        ent['errors'].append(f'{u}: {e}')
                        print(code, name, 'ERR', e)
                        continue
                if fn not in ent['atts']:
                    ent['atts'].append(fn)
                continue
            fn = f'{code}_{tag}_page.html'
            fp = os.path.join(RAW, fn)
            if not os.path.exists(fp):
                try:
                    open(fp, 'w', encoding='utf-8').write(fetch(u))
                except Exception as e:
                    ent['errors'].append(f'{u}: {e}')
                    print(code, name, 'ERR', e)
                    continue
            if fn not in ent['pages']:
                ent['pages'].append(fn)
            # 提取附件
            h = open(fp, encoding='utf-8').read()
            for href, txt in ATT_RE.findall(h):
                label = re.sub(r'<[^>]+>|\s+', '', txt)
                if not any(w in label for w in WANT) or any(s in label for s in SKIP):
                    continue
                if '推免' in label or '港澳台' in label or '调剂' in label:
                    continue
                au = urllib.parse.urljoin(u, href)
                ext = href.rsplit('.', 1)[-1].split('?')[0].lower()
                if ext not in ('pdf', 'xls', 'xlsx'):
                    continue
                safe = re.sub(r'[\\/:*?"<>|\s]+', '', label)[:40] or 'att'
                afn = f'{code}_{safe}.{ext}'
                afp = os.path.join(RAW, afn)
                if not os.path.exists(afp):
                    try:
                        open(afp, 'wb').write(fetch(au, binary=True))
                        print(code, name, '附件', afn)
                    except Exception as e:
                        ent['errors'].append(f'{au}: {e}')
                        print(code, name, '附件ERR', au, e)
                        continue
                if afn not in ent['atts']:
                    ent['atts'].append(afn)
        json.dump(manifest, open(mp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('done. colleges:', len(manifest))


if __name__ == '__main__':
    main()
