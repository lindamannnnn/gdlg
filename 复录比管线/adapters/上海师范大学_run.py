# -*- coding: utf-8 -*-
"""上海师范大学 2026 复录比推算（定制适配器，MIG 0082）
路线 a': 学院级《一志愿复试名单》+《一志愿复试结果(拟录取)》双端配对。
  校级拟录取名单公示期后附件撤下(2026-04-28~05-09)，故走学院双端。
口径: 两端均为一志愿公示(考号前5位=10270)，组内不含调剂；
  复试人数=复试名单考生行(剔 立功/免初试/推免 行)；
  统考录取=拟录取行(剔 推免/少干 备注行,教育学院名单含推免故该学院不采用)；
  打码考号(1027062100010**)来源为一志愿公示,直接信任。
  direction 列存学习方式(''=全日制,'非全日制')，与 0063 大连理工惯例一致。
覆盖(双端齐): 商学院/音乐学院/马克思主义学院/体育学院/哲学与法政学院(专业型部分)。
单边记 problems: 人文/数理(仅复试端); 美术/教育/外国语(仅录取端);
  哲法学术型+社工(复试结果二未发布); 马院党史党建学(一志愿无录取)。
"""
import sys, os, re
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import pdf_text_lines, aggregate, verify, emit_migration, out_json
import xlrd

SCHOOL = '上海师范大学'
CODE = '10270'
MIG_NO = 82
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

problems = []
rows = []

ID15 = re.compile(r'10270\d{10}')
IDMASK = re.compile(r'10270\d{8}\*+')
CJK = re.compile(r'^[\u4e00-\u9fff·\*\s]+')
MODE = re.compile(r'非全日制|全日制')


def pdftext(name):
    return '\n'.join(t for _, t in pdf_text_lines(os.path.join(RAW, name)))


def chunks(txt, idpat):
    """按考号切分，yield (id, body)。"""
    ms = list(idpat.finditer(txt))
    for i, m in enumerate(ms):
        end = ms[i + 1].start() if i + 1 < len(ms) else len(txt)
        yield m.group(0), txt[m.end():end]


def pick_mode(body):
    m = MODE.search(body)
    return m.group(0) if m else '全日制'


def pick_major(body, majors):
    """majors: [(正则或字面, 标准名, 代码)] 按出现位置取最早命中。"""
    best = None
    for pat, std, code in majors:
        m = re.search(pat, body)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), std, code)
    return (best[1], best[2]) if best else (None, None)


def add(college, code, major, mode, cand, name, kind):
    rows.append({'college': college, 'code': code, 'major': major,
                 'direction': '' if mode == '全日制' else '非全日制',
                 'cand': cand, 'name': name, 'kind': kind})


SFB_MAJ = [('应用经济学', '应用经济学', '020200'), ('工商管理', '工商管理', '125100'),
           ('金融', '金融', '025100'), ('会计', '会计', '125300')]


def parse_sfb_fushi():
    txt = pdftext('sfb_fushi.pdf')
    n = 0
    for cid, body in chunks(txt, ID15):
        major, code = pick_major(body, SFB_MAJ)
        if not major:
            continue
        mode = pick_mode(body)
        name = (CJK.match(body.strip()) or [None])[0]
        add('商学院', code, major, mode, cid, (name or '').strip(), '复试')
        n += 1
    return n


def parse_sfb_luqu(fname):
    txt = pdftext(fname)
    n = 0
    for cid, body in chunks(txt, ID15):
        major, code = pick_major(body, SFB_MAJ)
        if not major:
            continue
        mode = pick_mode(body)
        add('商学院', code, major, mode, cid, '', '拟录取')
        n += 1
    return n


MUS_CODE = {'135200': ('音乐', '135200'), '130100': ('艺术学', '130100'),
            '135300': ('舞蹈', '135300')}


def parse_music_fushi():
    txt = pdftext('music_fushi.pdf')
    n = 0
    for cid, body in chunks(txt, ID15):
        typ = re.search(r'全国统考|推免', body)
        if not typ or typ.group(0) == '推免':
            continue
        mc = re.search(r'\b(135200|130100|135300)\b', body)
        if not mc:
            continue
        major, code = MUS_CODE[mc.group(1)]
        mode_m = MODE.search(body[typ.end():])
        mode = mode_m.group(0) if mode_m else '全日制'
        add('音乐学院', code, major, mode, cid, '', '复试')
        n += 1
    return n


def parse_music_luqu():
    txt = pdftext('music_luqu.pdf')
    n = 0
    for cid, body in chunks(txt, ID15):
        mj = re.search(r'艺术学|音乐|舞蹈', body)
        if not mj:
            continue
        major = mj.group(0)
        code = {'音乐': '135200', '艺术学': '130100', '舞蹈': '135300'}[major]
        mode = pick_mode(body[mj.end():])
        add('音乐学院', code, major, mode, cid, '', '拟录取')
        n += 1
    return n


MARX_MAJ = [('学科教学（思政）', '学科教学(思政)', '045102'),
            ('马克思主义理论', '马克思主义理论', '030500'),
            ('中共党史党建学', '中共党史党建学', '030700')]


def parse_marx_fushi():
    """无考号：姓名 专业 方向 5个分数。"""
    txt = re.sub(r'\s+', ' ', pdftext('marx_fushi.pdf'))
    pat = re.compile(
        r'([\u4e00-\u9fff·]{2,6})\s+(学科教学（思政）|马克思主义理论|中共党史党建学)'
        r'\s+([\u4e00-\u9fff（）()]+?)\s+\d{2,3}\s+\d{2,3}\s+\d{2,3}\s+\d{2,3}\s+\d{3}(?=\s|$)')
    n = 0
    for m in pat.finditer(txt):
        name, mj, _dir = m.group(1), m.group(2), m.group(3)
        std, code = next((s, c) for p, s, c in MARX_MAJ if p == mj)
        add('马克思主义学院', code, std, '全日制', '', name, '复试')
        n += 1
    return n


def parse_marx_luqu():
    txt = pdftext('marx_luqu.pdf')
    n = 0
    for cid, body in chunks(txt, ID15):
        major, code = pick_major(body, MARX_MAJ)
        if not major:
            continue
        add('马克思主义学院', code, major, '全日制', cid, '', '拟录取')
        n += 1
    return n


TIYU_CODE = {'体育教育训练学': '040303', '体育教学': '045201',
             '运动训练': '045202', '社会体育指导': '045204'}


def parse_tiyu_fushi():
    wb = xlrd.open_workbook(os.path.join(RAW, 'tiyu_fushi.xls'))
    sh = wb.sheet_by_index(0)
    n = 0
    for i in range(sh.nrows):
        row = [str(sh.cell_value(i, j)).strip() for j in range(sh.ncols)]
        cand, name, major, note = row[1], row[2], row[3], row[8] if len(row) > 8 else ''
        if not ID15.fullmatch(cand) or major not in TIYU_CODE:
            continue
        if re.search(r'立功|退役|免初试|少干|士兵', note):
            continue
        add('体育学院', TIYU_CODE[major], major, '全日制', cand, name, '复试')
        n += 1
    return n


def parse_tiyu_luqu():
    txt = pdftext('tiyu_luqu.pdf')
    n = 0
    for cid, body in chunks(txt, ID15):
        mj = re.search(r'体育教育训练学|社会体育指导|体育教学|运动训练', body)
        if not mj:
            continue
        major = mj.group(0)
        add('体育学院', TIYU_CODE[major], major, '全日制', cid, '', '拟录取')
        n += 1
    return n


def parse_fazheng_fushi(fname):
    txt = pdftext(fname)
    n = 0
    for cid, body in chunks(txt, IDMASK):
        # 形态: \n姚*禹\n035102法律（法学）全日制\n66\n... (代码/专业/方式可粘连)
        mc = re.search(r'(\d{6})\s*([\u4e00-\u9fff（）()]+?)\s*(非全日制|全日制)', body)
        if not mc:
            continue
        code, major, mode = mc.group(1), mc.group(2), mc.group(3)
        major = major.replace('（', '(').replace('）', ')')
        name = (re.search(r'[\u4e00-\u9fff][\u4e00-\u9fff\*·]*', body) or [None])[0]
        # 打码考号可能同号多人,cand拼姓名防去重塌陷(前5位仍是10270)
        cand = cid + '|' + (name or '')
        add('哲学与法政学院', code, major, mode, cand, '', '复试')
        n += 1
    return n


def parse_fazheng_luqu():
    txt = pdftext('fazheng_luqu1.pdf')
    n = 0
    for cid, body in chunks(txt, IDMASK):
        mj = re.search(r'法律（非法学）|法律（法学）|应用伦理|公共管理|社会工作', body)
        if not mj:
            continue
        major = mj.group(0).replace('（', '(').replace('）', ')')
        code = {'法律(非法学)': '035101', '法律(法学)': '035102',
                '应用伦理': '015100', '公共管理': '125200', '社会工作': '035200'}[major]
        mode = pick_mode(body[mj.end():])
        name = (re.search(r'[\u4e00-\u9fff][\u4e00-\u9fff\*·]*', body) or [None])[0]
        cand = cid + '|' + (name or '')
        add('哲学与法政学院', code, major, mode, cand, '', '拟录取')
        n += 1
    return n


def main():
    stats = {}
    stats['商学院复试'] = parse_sfb_fushi()
    stats['商学院录取-工商管理'] = parse_sfb_luqu('sfb_luqu1.pdf')
    stats['商学院录取-金融应经'] = parse_sfb_luqu('sfb_luqu2.pdf')
    stats['商学院录取-会计'] = parse_sfb_luqu('sfb_luqu3_kuaiji.pdf')
    stats['音乐学院复试'] = parse_music_fushi()
    stats['音乐学院录取'] = parse_music_luqu()
    stats['马克思复试'] = parse_marx_fushi()
    stats['马克思录取'] = parse_marx_luqu()
    stats['体育复试'] = parse_tiyu_fushi()
    stats['体育录取'] = parse_tiyu_luqu()
    stats['哲法复试-专'] = parse_fazheng_fushi('fazheng_fushi_zy.pdf')
    stats['哲法复试-学'] = parse_fazheng_fushi('fazheng_fushi_xs.pdf')
    stats['哲法录取-结果一'] = parse_fazheng_luqu()
    for k, v in stats.items():
        print(f'  {k}: {v}')

    # 单边学院记 problems
    problems.extend([
        '人文学院: 仅一志愿复试名单(renwen.shnu.edu.cn/ee/28,约251人),一志愿拟录取结果未公示(校级名单公示期后撤下),未产出',
        '数理学院: 仅一志愿复试名单(mathsc ed/83),一志愿拟录取结果未公示(仅调剂拟录取),未产出',
        '美术学院: 仅一志愿拟录取(ef/1d,艺术学+美术与书法),复试名单未公示(考场安排无名单),未产出',
        '教育学院: 仅一志愿拟录取(d930f4ca,无考号仅姓名且含推免/少干备注),复试名单未公示,未产出',
        '外国语学院: 仅一志愿拟录取75人(f490abca),复试名单未公示,未产出',
        '哲学与法政学院: 学术型42人复试+社工,复试结果(二)未发布,仅产出结果(一)覆盖专业',
        '其余学院(影视传媒/旅游/信机电/建工/生科/化学/环地/学前/心理/退役军人/对外汉语/国际教师教育): 未系统采集,校级名单撤下后无双端来源',
    ])

    agg = aggregate(rows, CODE)
    # 单边组 → problems
    for (college, code, major, direction), a in sorted(agg.items()):
        tk = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] > 0 and a['luqu'] == 0:
            problems.append(f'仅复试端: {college}/{major}/{direction or "全日制"} 复试{a["fushi"]} 录取0(无拟录取公示)')
        elif a['luqu'] > 0 and a['fushi'] == 0:
            problems.append(f'仅录取端: {college}/{major}/{direction or "全日制"} 录取{a["luqu"]} 复试0(名单缺)')
        elif a['fushi'] > 0 and tk > a['fushi']:
            problems.append(f'录取>复试: {college}/{major}/{direction or "全日制"} 复试{a["fushi"]}/统考录取{tk}')

    vprobs, rep = verify(agg, SCHOOL)
    problems.extend(vprobs)
    for line in rep:
        print(line)
    print('--- groups ---')
    for (college, code, major, direction), a in sorted(agg.items()):
        tk = a['luqu'] - a['luqu_tiaoji']
        print(f'  {college}|{code}|{major}|{direction or "全日制"} 复试{a["fushi"]} 录取{a["luqu"]} 统考{tk}')

    source_meta = {
        'site': 'shnu.edu.cn',
        'label': '上海师范大学各学院2026年硕士一志愿复试名单及一志愿复试结果(拟录取)公告(双端)',
        'article_url': 'https://yjsc.shnu.edu.cn/f7/66/c17206a849766/page.htm',
        'title': '上海师范大学2026年硕士研究生招生复试录取(学院双端名单)',
        'file': '复录比管线/原始件/上海师范大学/',
    }
    scope_extra = ('校级拟录取名单公示期后附件撤下,改走学院级一志愿双端;'
                   'direction列存学习方式;打码考号(10270621005**)来源一志愿公示直接信任;'
                   '覆盖5学院,单边学院见problems')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra)
    print('migration:', path, n, '行')
    out_json(SCHOOL, {'stats': stats, 'problems': problems,
                      'agg': {'|'.join(k): {kk: vv for kk, vv in v.items() if kk != 'names'}
                              for k, v in agg.items()}})
    print('--- problems ---')
    for p in problems:
        print(' *', p)


if __name__ == '__main__':
    main()
