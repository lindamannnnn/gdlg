#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""解析人大43个学院复试成绩PDF -> fushi.json (v3, 序号锚点行切分)"""
import fitz, glob, re, json, collections

SLUG2COLLEGE = {
 'caizhengjinrongxueyuan':'财政金融学院','jingjixueyuan':'经济学院','yingyongjingjixueyuan':'应用经济学院',
 'faxueyuan':'法学院','xinwenxueyuan':'新闻学院','shangxueyuan':'商学院','gonggongguanlixueyuan':'公共管理学院',
 'guojiguanxixueyuan':'国际关系学院','shehuixueyuan':'社会学院','renkouyujiankangxueyuan':'人口与健康学院',
 'makesizhuyixueyuan':'马克思主义学院','zhexueyuan':'哲学院','wenxueyuan':'文学院','lishixueyuan':'历史学院',
 'guoxueyuan':'国学院','yishuxueyuan':'艺术学院','waiguoyuxueyuan':'外国语学院','tongjixueyuan':'统计学院',
 'shuxuexueyuan':'数学学院','xinxixueyuan':'信息学院','gaolingrengongzhinengxueyuan':'高瓴人工智能学院',
 'xinxiziyuanguanlixueyuan':'信息资源管理学院','shengtaihuanjingxueyuan':'生态环境学院',
 'nongyeyunongcunfazhanxueyuan':'农业与农村发展学院','laodongrenshixueyuan':'劳动人事学院',
 'jiaoyuxueyuan':'教育学院','xinlixuexi':'心理学系','hepingyufazhanxueyuan':'和平与发展学院',
 'zhihuizhilixueyuan':'智慧治理学院','zhonggongdangshidangjianxueyuan':'中共党史党建学院',
 'guojiwenhuajiaoliuxueyuan':'国际文化交流学院','tongjiyudashujuyanjiuyuan':'统计与大数据研究院',
 'wulixueyuan':'物理学院','huaxueyushengmingziyuanxueyuan':'化学与生命资源学院',
 'jijianjianchaxueyuan':'纪检监察学院',
}
def college_of(slug):
    s = re.sub(r'^2026(nian)?', '', slug).replace('shuoshifushichengji','')
    for tail, tag in [('-faben','法硕(法学)'),('-feifaben','法硕(非法学)'),('-shewaifazhiMBA','涉外法治MBA')]:
        if s.endswith(tail):
            return '法学院', tag
    for suf, tag in [('zhuanyexuewei','专硕'),('xueshuxuewei','学硕'),('gongshangguanli','工商管理'),('huiji','会计'),('guojishiwu','国际事务')]:
        if s.endswith(suf):
            sub = tag; s = s[:-len(suf)]; break
    else:
        sub = ''
    for k in sorted(SLUG2COLLEGE, key=len, reverse=True):
        if k == s: return SLUG2COLLEGE[k], sub
    return slug, sub

PARSE = re.compile(r'^\d{1,4}.*?([0-9][0-9A-Z]{4}[0-9A-Z]).*?(非全日制|全日制)(.*)$')
PARSE2 = re.compile(r'^\d{1,4}.{0,14}?([0-9][0-9A-Z]{4}[0-9A-Z])(?![0-9A-Z])(.*)$')
FORMONLY = re.compile(r'^\d{1,4}.*?(非全日制|全日制)(.*)$')
CODE6 = re.compile(r'([0-9][0-9A-Z]{4}[0-9A-Z])')
FORMCHARS = '非全日制'
def form_of(flat, start, g):
    if g == '非全日制': return '非全日制', start + 4
    if start > 0 and flat[start-1] == '非': return '非全日制', start + 3
    return '全日制', start + 3
def form_from_str(fs):
    if not fs: return None
    if '非' in fs: return '非全日制'
    if '全' in fs: return '全日制'
    return None  # 仅剩'制'/'日制'等碎片:无法判定,走文件多数派
SKIPW = ('硕士复试成绩', '中国人民大学', '报考专业')

CODE2NAME = {
 '010100':'哲学','010101':'马克思主义哲学','015100':'应用伦理','020100':'理论经济学','020106':'人口、资源与环境经济学',
 '020200':'应用经济学','020207':'劳动经济学','020210':'国防经济','025100':'金融','025200':'应用统计','025300':'税务',
 '025400':'国际商务','025500':'保险','025600':'资产评估','025800':'数字经济','030100':'法学','030200':'政治学',
 '030300':'社会学','030500':'马克思主义理论','030700':'中共党史党建学','030800':'纪检监察学','035200':'社会工作',
 '040100':'教育学','040200':'心理学','045300':'国际中文教育','045400':'应用心理','050101':'文艺学',
 '050102':'语言学及应用语言学','050104':'中国古典文献学','050105':'中国古代文学','050106':'中国现当代文学',
 '050108':'比较文学与世界文学','050201':'英语语言文学','050202':'俄语语言文学','050203':'法语语言文学',
 '050204':'德语语言文学','050205':'日语语言文学','050211':'外国语言学及应用语言学','050300':'新闻传播学',
 '055101':'英语笔译','055102':'英语口译','055200':'新闻与传播','060100':'考古学','060200':'中国史','060300':'世界史',
 '065100':'博物馆','070100':'数学','070200':'物理学','070300':'化学','071400':'统计学','081200':'计算机科学与技术',
 '083000':'环境科学与工程','085400':'电子信息','087100':'管理科学与工程','095137':'农业管理','100401':'流行病与卫生统计学',
 '120100':'管理科学与工程','120200':'工商管理学','120300':'农林经济管理','120400':'公共管理学','120404':'社会保障',
 '120500':'信息资源管理','125100':'工商管理','125200':'公共管理','125300':'会计','125500':'图书情报','130100':'艺术学',
 '135600':'美术与书法','135700':'设计','140200':'国家安全学','140500':'智能科学与技术','140700':'区域国别学',
 '145100':'文物','149901':'文明学','149902':'低空智能与智慧治理',
 '0101J1':'中国古典学','0501J1':'中国古典学','0260S1':'金融数学与金融计算','0356S1':'社会政策',
 '0812J1':'智慧治理','0202J4':'智慧治理','1204J5':'智慧治理','071300':'生态学','085700':'资源与环境','020101':'政治经济学',
 '035101':'法律(非法学)','035102':'法律(法学)','0357S1':'党务管理','0602Z1':'当代中国史','0602J1':'中国古典学',
 '0301J3':'人力资源法学','1202Z1':'人力资源管理','1258S1':'人力资源开发与管理','0259S1':'数字经济','1260S1':'农业农村管理',
 '0303Z2':'社会心理学','0501Z3':'汉语言文字学','0812Z3':'人工智能','1204J2':'可持续发展管理',
}
REMAP = {('财政金融学院', ''): '025100', ('财政金融学院', '工商管理'): '125100',
 '商学院': '125300', ('商学院', '工商管理'): '125100', ('商学院', '会计'): '125300',
 ('公共管理学院', ''): '120400', '公共管理学院': '125200',
 ('信息资源管理学院', ''): '120500', '信息资源管理学院': '125500'}
# 人大特定专业的学习形式先验(仅非全/仅全招生),修正纵排解析的少数误判
CODE_FORM = {'045400': '非全日制', '040200': '全日制', '0303Z2': '全日制'}

result = collections.defaultdict(lambda: collections.defaultdict(int))
bad = collections.Counter()
for f in sorted(glob.glob('fs_*.pdf')):
    slug = f[3:-4]
    college, sub = college_of(slug)
    doc = fitz.open(f)
    # 文件级门控:整词形式为主的学习形式列直接用正则,不做纵排列检测
    whole_cnt = 0; frag_cnt = 0
    for p in doc:
        for w in p.get_text('words'):
            if w[4] in ('全日制', '非全日制'): whole_cnt += 1
            elif w[4] in ('非', '全', '日', '制', '非全', '全日', '日制'): frag_cnt += 1
    use_col = frag_cnt > whole_cnt
    recs = []
    for p in doc:
        ws = p.get_text('words')
        if not ws: continue
        ws = [w for w in ws if not any(s in w[4] for s in SKIPW)
              and not re.match(r'^第?\d+页[,，]?$', w[4]) and not re.match(r'^共\d+页[,，]?$', w[4])]
        if not ws: continue
        xmin = min(w[0] for w in ws)
        anchors = sorted([w for w in ws if re.fullmatch(r'\d{1,4}', w[4]) and w[0] < xmin + 15], key=lambda w: w[1])
        # 过滤页眉区(含'序'字同行的锚点)
        anchors = [a for a in anchors if a[1] > 60]
        # 学习形式列检测:纵排碎片(单字或2字:非/全/日/制/非全/全日/日制)按x密度最高的列
        # 支持度需 >= 1.2倍锚点数,避免整词版式PDF里的零星碎字误触发
        FRAG = ('非', '全', '日', '制', '非全', '全日', '日制')
        fc = [w for w in ws if w[4] in FRAG] if use_col else []
        form_x = None
        if len(fc) >= 4 and anchors:
            xcnt = collections.Counter(round(w[0] / 12) for w in fc)
            form_x, xn = xcnt.most_common(1)[0]
            if xn < max(4, 1.2 * len(anchors)): form_x = None
            else: form_x *= 12
        # 形式字符按最近锚点归属(窗口±21pt,与行带无关)
        amap = {}
        if form_x is not None:
            col = [w for w in fc if abs(w[0] - form_x) < 9]
            amap = {i: [] for i in range(len(anchors))}
            for w in col:
                bi, bd = -1, 25.0
                for i, a in enumerate(anchors):
                    d = abs(w[1] - a[1])
                    if d < bd: bi, bd = i, d
                if bi >= 0: amap[bi].append(w)
            # 从词流剔除形式列单字,避免污染行文本
            colset = set(id(w) for w in col)
            ws = [w for w in ws if id(w) not in colset]
        for i, a in enumerate(anchors):
            fstr = ''.join(w[4] for w in sorted(amap.get(i, []), key=lambda w: w[1]))
            y0 = a[1] - 14
            y1 = anchors[i+1][1] - 14 if i+1 < len(anchors) else 10**9
            row_ws = [w for w in ws if y0 <= w[1] < y1]
            row_ws.sort(key=lambda w: (round(w[0]/4), w[1]))
            spaced = ' '.join(w[4] for w in row_ws)
            if '报考专业' in spaced or '硕士复试成绩' in spaced or '第' in spaced[:3]: continue
            recs.append((spaced, form_from_str(fstr)))
    last_code = None
    fcnt = collections.Counter(fo for _, fo in recs if fo)
    maj = fcnt.most_common(1)[0][0] if fcnt else None
    for spaced, form_ov in recs:
        guessed = form_ov is None and maj is not None
        if guessed: form_ov = maj
        flat = spaced.replace(' ', '')
        m = PARSE.match(flat)
        if m:
            code = m.group(1)
            form, fs = form_of(flat, m.start(2), m.group(2))
            rest = flat[fs:]
            last_code = code
            if form_ov: form = form_ov
        else:
            m1 = PARSE2.match(flat) if form_ov else None
            if m1 and (m1.group(1) in CODE2NAME or college in REMAP):
                code = m1.group(1); form = form_ov; rest = m1.group(2); last_code = code
            elif form_ov and last_code and re.match(r'^\d{1,4}\D', flat):
                # 代码缺失/错乱(纵排碎行),继承上一条
                form = form_ov; code = last_code
            else:
                m2 = FORMONLY.match(flat)
                if m2 and last_code:
                    form, fs = form_of(flat, m2.start(1), m2.group(1))
                    rest = flat[fs:]
                    if form_ov: form = form_ov
                    # 代码可能藏在 form 之前的碎片里
                    c = CODE6.search(flat[:m2.start(1)])
                    code = c.group(1) if c else last_code
                    last_code = code
                else:
                    if re.match(r'^\d{1,4}$', flat): continue
                    bad['parse:'+college+sub] += 1; continue
        if '缺考' in flat or '放弃' in flat:
            bad['quekao'] += 1; continue
        if re.search(r'(^|\s)0(\.\d)?\s+0(\.\d)?\s+0(\.\d)?\s', spaced):
            bad['zero'] += 1; continue
        key = (college, sub, code, form)
        result[key]['fushi'] += 1
        if guessed: bad['formguess:'+college+sub] += 1
        if '立功' in flat: result[key]['ligong'] += 1
        if '少数民族' in flat or '少干' in flat: result[key]['shaogan'] += 1
        if '退役' in flat and '立功' not in flat: result[key]['tuiyi'] += 1

merged = collections.defaultdict(lambda: collections.defaultdict(int))
for (college, sub, code, form), v in result.items():
    if code not in CODE2NAME:
        code = REMAP.get((college, sub), REMAP.get(college, code))
    if code in CODE_FORM:
        form = CODE_FORM[code]
    k = (college, sub, code, form)
    for f_ in ('fushi','ligong','shaogan','tuiyi'):
        merged[k][f_] += v[f_]
result = merged
out = collections.defaultdict(list)
for (college, sub, code, form), v in sorted(result.items()):
    out[college+'|'+sub].append({'code': code, 'major': CODE2NAME.get(code, code), 'form': form,
        'fushi': v['fushi'], 'ligong': v['ligong'], 'shaogan': v['shaogan'], 'tuiyi': v['tuiyi']})
json.dump(out, open('fushi.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
tot = sum(x['fushi'] for rows in out.values() for x in rows)
print('total fushi =', tot, ' groups =', sum(len(v) for v in out.values()))
for k, v in sorted(bad.items()): print(k, v)
