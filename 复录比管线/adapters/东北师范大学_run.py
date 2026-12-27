# -*- coding: utf-8 -*-
"""东北师范大学 2026 复录比推算（B组号段 0120-0129，本校 MIG_NO=121）
数据形态: 各学院「复试名单PDF」(复试端) + 各学院「拟录取名单PDF」(录取端) 配对。
  中央查询API(yz.nenu.edu.cn)已关闭、全校拟录取名单链接失效，故用学院级双端。
口径: 复录比=复试人数÷统考录取(拟录取剔除可识别调剂,编号前5位!=10200)。
  复试端剔除 缺考/放弃/弃考/未参加 行; 双端均剔除 推免/骨干/士兵/退役/立功/单考 专项行。
覆盖: 文/美术/数学/信息/体育/历史/心理(专硕)/经管(仅工商管理)/化学 9 学院双端;
  音乐/教育学部/生科/传媒 仅复试端(录取页撤下), 外国语/环境 仅录取端(复试页撤下)。
"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf
from pipeline import (parse_pdf_tables, log_source, verify,
                      emit_migration, out_json)

SCHOOL = '东北师范大学'
CODE = '10200'
MIG_NO = 121
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

# (学院, 复试PDF, 录取PDF, 录取端来源页面)
PAIRS = [
    ('文学院', 'fushi/chinese.pdf', 'luqu/chinese.pdf',
     'https://chinese.nenu.edu.cn/info/1091/25731.htm'),
    ('美术学院', 'fushi/fineart.pdf', 'luqu/fineart.pdf',
     'https://fineart.nenu.edu.cn/ (拟录取名单直链PDF)'),
    ('数学与统计学院', 'fushi/math.pdf', 'luqu/math.pdf',
     'https://math.nenu.edu.cn/info/1010/13682.htm'),
    ('信息科学与技术学院', 'fushi/ist.pdf', 'luqu/ist.pdf',
     'https://ist.nenu.edu.cn/info/1048/2181.htm'),
    ('体育学院', 'fushi/pe.pdf', 'luqu/pe.pdf',
     'https://pe.nenu.edu.cn/info/3728/6663.htm'),
    ('历史文化学院', 'fushi/sohac.pdf', 'luqu/sohac.pdf',
     'https://sohac.nenu.edu.cn/info/1011/4134.htm'),
    ('心理学院', 'fushi/psy.pdf', 'luqu/psy.pdf',
     'https://psy.nenu.edu.cn/info/1077/7092.htm (仅专业硕士拟录取)'),
    ('经济与管理学院', 'fushi/bs.pdf', 'luqu/bs.pdf',
     'https://bs.nenu.edu.cn/info/1383/7873.htm (4月29日更新,仅工商管理)'),
    ('化学学院', 'fushi/chem.pdf', 'luqu/chem.pdf',
     'https://chem.nenu.edu.cn/info/1042/6763.htm'),
]

CODE_RE = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)')
CAND_RE = re.compile(r'(?<!\d)(\d{15})(?!\d)')
ABSENT_RE = re.compile(r'缺考|放弃|弃考|未参加')
SPECIAL_RE = re.compile(r'推免|推荐免试|骨干|士兵|退役|立功|单考')


def norm_major(s):
    return re.sub(r'\s+', '', s or '')


def parse_rows(path, kind, college, problems):
    """解析名单PDF → (rows, 文本编号数)。
    row: dict(kind, college, code, major, direction, cand, name, skip)"""
    full = os.path.join(RAW, path)
    tables = parse_pdf_tables(full)
    txt_n = len(CAND_RE.findall(
        ''.join(p.get_text() for p in pymupdf.open(full))))
    rows = []
    for pno, t in tables:
        for r in t:
            cells = [(c or '').replace('\n', ' ').strip() for c in r]
            joined = ' '.join(cells)
            m = CAND_RE.search(joined)
            if not m:
                continue
            cand = m.group(1)
            code, major, direction = '', '', ''
            cm = CODE_RE.match(cells[0]) if cells else None
            if cm:
                code = cm.group(1)
                major = norm_major(cells[0][cm.end():].strip())
                if len(cells) > 1 and re.match(r'^\d{2}\s*', cells[1]):
                    direction = norm_major(cells[1])
            else:
                for c in cells:
                    cm2 = CODE_RE.match(c)
                    if cm2:
                        code = cm2.group(1)
                        major = norm_major(c[cm2.end():].strip())
                        break
            if not major and code:
                ci = cells.index(next(c for c in cells if CODE_RE.match(c)))
                if ci + 1 < len(cells):
                    major = norm_major(cells[ci + 1])
            name = ''
            if len(cells) > 3:
                name = cells[3].strip()
            skip = bool(SPECIAL_RE.search(joined))
            if kind == '复试' and ABSENT_RE.search(joined):
                skip = True
            rows.append(dict(kind=kind, college=college, code=code,
                             major=major, direction=direction, cand=cand,
                             name=name, skip=skip))
    if abs(len(rows) - txt_n) > max(2, txt_n * 0.03):
        problems.append(f'{college}{kind}端跨页疑丢行: 表格{len(rows)}行 vs 文本编号{txt_n}个 ({path})')
    return rows, txt_n


def main():
    problems = []
    log_lines = []
    agg = {}
    seen = set()
    for college, fp, lp, src in PAIRS:
        frows, ftxt = parse_rows(fp, '复试', college, problems)
        lrows, ltxt = parse_rows(lp, '拟录取', college, problems)
        print(f'{college}: 复试{len(frows)}行(文本{ftxt}) 录取{len(lrows)}行(文本{ltxt})')
        log_lines.append(f'{college} 复试端={fp} {len(frows)}行; 录取端={lp} {len(lrows)}行; 来源 {src}')
        for r in frows + lrows:
            if r['skip']:
                continue
            key = (r['college'], r['code'], r['major'], r['direction'])
            dk = (r['kind'], r['cand'], key)
            if dk in seen:
                continue
            seen.add(dk)
            a = agg.setdefault(key, {'fushi': 0, 'luqu': 0,
                                     'luqu_tiaoji': 0, 'luqu_unknown_id': 0})
            if r['kind'] == '复试':
                a['fushi'] += 1
            else:
                a['luqu'] += 1
                if r['cand'][:5] != CODE:
                    a['luqu_tiaoji'] += 1

    # 校验与剔除
    for key in sorted(list(agg.keys())):
        a = agg[key]
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] == 0:
            problems.append(f'无复试端 {key} 拟录取{a["luqu"]}(含调剂{a["luqu_tiaoji"]}) 不产出')
            del agg[key]
        elif tongkao <= 0:
            problems.append(f'统考录取=0 {key} 复试{a["fushi"]} 拟录取{a["luqu"]} 不产出')
            del agg[key]
        elif tongkao > a['fushi']:
            problems.append(f'录取>复试 {key} 复试{a["fushi"]}/统考{tongkao} 不产出')
            del agg[key]

    probs, rep = verify(agg, SCHOOL)
    for r in rep:
        print(r)

    scope = ('复试端=各学院2026年硕士研究生复试名单PDF(不含推免),剔除缺考/放弃/弃考行与立功/骨干/士兵等专项行;'
             '录取端=各学院2026年拟录取名单PDF(注明不含推荐免试),剔除可识别调剂(考生编号前5位!=10200)与专项行;'
             '心理学院录取端仅专业硕士、经管学院录取端仅工商管理(4月29日更新版,其余批次公示页已撤);'
             '音乐/教育学部/生科/传媒学院仅复试端存活、外国语/环境学院仅录取端存活,均无法配对不产出;'
             '全校拟录取名单查询系统(yz.nenu.edu.cn)已关闭。')
    source_meta = dict(site='*.nenu.edu.cn',
                       label='东北师范大学各学院2026年复试名单+拟录取名单公示',
                       article_url='https://yjsy.nenu.edu.cn/info/1127/9887.htm',
                       title='东北师范大学2026年硕士研究生复试名单/拟录取名单(各学院)',
                       file='各学院复试名单PDF+拟录取名单PDF')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    print('migration:', path, n, 'rows')
    log_source(SCHOOL, log_lines)
    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    out_json(SCHOOL, dict(rows_produced=n, fushi=tf, luqu=tl,
                          problems=problems + probs))
    print('PROBLEMS:', len(problems) + len(probs))
    for p in (problems + probs)[:30]:
        print('  !', p)


if __name__ == '__main__':
    main()
