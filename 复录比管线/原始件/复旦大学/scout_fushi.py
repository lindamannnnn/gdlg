# -*- coding: utf-8 -*-
"""复旦各院系：从细则链接推栏目列表页，找复试名单文章"""
import re, urllib.request, ssl, html as H, json, time

ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
    try:
        return urllib.request.urlopen(req, timeout=25, context=ctx).read().decode('utf-8', errors='ignore')
    except Exception as e:
        return f'ERR:{e}'

COLLEGES = {
    '马克思主义学院': 'https://som.fudan.edu.cn/ca/77/c15050a772727/page.htm',
    '中国语言文学系': 'https://chinese.fudan.edu.cn/cb/f3/c13970a773107/page.htm',
    '外国语言文学学院': 'https://dfll.fudan.edu.cn/cb/1a/c27751a772890/page.htm',
    '新闻学院': 'https://xwxy.fudan.edu.cn/ca/8c/c41232a772748/page.htm',
    '哲学学院': 'https://philosophy.fudan.edu.cn/cb/22/c20830a772898/page.htm',
    '国际关系与公共事务学院': 'https://sirpa.fudan.edu.cn/cc/30/c35036a773168/page.htm',
    '数学科学学院': 'https://math.fudan.edu.cn/ca/b0/c30374a772784/page.htm',
    '化学系': 'https://chemistry.fudan.edu.cn/ca/1f/c45208a772639/page.htm',
    '高分子科学系': 'https://polymer.fudan.edu.cn/ca/62/c31394a772706/page.htm',
    '高等教育研究所': 'https://ihe.fudan.edu.cn/ca/9a/c45869a772762/page.htm',
    '旅游学系': 'https://mta.fudan.edu.cn/cb/1c/c3885a772892/page.htm',
    '文物与博物馆学系': 'https://www.chm.fudan.edu.cn/ca/59/c11431a772697/page.htm',
    '经济学院': 'https://econ.fudan.edu.cn/info/1314/41507.htm',
    '生命科学学院': 'https://life.fudan.edu.cn/ca/fc/c28139a772860/page.htm',
    '社会发展与公共政策学院': 'https://ssdpp.fudan.edu.cn/cb/49/c20786a772937/page.htm',
    '环境科学与工程系': 'https://environment.fudan.edu.cn/ca/8a/c26255a772746/page.htm',
    '国际文化交流学院': 'https://ices.fudan.edu.cn/cb/a9/c6758a773033/page.htm',
    '文献信息中心': 'https://library.fudan.edu.cn/zyss/cb/b9/c42196a773049/page.htm',
    '大数据学院': 'https://sds.fudan.edu.cn/ca/b3/c17701a772787/page.htm',
    '大气与海洋科学系': 'https://aos.fudan.edu.cn/cb/f9/c14981a773113/page.htm',
    '集成电路与微纳电子创新学院': 'https://icmne.fudan.edu.cn/ca/69/c48954a772713/page.htm',
    '智能机器人与先进制造创新学院': 'https://ciram.fudan.edu.cn/cc/58/c48843a773208/page.htm',
    '智能材料与未来能源创新学院': 'https://icome.fudan.edu.cn/cb/e3/c49262a773091/page.htm',
    '卓越工程师学院': 'https://faet.fudan.edu.cn/cd/59/c23815a773465/page.htm',
    '公共卫生学院': 'https://sph.fudan.edu.cn/a/2845',
    '药学院': 'https://spfdu.fudan.edu.cn/cc/34/c28477a773172/page.htm',
    '护理学院': 'https://nursing.fudan.edu.cn/cc/40/c38876a773184/page.htm',
    '临床医学院': 'https://gs-shmc.fudan.edu.cn/cc/23/c35561a773155/page.htm',
    '上海市影像医学研究所': 'https://simi.fudan.edu.cn/cc/47/c44129a773191/page.htm',
    '生物医学研究院': 'https://ibs.fudan.edu.cn/cc/60/c21002a773216/page.htm',
    '脑科学研究院': 'https://iobs.fudan.edu.cn/cc/37/c49994a773175/page.htm',
    '管理学院': 'https://www.fdsm.fudan.edu.cn/mpacc/2026/0320/c366a33448/page.htm',
    '法学院': 'https://law.fudan.edu.cn/27214/list.htm',
    '计算与智能创新学院': 'https://cs.fudan.edu.cn/cb/e2/c24753a773090/page.htm',
}

out = {}
for name, url in COLLEGES.items():
    m = re.match(r'(https?://[^/]+)/.*?c(\d+)a\d+/page\.htm', url)
    found = []
    if m:
        base, colid = m.group(1), m.group(2)
        for p in ['', '1', '2']:
            lst = fetch(f'{base}/c{colid}/list{p}.htm')
            if lst.startswith('ERR:'):
                continue
            for a in re.finditer(r"href='([^']+)'[^>]*title='([^']+)'|href=\"([^\"]+)\"[^>]*title=\"([^\"]+)\"", lst):
                u, t = a.group(1) or a.group(3), a.group(2) or a.group(4)
                t = H.unescape(t)
                if '复试' in t and ('名单' in t or '考生' in t) and '博士' not in t and '2026' in t:
                    found.append((t, u))
        # 也检查细则页本身的附件
        page = fetch(url)
        if not page.startswith('ERR:'):
            for a in re.finditer(r'(?:href|src)="([^"]+\.pdf[^"]*)"', page):
                found.append(('细则页PDF附件', a.group(1)))
            for m2 in re.finditer(r'href="(/_upload/[^"]+)"', page):
                found.append(('细则页附件', m2.group(1)))
    out[name] = found
    print(name, len(found))
    for t, u in found[:4]:
        print('   ', t[:60], u[:110])
    time.sleep(0.3)
json.dump(out, open('scout_fushi.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
