# -*- coding: utf-8 -*-
"""华中科技大学 2026 复录比推算(定制适配器)
路线 a: 各学院「2026 年硕士研究生复试成绩公示」PDF(姓名/考生编号/报考专业代码/报考专业名称/
        初试总分/复试成绩/总成绩/排序/备注), 备注含「计划内待录取」→ 双端齐。
解析: PDF 文字流(带对角水印), 以 15 位考生编号为锚切分 block;
      剔除页眉/页脚/水印碎片; 代码行后、数字串前的文本为专业;
      数字串后、下一编号前的文本为备注(含专项备注)。
交叉验证: 学校信息公开网 2026 各院系硕士研究生考试复试分数及拟录取名单.xlsx
      (xxgk.hust.edu.cn/info/1134/4075.htm, 考试方式=全国统考)。
缺口: 管理学院会计(125300)/工程管理(125601)页面附件已失效; 机械学院附件已撤;
      计算机/经济/光电/电气等学院未检索到统考复试成绩公示(多为公示期后撤下)。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, log_source, parse_xlsx_rows,
                      emit_migration, out_json, pdf_text_lines)

SCHOOL = '华中科技大学'
CODE = '10487'
MIG_NO = 51

DL = '/system/_content/download.jsp?urltype=news.DownloadAttachUrl&owner={}&wbfileid={}'
SRC = [
    ('电子信息与通信学院', 'ei.hust.edu.cn', '1600267464', [('15605375', '')],
     'https://ei.hust.edu.cn/info/1150/8565.htm'),
    ('新闻与信息传播学院', 'sjic.hust.edu.cn', '1353768406',
     [('15605413', '非全日制'), ('15605414', '全日制')],
     'https://sjic.hust.edu.cn/info/1152/14076.htm'),
    ('土木与水利工程学院', 'civil.hust.edu.cn', '1322301378',
     [('15605161', '全日制'), ('15605160', '非全日制')],
     'https://civil.hust.edu.cn/info/1329/18105.htm'),
    ('数学与统计学院', 'maths.hust.edu.cn', '1375031043', [('15605117', '')],
     'https://maths.hust.edu.cn/info/1279/12273.htm'),
    ('管理学院(MBA)', 'mba.hust.edu.cn', '1847533304',
     [('15605216', '全日制'), ('15605217', '非全日制')],
     'https://mba.hust.edu.cn/info/1027/2807.htm'),
    ('社会学院', 'soci.hust.edu.cn', '1782406412',
     [('15604927', ''), ('15604929', '全日制'), ('15604930', '非全日制')],
     'https://soci.hust.edu.cn/info/1088/5104.htm'),
    ('软件学院', 'sse.hust.edu.cn', '1894223007', [('15605193', '')],
     'https://sse.hust.edu.cn/info/1022/4536.htm'),
    ('网络空间安全学院', 'cse.hust.edu.cn', '1600266560',
     [('15605426', ''), ('15605427', ''), ('15605428', '')],
     'https://cse.hust.edu.cn/info/1079/4442.htm'),
    ('教育科学研究院', 'jky.hust.edu.cn', '1983981550', [('15605136', '')],
     'https://jky.hust.edu.cn/info/1082/4434.htm'),
    ('生殖健康研究所', 'irh.hust.edu.cn', '1990480941', [('15604885', '')],
     'https://irh.hust.edu.cn/info/1119/2237.htm'),
]

CAND = re.compile(r'^1\d{14}$')
CODE6 = re.compile(r'^[0-9A-Z]{6}$')
NUM = re.compile(r'^[\d.\s]+$')
FOOT = re.compile(r'^第\s*\d+\s*页(\s*共\s*\d+\s*页)?$')
WM_CHARS = set('华中科技大学2026年硕士复试成绩公示年硕')
HEADER_TOKENS = {'复试成绩', '姓名', '考生编号', '报考专', '业代码', '报考专业名称', '研究方向名称',
                 '初试', '总分', '专业理', '论知识', '综合', '素质', '外语', '能力', '思想',
                 '政治', '理论', '复试', '总成绩', '总', '成绩', '排', '序', '备注', '专项备注',
                 '学习方式', '专业知识', '序号', '排名', '加试', '同等学力',
                 '外语能', '力', '综合素', '质和能', '复试总', '专项', '计划', '报考专业代码'}
ABSENT = ('缺考', '放弃', '未参加', '弃考')
NO_DIR = '不区分研究方向'


def is_watermark(ln):
    return bool(ln) and all(ch in WM_CHARS for ch in ln)


def parse_pdf(path, college, code2major, dir_override=''):
    raw = [ln for _, ln in pdf_text_lines(path)]
    file_dir = dir_override
    if not file_dir:
        head_txt = ''.join(raw[:60])
        if '非全日制' in head_txt and '全日制' not in head_txt.replace('非全日制', ''):
            file_dir = '非全日制'
        elif '全日制' in head_txt:
            file_dir = '全日制'
    lines = []
    for ln in raw:
        ln = ln.strip()
        if not ln or FOOT.match(ln) or ln in HEADER_TOKENS or is_watermark(ln):
            continue
        lines.append(ln)
    # 反向版式检测: 首个编号后 5 行内无专业代码、而前 5 行内有 → 整体反转
    for i, ln in enumerate(lines):
        if CAND.match(ln):
            after = lines[i + 1:i + 6]
            before = lines[max(0, i - 5):i]
            if not any(CODE6.match(x) for x in after) and any(CODE6.match(x) for x in before):
                lines = lines[::-1]
            break
    rows, suspicious = [], []
    i, n = 0, len(lines)
    while i < n:
        if not CAND.match(lines[i]):
            i += 1
            continue
        cand = lines[i]
        name = lines[i - 1] if i > 0 else ''
        j = i + 1
        # 姓名可能在编号后(部分学院版式)
        if j < n and not CODE6.match(lines[j]) and not NUM.match(lines[j]):
            if re.fullmatch(r'[一-鿿·]{2,4}', lines[j]):
                name = lines[j]
                j += 1
        code = ''
        if j < n and CODE6.match(lines[j]):
            code = lines[j]
            j += 1
        major_parts = []
        while j < n and not NUM.match(lines[j]) and not CAND.match(lines[j]):
            major_parts.append(lines[j])
            j += 1
        ntok = 0
        while j < n and NUM.match(lines[j]):
            ntok += len(lines[j].split())
            j += 1
        remark = ''
        while j < n and not CAND.match(lines[j]):
            remark += lines[j]
            j += 1
        direction = file_dir
        cleaned = []
        for p in major_parts:
            if p in ('全日制', '非全日制'):
                direction = p
            elif p and p in NO_DIR:
                continue
            elif p == '无':
                continue
            else:
                cleaned.append(p)
        major = code2major.get(code) or ''.join(cleaned) or code
        absent = any(k in remark for k in ABSENT)
        if ntok >= 3 and not absent:
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand, 'name': name,
                         'kind': '复试', 'note': ''})
        elif ntok < 3:
            suspicious.append((cand, name, ntok, remark[:20]))
        if '待录取' in remark and '未' not in remark and '不' not in remark:
            rows.append({'college': college, 'code': code, 'major': major,
                         'direction': direction, 'cand': cand, 'name': name,
                         'kind': '拟录取',
                         'note': 'tiaoji' if not cand.startswith(CODE) else ''})
        i = j
    return rows, suspicious, file_dir


def master_admit():
    """xxgk 全校硕士拟录取名单 → (录取计数dict, code→专业名称 map)"""
    from collections import defaultdict, Counter
    p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                     '原始件', SCHOOL, 'xxgk_硕士拟录取名单.xlsx')
    if not os.path.exists(p):
        u = ('https://xxgk.hust.edu.cn/system/_content/download.jsp?'
             'urltype=news.DownloadAttachUrl&owner=1723432282&wbfileid=15651627')
        save_raw(SCHOOL, 'xxgk_硕士拟录取名单.xlsx', fetch(u, referer='https://xxgk.hust.edu.cn/info/1134/4075.htm'))
    out = defaultdict(lambda: [0, 0])
    names = defaultdict(Counter)
    for r in parse_xlsx_rows(p)[1:]:
        if len(r) < 8:
            continue
        names[r[4]][r[5]] += 1
        if r[7] != '全国统考':
            continue
        key = (r[3], r[4], r[5])
        out[key][0] += 1
        if not str(r[0]).startswith(CODE):
            out[key][1] += 1
    code2major = {c: cnt.most_common(1)[0][0] for c, cnt in names.items()}
    return out, code2major


def main():
    from pipeline import aggregate, verify
    all_rows, stats, problems = [], {}, [
        '管理学院(EMBA)附件需验证码无法下载,未覆盖',
        '法学院公示为复试报告(论文题)非名单,未覆盖',
        '管理学院会计125300/工程管理125601页面附件已失效,未覆盖',
        '机械学院公示附件已撤,未覆盖',
        '计算机/经济/光电/电气等学院未检索到统考复试成绩公示(公示期后撤下),未覆盖']
    try:
        mst, code2major = master_admit()
    except Exception as e:
        mst, code2major = {}, {}
        problems.append(f'xxgk 名单加载失败: {e}')
    for college, host, owner, fids, page in SRC:
        college_rows = 0
        for fid, fdir0 in fids:
            url = f'https://{host}' + DL.format(owner, fid)
            fn = f'{college}_{fid}.pdf'
            local = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                 '原始件', SCHOOL, fn)
            if not os.path.exists(local):
                try:
                    data = fetch(url, referer=page)
                    assert data[:4] == b'%PDF', (url, data[:30])
                    save_raw(SCHOOL, fn, data)
                except Exception as e:
                    problems.append(f'附件下载失败 {college} {fid}: {e}')
                    print(f'  FAIL {college} {fid}: {e}')
                    continue
            rows, susp, fdir = parse_pdf(local, college, code2major, fdir0)
            stats[fn] = {'rows': len(rows), 'dir': fdir, 'suspicious': susp[:5]}
            all_rows.extend(rows)
            college_rows += len(rows)
        print(f'  {college}: +{college_rows}')
    agg = aggregate(all_rows, CODE)
    probs, report = verify(agg, SCHOOL)
    problems += probs
    for key, a in sorted(agg.items()):
        tk = a['luqu'] - a['luqu_tiaoji']
        if tk > a['fushi']:
            problems.append(f'录取>复试 {key} 复试{a["fushi"]}/统考录取{tk}')
    # 交叉验证 xxgk
    xchk = {}
    for (college, code, major, direction), a in sorted(agg.items()):
        tk = a['luqu'] - a['luqu_tiaoji']
        for (xy, xcode, xmajor), (cnt, xoth) in mst.items():
            if code and xcode == code:
                xchk[f'{college}|{code}{major}|{direction}'] = \
                    f'本管线待录取{tk}(剔除调剂) vs xxgk统考拟录取{cnt}(编号外校{xoth})'
    scope = ('复试端=各学院2026年硕士研究生复试成绩公示PDF(全体复试考生,备注列);'
             '录取端=同表备注「计划内待录取」;调剂按考生编号前5位!=10487识别;'
             '缺考/放弃/未参加不计复试;全日制/非全日制按附件或学习方式列拆分;'
             '覆盖12个学院级单位;管理学院会计/工程管理、机械学院等页面附件已撤未覆盖')
    path, nrows = emit_migration(SCHOOL, CODE, agg, {
        'site': 'hust.edu.cn 各学院网站',
        'label': '华中科技大学各学院2026年硕士研究生复试成绩公示(备注含计划内待录取)',
        'article_url': SRC[0][4],
        'title': '华中科技大学2026年硕士研究生复试成绩公示(学院级)',
        'file': '复录比管线/原始件/华中科技大学/',
    }, MIG_NO, scope_extra=scope)
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG_NO, 'rows': nrows, 'xxgk交叉验证': xchk})
    for ln in report:
        print(ln)
    for p in problems:
        print('PROBLEM:', p)
    print('migration:', path, 'rows:', nrows)
    log_source(SCHOOL, ['[run] 12 学院级复试成绩公示 -> %s rows, mig %04d' % (nrows, MIG_NO)]
               + [s[4] for s in SRC]
               + ['https://xxgk.hust.edu.cn/info/1134/4075.htm | 全校硕士拟录取名单xlsx(交叉验证)'])


if __name__ == '__main__':
    main()
