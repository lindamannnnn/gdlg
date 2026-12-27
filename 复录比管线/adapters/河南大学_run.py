# -*- coding: utf-8 -*-
"""河南大学 2026 复录比推算 runner（route-b：学院复试名单 + 校级拟录取名单）
来源:
  复试端: 研究生院汇总页 https://grs.henu.edu.cn/info/1111/54082.htm (41单位链接)
    A类: 学院页内「复试分数线表」含 进入复试人数 (003/007/008/010/013/014/016/017/
         019/021/023/024/033/034/039/040/041/045)
    硬编码: 005文学院/012建筑/047高金/020商学院 (官方细则分数线表, 经镜像全文取得)
    成绩公示PDF: 004法学院/015物理与电子/027软件/001哲管MPA (一志愿口径, 剔除放弃/未参加)
    内嵌PDF: 026护理/029纳米研究院
  录取端: 河南大学2026年招收全国统一考试硕士研究生拟录取名单公示 (6036考生,
    15位考生编号, 前5位!=10475 → 调剂; 统考名单不含推免)
    https://grs.henu.edu.cn/__local/7/21/D6/46D5E46B9E22D935F3B85057DAC_98C1EA1A_193679.pdf
  验证码封锁(download.jsp需图形验证码): 002/004/012/015/018/030/032/038/047 原附件
    其中 004/015 已找到 __local 成绩公示直链; 012/047 用官方细则人数; 002/018/030/032/038 记 problems
口径: 复录比=一志愿复试人数÷统考录取(拟录取−可识别调剂); 推免另册不重复计入。
质量红线: 统考录取>复试人数 的组不产出行并记 problems。
MIG_NO=141。幂等: 按 (school, ky_year, data_kind) 先删后插。
"""
import sys, os, re, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, html_tables,
                      emit_migration, log_source, out_json, fetch)

SCHOOL = '河南大学'
SCODE = '10475'
KY_YEAR = 2026
MIG_NO = 141
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, '原始件', SCHOOL)
PAGES = os.path.join(RAW, '复试页')
LUQU_URL = 'https://grs.henu.edu.cn/__local/7/21/D6/46D5E46B9E22D935F3B85057DAC_98C1EA1A_193679.pdf'
LUQU_LABEL = '河南大学2026年招收全国统一考试硕士研究生拟录取名单公示'
HUI_ZONG = 'https://grs.henu.edu.cn/info/1111/54082.htm'

TYPE_A = ['003', '007', '008', '010', '013', '014', '016', '017', '019',
          '021', '023', '024', '033', '034', '039', '040', '041', '045']
# 官方细则「进入复试人数」硬编码 (unit, code, major, mode, cnt)
HARDCODE = [
    ('005', '050100', '中国语言文学', '全日制', 100),
    ('005', '130100', '艺术学', '全日制', 6),
    ('005', '045103', '学科教学（语文）', '全日制', 82),
    ('005', '045300', '国际中文教育', '全日制', 36),
    ('012', '081300', '建筑学', '全日制', 8),
    ('012', '081400', '土木工程', '全日制', 6),
    ('012', '085900', '土木水利', '全日制', 73),
    ('012', '125601', '工程管理', '非全日制', 17),
    ('047', '020200', '应用经济学', '全日制', 6),
    ('047', '025100', '金融', '全日制', 2),
    ('047', '125300', '会计', '非全日制', 5),
    ('020', '120100', '管理科学与工程', '全日制', 24),
    ('020', '120200', '工商管理学', '全日制', 40),
    ('020', '125100', '工商管理', '全日制', 40),
    ('020', '125100', '工商管理', '非全日制', 184),
    ('020', '125300', '会计', '全日制', 75),
    ('020', '125300', '会计', '非全日制', 5),
    ('020', '125601', '工程管理', '非全日制', 8),
    ('020', '125700', '审计', '非全日制', 17),
]
# 成绩公示PDF直链 (__local, 免验证码)
SCORE_PDFS = {
    '004': ('https://fxy.henu.edu.cn/__local/3/0E/55/616AB800F807CA7C7F5D92F90CA_9856F2D5_34518.pdf',
            'https://fxy.henu.edu.cn/info/1212/14398.htm'),
    '015': ('https://phye.henu.edu.cn/__local/4/22/A1/7652BEE265FDA8145CAF778F22E_12FE28C8_1AD97.pdf',
            'https://phye.henu.edu.cn/info/1056/13988.htm'),
    '027': ('https://software.henu.edu.cn/__local/5/A5/92/4184C523BEA7E026CDFA5D8F3FA_2E1857D3_1E507.pdf',
            'https://software.henu.edu.cn/'),
    '001': ('https://zgy.henu.edu.cn/__local/9/67/9C/9A21EB0F28817D85BE6E78FEBAF_BDB48AC4_1F4A5.pdf',
            'https://zgy.henu.edu.cn/'),
}
TYPE_EMBED = ['029']
MISSING = {
    '002': '经济学院名单附件需图形验证码(download.jsp), 镜像站名单截断不完整',
    '006': '教育学部页面已撤(404), 一志愿复试名单不可得',
    '009': '新闻与传播学院页面已撤(404), 一志愿复试名单不可得',
    '011': '历史文化学院页面已撤(404), 一志愿复试名单不可得',
    '018': '基础医学院成绩公示附件需图形验证码',
    '022': '纳米科学与材料工程学院页面已撤(404)',
    '026': '护理与健康学院内嵌名单PDF为扫描件(7MB无文本层), 不可机读',
    '030': '作物逆境国重实验室名单附件需图形验证码',
    '032': '音乐学院名单附件需图形验证码, 无公开人数',
    '035': '未来技术学院页面已撤(404)',
    '036': '医学院页面已撤(404), 一志愿复试名单不可得',
    '037': '武术学院页面已撤(404)',
    '038': '棉花生物育种国重实验室名单附件需图形验证码',
    '042': '单位页面已撤(404)',
    '046': '柔性电子学院名单为图片内嵌, 不可机读',
}
problems = []


def norm_mode(m):
    return '非全日制' if '非全' in (m or '') else '全日制'


def norm_major(m):
    m = re.sub(r'\s+', '', m or '')
    return m.replace('(', '（').replace(')', '）')


def load_luqu():
    tbs = parse_pdf_tables(os.path.join(RAW, '拟录取_统考.pdf'))
    names, agg = {}, {}
    n = 0
    for _, tb in tbs:
        for r in tb:
            r = [re.sub(r'\s+', '', c) for c in r]
            if len(r) < 8 or not re.fullmatch(r'\d{3}', r[0] or ''):
                continue
            if not re.fullmatch(r'\d{6}', r[2] or ''):
                continue
            cand = r[5] if len(r) > 5 else ''
            if not re.fullmatch(r'\d{15}', cand or ''):
                continue
            names.setdefault(r[0], r[1])
            k = (r[0], r[2], norm_major(r[3]), norm_mode(r[4]))
            a = agg.setdefault(k, [0, 0])
            a[0] += 1
            n += 1
            if cand[:5] != SCODE:
                a[1] += 1
    print('录取端考生数:', n, ' 其中可识别调剂:', sum(v[1] for v in agg.values()))
    return names, agg


def parse_type_a(unit):
    t = open(os.path.join(PAGES, f'{unit}.html'), encoding='utf-8', errors='ignore').read()
    out = []
    for tb in html_tables(t):
        hi = None
        for i, r in enumerate(tb[:4]):
            j = ''.join(r)
            if '进入复试人' in j and '专业代码' in j:
                hi = i
                break
        if hi is None:
            continue
        head = [re.sub(r'\s+', '', c) for c in tb[hi]]
        try:
            ci = head.index('专业代码')
            mi = next(j for j, h in enumerate(head) if h.startswith('专业名'))
            di = next(j for j, h in enumerate(head) if h in ('学习方式', '学习形式'))
            fi = next(j for j, h in enumerate(head) if h.startswith('进入复试人'))
        except StopIteration:
            continue
        for r in tb[hi + 1:]:
            r = [re.sub(r'\s+', '', c) for c in r]
            if len(r) <= max(ci, mi, di, fi):
                continue
            if not re.fullmatch(r'\d{6}|\d{5}Z\d', r[ci] or ''):
                continue
            m = re.match(r'(\d+)', r[fi])
            if not m:
                continue
            out.append((r[ci], norm_major(r[mi]), norm_mode(r[di]), int(m.group(1))))
    return out


def dl(url, dest, referer):
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return True
    try:
        data = fetch(url, referer=referer, timeout=60)
        if data and len(data) > 1000 and data[:4] == b'%PDF':
            with open(dest, 'wb') as f:
                f.write(data)
            return True
    except Exception as e:
        print('DL FAIL', url, e)
    return False


def count_score_pdf(path):
    """成绩公示PDF: 按 cand[5:11]=专业代码 计数(仅一志愿10475前缀, 剔除放弃/未参加)。
    返回 {(code, mode): set(cand)}"""
    groups = {}
    for _, tb in parse_pdf_tables(path):
        mi = None
        for i, r in enumerate(tb[:3]):
            for j, c in enumerate(r):
                if re.sub(r'\s+', '', c) in ('学习方式', '学习形式'):
                    mi = j
        for r in tb:
            txt = ' '.join(r)
            if re.search(r'放弃|未参加复试|缺考', txt):
                continue
            m = re.search(r'(?:^|\D)(\d{15})(?:\D|$)', txt)
            if not m:
                continue
            cand = m.group(1)
            if cand[:5] != SCODE:
                continue
            code = cand[6:12]
            mode = '全日制'
            if mi is not None and mi < len(r):
                mode = norm_mode(r[mi])
            groups.setdefault((code, mode), set()).add(cand)
    return groups


PAGE_URL = {}
for ln in open(os.path.join(PAGES, 'list.tsv'), encoding='utf-8'):
    ln = ln.strip()
    if ln:
        c, u = ln.split('\t')
        PAGE_URL[c] = u


def main():
    unit_names, luqu = load_luqu()
    fushi = {}        # (unit, code, mode) -> cnt
    fushi_major = {}  # (unit, code) -> major

    def add_fushi(unit, code, major, mode, cnt):
        fushi[(unit, code, mode)] = fushi.get((unit, code, mode), 0) + cnt
        if major:
            fushi_major.setdefault((unit, code), major)

    for unit in TYPE_A:
        rows = parse_type_a(unit)
        if not rows:
            problems.append(f'{unit}({unit_names.get(unit, "?")}) A类表解析为空')
        for code, major, mode, cnt in rows:
            add_fushi(unit, code, major, mode, cnt)
        print(f'A {unit} {len(rows)}专业 {sum(r[3] for r in rows)}人')

    for unit, code, major, mode, cnt in HARDCODE:
        add_fushi(unit, code, major, mode, cnt)
    print('C 硬编码', sum(r[4] for r in HARDCODE), '人')

    for unit, (url, ref) in SCORE_PDFS.items():
        dest = os.path.join(RAW, f'复试_{unit}_成绩公示.pdf')
        if not dl(url, dest, ref):
            problems.append(f'{unit}({unit_names.get(unit, "?")}) 成绩公示PDF下载失败')
            continue
        gs = count_score_pdf(dest)
        for (code, mode), cands in gs.items():
            if unit == '001':
                mode = '非全日制'  # MPA公示均为非全日制, PDF合并单元格致学习方式大量缺失
            add_fushi(unit, code, '', mode, len(cands))
        print(f'D {unit} {len(gs)}组 {sum(len(v) for v in gs.values())}人')

    for unit in TYPE_EMBED:
        t = open(os.path.join(PAGES, f'{unit}.html'), encoding='utf-8', errors='ignore').read()
        host = re.search(r'https://([a-z0-9.\-]+)/', PAGE_URL[unit]).group(1)
        m = re.search(r'showVsbpdfIframe\("(/__local/[^"]+\.pdf)"', t)
        if not m:
            problems.append(f'{unit}({unit_names.get(unit, "?")}) 未找到内嵌名单PDF')
            continue
        dest = os.path.join(RAW, f'复试_{unit}_embed.pdf')
        if not dl(f'https://{host}{m.group(1)}', dest, PAGE_URL[unit]):
            problems.append(f'{unit}({unit_names.get(unit, "?")}) 内嵌PDF下载失败')
            continue
        gs = count_score_pdf(dest)
        for (code, mode), cands in gs.items():
            add_fushi(unit, code, '', mode, len(cands))
        print(f'E {unit} {len(gs)}组 {sum(len(v) for v in gs.values())}人')

    # 合并
    agg, bad_keys = {}, []
    for (unit, code, major, mode), (lq, tj) in luqu.items():
        fcnt = fushi.get((unit, code, mode), 0)
        if fcnt == 0:
            continue
        college = unit_names.get(unit, unit)
        key = (college, code, major, mode)
        tongkao = lq - tj
        if tongkao > fcnt:
            bad_keys.append((key, fcnt, lq, tj))
            continue
        agg[key] = {'fushi': fcnt, 'luqu': lq, 'luqu_tiaoji': tj, 'luqu_unknown_id': 0}
    for k in bad_keys:
        problems.append(f'统考录取>复试: {k[0]} 复试{k[1]}/拟录取{k[2]}/调剂{k[3]} (已剔除)')
    for u, why in MISSING.items():
        problems.append(f'{u}({unit_names.get(u, "?")}): {why}, 该单位未覆盖')
    print('产出行数:', len(agg), ' 红线剔除:', len(bad_keys))

    source_meta = {
        'site': 'grs.henu.edu.cn',
        'label': LUQU_LABEL,
        'article_url': HUI_ZONG,
        'title': '河南大学2026年各招生学院复试实施细则及复试名单汇总+全校统考拟录取名单公示',
        'file': '复录比管线/原始件/河南大学/拟录取_统考.pdf',
    }
    scope_extra = ('复试端为各学院一志愿复试名单/复试分数线表进入复试人数(部分经镜像或成绩公示);'
                   '录取端为全校统考拟录取名单(不含推免,推免另册);'
                   '002/006/009/011/018/022/030/032/035/036/037/038/042/046单位未覆盖(撤页或验证码)')
    path, n = emit_migration(SCHOOL, SCODE, agg, source_meta, MIG_NO, scope_extra)
    print('migration:', path, n)
    tot_f = sum(a['fushi'] for a in agg.values())
    tot_l = sum(a['luqu'] for a in agg.values())
    tot_tj = sum(a['luqu_tiaoji'] for a in agg.values())
    log_source(SCHOOL, [
        f'{LUQU_URL} | {LUQU_LABEL} | 考生6036 含调剂{sum(v[1] for v in luqu.values())}',
        f'{HUI_ZONG} | 复试名单汇总 | 产出{n}行 复试{tot_f}/拟录取{tot_l}(含调剂{tot_tj})',
    ])
    out_json(SCHOOL, {'rows': n, 'totals': {'复试': tot_f, '拟录取': tot_l, '其中调剂': tot_tj},
                      'problems': problems, 'mig': MIG_NO,
                      'covered_units': sorted({k[0] for k in agg})})


if __name__ == '__main__':
    main()
