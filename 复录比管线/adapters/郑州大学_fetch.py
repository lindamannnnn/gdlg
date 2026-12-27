#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""郑州大学 复试名单批量下载器。
索引: https://yz.zzu.edu.cn/info/1070/2379.htm (各学院一志愿复试名单)
附件形态: ① showVsbpdfIframe("/__local/...pdf") 直链 ② download.jsp 验证码门(ddddocr) ③ __local 直链。
产出: 原始件/郑州大学/ + 输出/郑州大学/fetch_report.json
"""
import os, re, sys, json, time, urllib.request, http.cookiejar, io

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', '郑州大学')
OUT = os.path.join(BASE, '输出', '郑州大学')
os.makedirs(RAW, exist_ok=True)
os.makedirs(OUT, exist_ok=True)

CJ = http.cookiejar.CookieJar()
OPENER = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(CJ))
OPENER.addheaders = [('User-Agent', 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) '
                      'AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36')]

import ddddocr
OCR = ddddocr.DdddOcr(show_ad=False)

# (院系, [页面url])
INDEX = [
    ('001商学院', ['https://www5.zzu.edu.cn/sxy/info/1269/9221.htm',
                  'https://www5.zzu.edu.cn/sxy/info/1269/9220.htm',
                  'https://www5.zzu.edu.cn/sxy/info/1269/9202.htm']),
    ('003政治与公共管理学院', ['https://www5.zzu.edu.cn/gggl/info/1147/7818.htm']),
    ('004信息管理学院', ['https://www5.zzu.edu.cn/xxgl/info/1177/5487.htm']),
    ('005文学院', ['https://www5.zzu.edu.cn/arts/info/1050/10108.htm']),
    ('006法学院', ['https://www5.zzu.edu.cn/newlaw/info/1022/7303.htm']),
    ('007新闻与传播学院', ['https://www5.zzu.edu.cn/xinwen/info/1030/9446.htm']),
    ('008外国语与国际关系学院', ['https://www5.zzu.edu.cn/fld/info/1029/4953.htm']),
    ('009历史学院', ['https://www5.zzu.edu.cn/lsxy/info/1269/3968.htm']),
    ('010运动与体育学院', ['https://www5.zzu.edu.cn/tyx/info/1172/6048.htm']),
    ('012教育学院', ['https://www5.zzu.edu.cn/jyx/xyhk/xygg1/zzgg.htm']),
    ('013物理学院', ['https://www5.zzu.edu.cn/wuli/info/1106/6782.htm']),
    ('014数学与统计学院', ['https://www5.zzu.edu.cn/math/info/1168/5169.htm']),
    ('015化学学院', ['https://www7.zzu.edu.cn/hxx/info/1062/5833.htm']),
    ('016生命科学学院', ['https://www5.zzu.edu.cn/lifesci/info/1180/4996.htm']),
    ('019材料科学与工程学院', ['https://www5.zzu.edu.cn/clgc/info/1160/8658.htm']),
    ('020机械与动力工程学院', ['https://www5.zzu.edu.cn/mech/info/1055/3779.htm']),
    ('021土木工程学院', ['https://www5.zzu.edu.cn/tmgc/info/1055/6251.htm']),
    ('022水利与交通学院', ['https://www5.zzu.edu.cn/slyhj/info/1052/3722.htm']),
    ('023化工学院', ['https://www5.zzu.edu.cn/hxgc/info/1030/5782.htm']),
    ('024建筑学院', ['https://www5.zzu.edu.cn/arch/info/1030/3035.htm']),
    ('025力学与安全工程学院', ['https://www5.zzu.edu.cn/gclx/info/1074/2378.htm']),
    ('026基础医学院', ['https://www5.zzu.edu.cn/jcyxy/info/1107/4724.htm']),
    ('027公共卫生学院', ['https://sph.zzu.edu.cn/info/1212/5333.htm',
                       'https://sph.zzu.edu.cn/info/1212/5334.htm']),
    ('031河南音乐学院', ['https://www5.zzu.edu.cn/music/info/1036/3819.htm']),
    ('032美术学院', ['https://www5.zzu.edu.cn/art/info/1047/2175.htm']),
    ('034药学院', ['https://www5.zzu.edu.cn/yxy/info/1064/4546.htm']),
    ('037橡塑模具国家工程研究中心', ['https://www5.zzu.edu.cn/nerc/info/1070/3142.htm']),
    ('038哲学学院', ['https://www7.zzu.edu.cn/zhexue/info/1175/2530.htm']),
    ('039生态与环境学院', ['https://www7.zzu.edu.cn/sthj/info/1052/2608.htm']),
    ('040医学前沿交叉学院', ['https://www5.zzu.edu.cn/yxkxy/info/1210/3199.htm']),
    ('043马克思主义学院', ['https://www5.zzu.edu.cn/mkszy/info/1048/6692.htm']),
    ('045第二临床医学院', ['https://www7.zzu.edu.cn/delcyxy/info/1210/2075.htm']),
    ('049护理与健康学院', ['https://www5.zzu.edu.cn/hlxy/info/1080/5514.htm']),
    ('054书法学院', ['https://www5.zzu.edu.cn/shufa/info/1058/3007.htm']),
    ('056地球科学与技术学院', ['https://www7.zzu.edu.cn/geoscience/info/1101/3218.htm']),
    ('057农学院', ['https://www7.zzu.edu.cn/agri/info/1013/3527.htm']),
    ('058计算机与人工智能学院', ['https://www7.zzu.edu.cn/csai/info/1147/3966.htm']),
    ('059管理学院', ['https://www7.zzu.edu.cn/glxy/info/1042/4782.htm']),
    ('080电气与信息工程学院', ['https://www5.zzu.edu.cn/eie/info/1055/5206.htm',
                            'https://www5.zzu.edu.cn/eie/info/1055/5211.htm']),
    ('082河南先进技术研究院', ['https://www7.zzu.edu.cn/xjy/info/1047/3102.htm']),
    ('083公共卫生学院2', []),
    ('085化学学院2', []),
    ('086附属儿童医院', []),
    ('088考古与文化遗产学院', ['https://www7.zzu.edu.cn/kgxy/info/1013/5527.htm']),
    ('089湖南杂交水稻研究中心', ['https://www7.zzu.edu.cn/hnyyy/info/1040/1954.htm']),
]
INDEX = [(c, us) for c, us in INDEX if us]

EXT_OK = ('.pdf', '.xlsx', '.xls', '.docx', '.doc', '.zip')


def get(url, binary=False):
    with OPENER.open(url, timeout=40) as r:
        data = r.read()
    return data if binary else data.decode('utf-8', 'ignore')


def solve_download(base, rel):
    """download.jsp 验证码门: 先 GET 拿验证码页 → ddddocr → &codeValue= 重试。"""
    url = urllib.request.urljoin(base, rel)
    for attempt in range(4):
        data = get(url, binary=True)
        head = data[:200].lstrip()
        if head[:4] == b'%PDF' or head[:2] == b'PK' or head[:4] == b'\xd0\xcf\x11\xe0':
            return data, 'direct' if attempt == 0 else f'captcha_ok@{attempt}'
        html = data.decode('utf-8', 'ignore')
        m = re.search(r'(createimage\.jsp[^"\']*)', html)
        if not m:
            return None, 'gate_no_captcha'
        img_url = urllib.request.urljoin(url, m.group(1))
        try:
            code = OCR.classification(get(img_url, binary=True))
        except Exception as e:
            return None, f'captcha_ocr_err:{type(e).__name__}'
        sep = '&' if '?' in url else '?'
        url = re.sub(r'&codeValue=[^&]*', '', url) + f'{sep}codeValue={code}'
        time.sleep(0.5)
    return None, 'captcha_fail'


def page_files(url):
    """页面 → [(描述, 相对url)]。覆盖 showVsbpdfIframe / download.jsp / __local 直链。"""
    try:
        h = get(url)
    except Exception as e:
        return None, f'page_fail:{e}'
    title = (re.search(r'<title>([^<]*)', h) or [None, ''])[1] if re.search(r'<title>([^<]*)', h) else ''
    files = []
    for m in re.finditer(r'showVsbpdfIframe\("([^"]+)"', h):
        files.append(('内嵌PDF', m.group(1)))
    for m in re.finditer(r'href="(/system/_content/download\.jsp[^"]*)"[^>]*>(.*?)</a>', h, re.S):
        txt = re.sub(r'<[^>]+>|\s+', '', m.group(2))[:40]
        files.append((txt or '附件', m.group(1).replace('&amp;', '&')))
    for m in re.finditer(r'(?:href|src)="(/__local/[^"]+?(' + '|'.join(re.escape(e) for e in EXT_OK) + r'))"', h):
        files.append(('直链', m.group(1)))
    # 去重
    seen, out = set(), []
    for t, u in files:
        if u not in seen:
            seen.add(u)
            out.append((t, u))
    return (title, out), None


def main():
    report = []
    for college, urls in INDEX:
        slug = re.sub(r'\d+', '', college)
        for url in urls:
            res, err = page_files(url)
            if err:
                report.append({'college': college, 'page': url, 'error': err})
                print(f'[{college}] 页面失败 {url}: {err}')
                continue
            title, files = res
            print(f'[{college}] {title[:40]} 附件{len(files)}个')
            if not files:
                report.append({'college': college, 'page': url, 'title': title, 'files': []})
            for i, (desc, rel) in enumerate(files):
                if 'download.jsp' in rel:
                    data, how = solve_download(url, rel)
                else:
                    try:
                        data, how = get(urllib.request.urljoin(url, rel), binary=True), 'direct'
                    except Exception as e:
                        data, how = None, f'fail:{e}'
                if not data:
                    report.append({'college': college, 'page': url, 'rel': rel, 'error': how})
                    print(f'    ✗ {desc} {how}')
                    continue
                # 推断扩展名
                ext = '.pdf' if data[:4] == b'%PDF' else ('.zip' if data[:2] == b'PK' and b'.zip' in rel.encode() else '.bin')
                if data[:2] == b'PK':
                    ext = '.xlsx'  # docx/xlsx 先按 zip 容器, 解析时再辨
                m = re.search(r'(\.[a-zA-Z]{3,4})$', rel.split('?')[0])
                if m and m.group(1).lower() in EXT_OK:
                    ext = m.group(1).lower()
                tag = re.sub(r'[\\/:*?"<>|\s]+', '', desc)[:24] or f'f{i}'
                page_id = re.search(r'/(\d+)\.htm', url)
                fn = f'{slug}_{page_id.group(1) if page_id else "x"}_{tag}{ext}'
                path = os.path.join(RAW, fn)
                with open(path, 'wb') as f:
                    f.write(data)
                report.append({'college': college, 'page': url, 'title': title,
                               'rel': rel, 'file': fn, 'bytes': len(data), 'how': how})
                print(f'    ✓ {fn} {len(data)//1024}KB ({how})')
            time.sleep(0.3)
    with open(os.path.join(OUT, 'fetch_report.json'), 'w', encoding='utf-8') as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    ok = sum(1 for r in report if r.get('file'))
    print(f'完成: 下载{ok}个文件, 记录{len(report)}条')


if __name__ == '__main__':
    main()
