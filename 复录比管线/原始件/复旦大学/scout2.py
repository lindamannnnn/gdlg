# -*- coding: utf-8 -*-
"""复旦各学院通知列表页批量找「进入复试考生名单」链接"""
import re, urllib.request, ssl, html as H, json, time

ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE

def fetch(url):
    req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
    try:
        return urllib.request.urlopen(req, timeout=20, context=ctx).read().decode('utf-8', errors='ignore')
    except Exception as e:
        return f'ERR:{e}'

# 各学院可能的列表页（VSB 静态栏目页）
LIST_PAGES = {
    '卓越工程师学院': ['https://ciram.fudan.edu.cn/tzgg/list.htm'],
    '集成电路与微纳电子创新学院': ['https://icmne.fudan.edu.cn/tzgg/list.htm', 'https://icmne.fudan.edu.cn/zsjy/list.htm'],
    '未来信息创新学院': ['https://fit.fudan.edu.cn/Data/List/yjspy', 'https://fit.fudan.edu.cn/tzgg/list.htm'],
    '社会发展与公共政策学院': ['https://ssdpp.fudan.edu.cn/tzgg/list.htm', 'https://ssdpp.fudan.edu.cn/c20786/list.htm'],
    '大数据学院': ['https://sds.fudan.edu.cn/tzgg/list.htm', 'https://sds.fudan.edu.cn/c17701/list.htm'],
    '智能材料与未来能源创新学院': ['https://icome.fudan.edu.cn/tzgg/list.htm'],
    '药学院': ['https://spfdu.fudan.edu.cn/tzgg/list.htm', 'https://spfdu.fudan.edu.cn/c28477/list.htm'],
    '新闻学院': ['https://xwxy.fudan.edu.cn/tzgg/list.htm', 'https://xwxy.fudan.edu.cn/c41232/list.htm'],
    '护理学院': ['https://nursing.fudan.edu.cn/tzgg/list.htm', 'https://nursing.fudan.edu.cn/c38876/list.htm'],
    '外国语言文学学院': ['https://dfll.fudan.edu.cn/tzgg/list.htm', 'https://dfll.fudan.edu.cn/c27751/list.htm'],
    '中国语言文学系': ['https://chinese.fudan.edu.cn/tzgg/list.htm', 'https://chinese.fudan.edu.cn/c13970/list.htm'],
    '基础医学院': ['https://jcb.fudan.edu.cn/tzgg/list.htm', 'https://gs-shmc.fudan.edu.cn/c35561/list.htm'],
    '国际文化交流学院': ['https://ices.fudan.edu.cn/tzgg/list.htm', 'https://ices.fudan.edu.cn/c6758/list.htm'],
    '文物与博物馆学系': ['https://www.chm.fudan.edu.cn/tzgg/list.htm', 'https://www.chm.fudan.edu.cn/c11431/list.htm'],
    '脑科学研究院': ['https://iobs.fudan.edu.cn/tzgg/list.htm', 'https://iobs.fudan.edu.cn/c49994/list.htm'],
    '上海市影像医学研究所': ['https://simi.fudan.edu.cn/tzgg/list.htm', 'https://simi.fudan.edu.cn/c44129/list.htm'],
    '历史学系': ['https://history.fudan.edu.cn/tzgg/list.htm'],
    '化学系': ['https://chemistry.fudan.edu.cn/tzgg/list.htm', 'https://chemistry.fudan.edu.cn/c45208/list.htm'],
    '高等教育研究所': ['https://ihe.fudan.edu.cn/tzgg/list.htm', 'https://ihe.fudan.edu.cn/c45869/list.htm'],
    '文献信息中心': ['https://library.fudan.edu.cn/zyss/c42196/list.htm'],
    '生命科学学院': ['https://life.fudan.edu.cn/tzgg/list.htm', 'https://life.fudan.edu.cn/c28139/list.htm'],
    '环境科学与工程系': ['https://environment.fudan.edu.cn/c26255/list.htm'],
    '数学科学学院': ['https://math.fudan.edu.cn/c33035/list.htm'],
    '大气与海洋科学系': ['https://atmsci.fudan.edu.cn/c14824/list.htm'],
    '国际关系与公共事务学院': ['https://sirpa.fudan.edu.cn/c35244/list.htm'],
    '管理学院': ['https://www.fdsm.fudan.edu.cn/c366a/list.htm'],
    '公共卫生学院': ['https://sph.fudan.edu.cn/tzgg/list.htm'],
    '经济学院': ['https://econ.fudan.edu.cn/tzgg/list.htm'],
    '计算与智能创新学院': ['https://cs.fudan.edu.cn/tzgg/list.htm', 'https://cs.fudan.edu.cn/c24753/list.htm'],
    '生物医学工程与技术创新学院': ['https://bme.fudan.edu.cn/tzgg/list.htm'],
    '上海数学与交叉学科研究院': ['https://www.simis.cn/news/'],
    '上海市生物医药技术研究院': ['https://www.sibpt.cn/Notice/'],
}

res = {}
for name, pages in LIST_PAGES.items():
    hits = []
    for lp in [p for base in pages for p in (base, base.replace('list.htm','list2.htm'), base.replace('list.htm','list3.htm'))]:
        t = fetch(lp)
        if t.startswith('ERR:') or len(t) < 500:
            continue
        for m in re.finditer(r'<a[^>]+href=["\']([^"\']+)["\'][^>]*>([^<]{0,90})</a>|<a[^>]+href=["\']([^"\']+)["\'][^>]*title=["\']([^"\']+)["\']', t):
            u = m.group(1) or m.group(3)
            txt = H.unescape(m.group(2) or m.group(4) or '').strip()
            if '复试' in txt and '名单' in txt and '博士' not in txt and '推免' not in txt and '2026' in txt:
                hits.append((txt[:70], u))
        if hits:
            break
    res[name] = hits
    print('##', name, len(hits))
    for txt, u in hits[:5]:
        print('   ', txt, '=>', u[:120])
    time.sleep(0.2)
json.dump(res, open('scout2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
