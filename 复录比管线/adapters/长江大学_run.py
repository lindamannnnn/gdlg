#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""长江大学(10489) 2026 复录比推算适配器。
数据形态:
 A. 学院级「复试成绩及结果公示」双端表(编号脱敏: 前5+后3~5位可见,姓名完整)
    - PDF: 教育与体育学院(一/二/三批), 马克思主义学院(一/二批)
    - HTML内嵌: 信息与数学学院(一/二/三批+增补), 经济与管理学院(调剂三~六批+递补), MPAcc非全一批
 B. 仅复试端名单: 化学与环境工程学院(一志愿名单PDF), MPAcc调剂二轮名单(HTML)
    → 录取端用全校拟录取名单PDF(编号完整15位)按 学院+编号前/后缀+姓名 配对
 C. 全校拟录取名单PDF两批(gs站) 用于B类配对与校验
口径: 复试人数剔除 放弃复试/拒绝复试通知/缺考(复试总分空或0且未录取)行;
      调剂=编号前5位!=10489。
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, html_tables, aggregate, verify,
                      emit_migration, out_json, log_source, is_tiaoji)

SCHOOL, CODE = '长江大学', '10489'
RAW = os.path.join('原始件', SCHOOL)
MIG_NO = 192

def clean(s):
    return re.sub(r'\s+', '', s or '')

WM_EDGE = '公示仅供用严禁转载复制，！'  # 全校拟录取PDF水印字(粘在单元格首尾)
def strip_wm(s):
    return (s or '').strip(WM_EDGE)

KNOWN_COLLEGES = ['经济与管理学院', '石油工程学院', '地球科学学院', '农学院', '资源与环境学院',
                  '电子信息与电气工程学院', '机械工程学院', '计算机科学学院', '教育与体育学院',
                  '医学部', '地球物理与石油资源学院', '物理与光电工程学院', '园艺园林学院',
                  '动物科学技术学院', '生命科学学院', '城市建设学院', '信息与数学学院',
                  '马克思主义学院', '化学与环境工程学院', '法学院', '人文与新媒体学院',
                  '艺术学院', '外国语学院', '会计硕士专业学位教育中心',
                  '附属荆州医院', '附属第一医院', '录井技术与工程研究院']

def norm_college(s):
    """水印字(公示仅供用严禁转载复制!)只粘在单元格首尾, 用已知学院名归一。"""
    s = clean(s)
    for k in KNOWN_COLLEGES:
        if k in s:
            return k
    return s

MASK_RE = re.compile(r'(\d{5,11})\*+(\d{0,5})')
FULL_RE = re.compile(r'\b(\d{14,15})\b')

def prefix5_of(g1):
    """编号前5位=学校代码; 整行匹配时序号可能粘连在左侧, 判CODE是否出现在前6字符内。"""
    if CODE in g1[:6]:
        return CODE
    return g1[:5]

def norm_dir(s):
    s = (s or '').replace(' ', '')
    if '非全' in s:
        return '非全日制'
    if '全' in s:
        return '全日制'
    return ''

# ---------- 全校拟录取 PDF → lookup ----------
def load_luqu():
    recs = []
    for fn in ('拟录取名单第一批.pdf', '拟录取名单第二批.pdf'):
        for pno, tab in parse_pdf_tables(os.path.join(RAW, fn)):
            if not tab:
                continue
            for r in tab:
                if not r or not r[0]:
                    continue
                cand = re.sub(r'\D', '', r[0])
                if len(cand) != 15:
                    continue
                college = norm_college(r[2]) if len(r) > 2 else ''
                code = re.sub(r'\D', '', r[3])[:6] if len(r) > 3 else ''
                major = strip_wm(clean(r[4])) if len(r) > 4 else ''
                dire = norm_dir(clean(r[8])) if len(r) > 8 else ''
                recs.append({'cand': cand, 'name': clean(r[1]), 'college': college,
                             'code': code, 'major': major, 'direction': dire, 'batch': fn})
    return recs

# ---------- A类: 双端表 ----------
def parse_both(tab, college, stats):
    """通用双端表(列: 序号/考生编号/姓名/(报考)专业(代码)?/学习方式/初试/复试/总成绩/是否拟录取/备注)"""
    rows = []
    hi = None
    for i, r in enumerate(tab[:3]):
        j = ''.join(r)
        if '考生编号' in j and ('拟录取' in j or '录取类别' in j):
            hi = i
            break
    if hi is None:
        stats['no_header'] = stats.get('no_header', 0) + 1
        return rows
    hdr = [re.sub(r'\s+', '', c) for c in tab[hi]]
    def idx(*keys):
        for j, h in enumerate(hdr):
            if any(k in h for k in keys):
                return j
        return None
    c_cand = idx('考生编号', '准考证')
    c_name = idx('姓名')
    c_major = idx('报考专业', '拟录取专业', '专业名称', '调剂专业名称', '专业')
    c_code = idx('专业代码')
    c_dir = idx('学习方式', '学习形式', '录取类别')
    c_fs = idx('复试总分', '复试成绩', '复试总')
    c_adm = idx('是否拟录取', '录取结果')
    c_note = idx('备注')
    all_yes_page = c_adm is None and '录取类别' in ''.join(hdr)  # MPAcc非全一批: 全员拟录取
    for r in tab[hi + 1:]:
        line = ''.join(r)
        if not line.strip():
            continue
        cell = r[c_cand] if c_cand is not None and c_cand < len(r) else ''
        m = MASK_RE.search(cell) or MASK_RE.search(line)
        full = FULL_RE.search(cell)
        if m:
            cand = m.group(1) + '*' + (m.group(2) or '')
            prefix5 = prefix5_of(m.group(1))
        elif full:
            cand = full.group(1)
            prefix5 = cand[:5]
        else:
            continue
        name0 = clean(r[c_name]) if c_name is not None and c_name < len(r) else ''
        if len(cand) == 14:
            cand = cand + '#' + name0  # 页面截断编号防撞去重
        name = clean(r[c_name]) if c_name is not None and c_name < len(r) else ''
        major = clean(r[c_major]) if c_major is not None and c_major < len(r) else ''
        code = re.sub(r'\D', '', r[c_code])[:6] if c_code is not None and c_code < len(r) else ''
        dire = norm_dir(clean(r[c_dir])) if c_dir is not None and c_dir < len(r) else ''
        fs_v = re.sub(r'\s+', '', r[c_fs]) if c_fs is not None and c_fs < len(r) else ''
        adm_v = clean(r[c_adm]) if c_adm is not None and c_adm < len(r) else ''
        note_v = clean(r[c_note]) if c_note is not None and c_note < len(r) else ''
        is_yes = ('拟录取' in adm_v and '不' not in adm_v and '否' not in adm_v) or (all_yes_page and '拟录取' not in adm_v)
        if '不录取' in adm_v or adm_v == '否':
            is_yes = False
        gave_up = ('放弃' in note_v or '拒绝' in note_v or '缺考' in note_v or '放弃' in adm_v)
        fs_num = bool(re.fullmatch(r'\d+(\.\d+)?', fs_v)) and float(fs_v) > 0
        tj = prefix5 != CODE
        if is_yes:
            if not tj:
                rows.append({'college': college, 'code': code, 'major': major, 'direction': dire,
                             'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
            rows.append({'college': college, 'code': code, 'major': major, 'direction': dire,
                         'cand': cand, 'name': name, 'kind': '拟录取',
                         'note': 'tiaoji' if tj else ''})
        elif fs_num and not gave_up and not tj:
            rows.append({'college': college, 'code': code, 'major': major, 'direction': dire,
                         'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
        else:
            stats['absent'] = stats.get('absent', 0) + 1
    return rows

# ---------- B类: 复试名单 ----------
def parse_fushi_pdf_化工(path):
    rows = []
    for pno, tab in parse_pdf_tables(path):
        for r in tab:
            line = ''.join(x or '' for x in r)
            m = None
            for c in r:  # 先按单元格匹配, 避免序号粘连
                m = MASK_RE.search(re.sub(r'\s+', '', c or ''))
                if m:
                    break
            if not m:
                m = MASK_RE.search(line)
            if not m:
                continue
            cand = prefix5_of(m.group(1)) + '*' + (m.group(2) or '')
            cells = [re.sub(r'\s+', '', c or '') for c in r]
            name = ''
            major = ''
            code = ''
            for c in cells:
                if re.fullmatch(r'[\u4e00-\u9fff·]{2,4}', c) and not name:
                    name = c
                if re.fullmatch(r'\d{6}', c) and not code:
                    code = c
            if code and not major:
                cm = re.search(re.escape(code) + r'([\u4e00-\u9fff（）()]{2,})', line)
                if cm:
                    major = cm.group(1)
            rows.append({'college': '化学与环境工程学院', 'code': code, 'major': major,
                         'direction': '全日制', 'cand': cand, 'name': name, 'kind': '复试', 'note': ''})
    return rows

def parse_fushi_html_mpacc(path):
    tabs = html_tables(open(path, encoding='utf-8', errors='ignore').read())
    rows = []
    for tab in tabs:
        for r in tab:
            cells = [re.sub(r'\s+', '', c or '') for c in r]
            cand = None
            for c in cells:
                m = re.fullmatch(r'(\d{14,15})', c)
                if m:
                    cand = m.group(1)
                    break
            if not cand:
                continue
            name = next((c for c in cells if re.fullmatch(r'[\u4e00-\u9fff·]{2,4}', c)), '')
            dire = '非全日制' if any('非全' in c for c in cells) else ''
            rows.append({'college': '会计硕士专业学位教育中心', 'code': '125300', 'major': '会计',
                         'direction': dire, 'cand': cand + '#' + name, 'name': name,
                         'kind': '复试', 'note': ''})
    return rows

def main():
    luqu = load_luqu()
    print('全校拟录取 recs', len(luqu))
    all_rows, stats = [], {}
    # A 类双端 PDF
    pdf_both = [
        ('教育与体育学院_04_pdf0.pdf', '教育与体育学院'),
        ('教育与体育学院_01_pdf0.pdf', '教育与体育学院'),
        ('教育与体育学院_00_pdf0.pdf', '教育与体育学院'),
        ('马克思主义学院_03_att1.pdf', '马克思主义学院'),
        ('马克思主义学院_02_att1.pdf', '马克思主义学院'),
    ]
    for fn, coll in pdf_both:
        n0 = len(all_rows)
        for pno, tab in parse_pdf_tables(os.path.join(RAW, fn)):
            all_rows.extend(parse_both(tab, coll, stats))
        stats[fn] = len(all_rows) - n0
    # A 类双端 HTML
    html_both = [
        ('信息与数学学院_06.html', '信息与数学学院'), ('信息与数学学院_05.html', '信息与数学学院'),
        ('信息与数学学院_03.html', '信息与数学学院'), ('信息与数学学院_02.html', '信息与数学学院'),
        ('信息与数学学院_01.html', '信息与数学学院'), ('信息与数学学院_00.html', '信息与数学学院'),
        ('经济与管理学院_06.html', '经济与管理学院'), ('经济与管理学院_04.html', '经济与管理学院'),
        ('经济与管理学院_03.html', '经济与管理学院'), ('经济与管理学院_02.html', '经济与管理学院'),
        ('经济与管理学院_01.html', '经济与管理学院'), ('经济与管理学院_00.html', '经济与管理学院'),
        ('会计硕士专业学位教育中心_非全一批结果.html', '会计硕士专业学位教育中心'),
    ]
    for fn, coll in html_both:
        n0 = len(all_rows)
        for tab in html_tables(open(os.path.join(RAW, fn), encoding='utf-8', errors='ignore').read()):
            all_rows.extend(parse_both(tab, coll, stats))
        stats[fn] = len(all_rows) - n0
    # B 类: 复试名单 + 全校拟录取配对
    b_rows = parse_fushi_pdf_化工(os.path.join(RAW, '化学与环境工程学院_01_pdf0.pdf'))
    stats['化工_复试名单'] = len(b_rows)
    b_rows += parse_fushi_html_mpacc(os.path.join(RAW, '会计硕士专业学位教育中心_调剂二轮名单.html'))
    stats['MPAcc调剂二轮名单'] = stats.get('MPAcc调剂二轮名单', 0) + len(b_rows) - stats['化工_复试名单']
    # 配对录取端: (前缀,后缀,姓名) 或 完整编号
    def match_luqu(br):
        cand = br['cand'].split('#')[0]
        for rec in luqu:
            if '*' in cand:
                pre, suf = cand.split('*')
                if rec['cand'].startswith(pre) and (not suf or rec['cand'].endswith(suf)) \
                   and (not br['name'] or rec['name'] == br['name']):
                    return rec
            else:
                if rec['cand'].startswith(cand[:11]) and (not br['name'] or rec['name'] == br['name']):
                    return rec
        return None
    n_pair = 0
    for br in b_rows:
        if br['cand'].split('#')[0][:5] != CODE:
            continue  # 调剂复试行不进复试口径
        rec = match_luqu(br)
        if rec:
            # 配对成功: 复试/录取两行统一用 rec 的 code/major/direction,保证同组
            br = dict(br, code=rec['code'] or br['code'], major=rec['major'] or br['major'],
                      direction=rec['direction'] or br['direction'])
            n_pair += 1
            all_rows.append({'college': br['college'], 'code': br['code'], 'major': br['major'],
                             'direction': br['direction'], 'cand': rec['cand'], 'name': br['name'],
                             'kind': '拟录取', 'note': 'tiaoji' if rec['cand'][:5] != CODE else ''})
        all_rows.append(br)
    stats['B类配对成功'] = n_pair
    print('stats:', json.dumps(stats, ensure_ascii=False))
    agg = aggregate(all_rows, CODE)
    # direction 空 → 同(college,major)众数方向, 再兜底全日制
    from collections import Counter
    dir_vote = {}
    for (c, cd, m, d), a in agg.items():
        if d:
            dir_vote.setdefault((c, m), Counter())[d] += a['fushi'] + a['luqu']
    fixed = {}
    for k, a in agg.items():
        if not k[3]:
            v = dir_vote.get((k[0], k[2]))
            nd = v.most_common(1)[0][0] if v else '全日制'
            fixed[k] = (k[0], k[1], k[2], nd)
    for old, new in fixed.items():
        a = agg.pop(old)
        if new in agg:
            for f in ('fushi', 'luqu', 'luqu_tiaoji', 'luqu_unknown_id'):
                agg[new][f] += a[f]
            agg[new]['names'] |= a['names']
        else:
            agg[new] = a
    # 红线: 逐组 ratio>=1 检查
    problems, report = verify(agg, SCHOOL)
    dropped = []
    for k in list(agg.keys()):
        a = agg[k]
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] and tongkao > a['fushi']:
            dropped.append((k, a['fushi'], a['luqu'], a['luqu_tiaoji']))
            del agg[k]
        elif not a['fushi']:
            dropped.append((k, 0, a['luqu'], a['luqu_tiaoji']))
            del agg[k]
    for d in dropped:
        problems.append(f'红线剔除 {d[0]}: 复试{d[1]}/拟录取{d[2]}(调剂{d[3]})')
    path, n = emit_migration(SCHOOL, CODE, agg, {
        'site': '长江大学研究生院',
        'label': '长江大学2026年硕士研究生复试成绩及结果公示(学院级双端表)+全校拟录取名单配对',
        'article_url': 'https://gs.yangtzeu.edu.cn/info/1009/6079.htm',
        'title': '长江大学2026年硕士研究生拟录取名单公示及各学院复试成绩结果公示',
        'file': f'复录比管线/原始件/{SCHOOL}/',
    }, MIG_NO, scope_extra='学院级双端公示(编号脱敏,前5位可辨调剂,姓名完整);'
                            '化工/MPAcc调剂组为复试名单+全校拟录取PDF按编号前后缀+姓名配对;'
                            '仅覆盖6个学院/中心(教体/马院/信息数学/经管/化工/MPAcc),partial')
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report, 'mig': MIG_NO,
                      'rows': n, 'dropped': [str(d) for d in dropped]})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', n)
    log_source(SCHOOL, [f'[run] partial 6学院 -> {n} rows, mig {MIG_NO:04d}',
                        'https://gs.yangtzeu.edu.cn/info/1009/6079.htm',
                        'https://gs.yangtzeu.edu.cn/info/1009/6091.htm'])

if __name__ == '__main__':
    main()
