# -*- coding: utf-8 -*-
"""南京师范大学 2026 复录比推算（B组号段 0120-0129，本校 MIG_NO=120）
数据形态: 学院级双端配对——各学院「硕士复试名单公示」PDF/XLS(复试端)
  + 各学院「硕士录取名单公示」PDF(录取端)。
  注: 全校拟录取名单(yjszs 17432页,5/14-5/20公示)与部分学院拟录取页已撤,
  网站有瑞数WAF(urllib/curl 412),原始件经 Playwright 携带浏览器会话下载。
口径: 复录比=复试人数÷统考录取(拟录取剔除推免行与可识别调剂,编号前5位!=10319)。
  复试端剔除 缺考/放弃/弃考 行; 双端剔除 少干/士兵/退役/骨干 专项行。
覆盖: 文/法/体育科学/音乐/外国语 5 学院双端;
  化科/教科/海洋/食品/美术 5 学院复试端存活但录取端公示已撤(不产出);
  历史文博学院复试名单页无附件。
"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pymupdf
from pipeline import (parse_pdf_tables, parse_xlsx_rows, log_source, verify,
                      emit_migration, out_json)

SCHOOL = '南京师范大学'
CODE = '10319'
MIG_NO = 120
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

PAIRS = [
    ('文学院', 'fushi/文学院.pdf', 'luqu/文学院.pdf',
     'https://wxy.njnu.edu.cn/info/1105/16446.htm'),
    ('法学院', 'fushi/法学院.pdf', 'luqu/法学院.pdf',
     'https://law.njnu.edu.cn/info/1032/7085.htm'),
    ('体育科学学院', 'fushi/体育科学学院.pdf', 'luqu/体育科学学院.pdf',
     'https://tky.njnu.edu.cn/info/1096/11473.htm'),
    ('音乐学院', 'fushi/音乐学院.pdf', 'luqu/音乐学院.pdf',
     'https://music.njnu.edu.cn/info/1022/5907.htm'),
    ('外国语学院', 'fushi/wy.pdf', 'luqu/外国语学院.pdf',
     'https://wy.njnu.edu.cn/info/1061/12836.htm'),
]

CODE_MAJOR_RE = re.compile(r'^(\d{6}|\d{4}[A-Z]\d)\s*(.*)$')
CAND_RE = re.compile(r'(?<!\d)(\d{9,17})(?!\d)')
ABSENT_RE = re.compile(r'缺考|放弃|弃考|未参加')
SPECIAL_RE = re.compile(r'推免|少干|骨干|士兵|退役|立功|单考')


def parse_text(path, kind, college, major_code_map, problems):
    """无框线PDF文本流回退: 每个单元格一行, 编号行向上回溯专业行。"""
    full = os.path.join(RAW, path)
    lines = [ln.strip() for p in pymupdf.open(full)
             for ln in p.get_text().splitlines() if ln.strip()]
    rows = []
    for i, ln in enumerate(lines):
        m = CAND_RE.search(ln)
        if not m:
            continue
        cand = m.group(1)
        code, major = '', ''
        for j in range(i - 1, max(-1, i - 6), -1):
            prev = re.sub(r'\s+', '', lines[j])
            cm = re.search(r'(\d{6}|\d{4}[A-Z]\d)([^\d]{2,})$', prev)
            if cm:
                code, major = cm.group(1), cm.group(2)
                break
            if prev in major_code_map:
                code, major = major_code_map[prev], prev
                break
        if not code:
            continue
        ctx = ' '.join(lines[max(0, i - 3):i + 6])
        skip = bool(SPECIAL_RE.search(ctx))
        if kind == '复试' and ABSENT_RE.search(ctx):
            skip = True
        rows.append(dict(kind=kind, college=college, code=code,
                         major=major, direction='', cand=cand, skip=skip))
    problems.append(f'{college}{kind}端走文本流回退解析: {len(rows)}行 ({path})')
    return rows, len(rows)


def parse_pdf(path, kind, college, problems, major_code_map=None):
    full = os.path.join(RAW, path)
    tables = parse_pdf_tables(full)
    if not tables or sum(len(t) for _, t in tables) < 3:
        return parse_text(path, kind, college, major_code_map or {}, problems)
    txt_n = len(CAND_RE.findall(
        ''.join(p.get_text() for p in pymupdf.open(full))))
    rows = []
    for pno, t in tables:
        for r in t:
            cells = [(c or '').replace('\n', '').strip() for c in r]
            joined = ' '.join(cells)
            m = CAND_RE.search(joined)
            if not m:
                continue
            cand = m.group(1)
            code, major, direction = '', '', ''
            for c in cells:
                cm = CODE_MAJOR_RE.match(c)
                if cm and cm.group(2) and not cm.group(2).isdigit():
                    code, major = cm.group(1), cm.group(2).strip()
                    break
            if code:
                ci = next(i for i, c in enumerate(cells)
                          if CODE_MAJOR_RE.match(c) and CODE_MAJOR_RE.match(c).group(2) == major)
                if ci + 1 < len(cells):
                    nxt = cells[ci + 1]
                    if nxt and not CAND_RE.fullmatch(nxt) and not re.match(r'^\d+$', nxt):
                        direction = re.sub(r'\s+', '', nxt)
            if not code and major_code_map:
                # 行内无专业代码(如外国语学院复试名单), 用录取端 major→code 映射
                for c in cells:
                    c2 = re.sub(r'\s+', '', c)
                    if c2 in major_code_map:
                        code, major = major_code_map[c2], c2
                        break
            if not code:
                continue
            skip = bool(SPECIAL_RE.search(joined))
            if kind == '复试' and ABSENT_RE.search(joined):
                skip = True
            rows.append(dict(kind=kind, college=college, code=code,
                             major=major, direction=direction,
                             cand=cand, skip=skip))
    if abs(len(rows) - txt_n) > max(2, txt_n * 0.03):
        problems.append(f'{college}{kind}端跨页疑丢行: 表格{len(rows)}行 vs 文本编号{txt_n}个 ({path})')
    return rows, txt_n


def main():
    problems = []
    log_lines = []
    agg = {}
    seen = set()
    for college, fp, lp, src in PAIRS:
        # 先录取端(表格通常完好), 建 major→code 映射供复试端文本回退使用
        lrows, ltxt = parse_pdf(lp, '拟录取', college, problems)
        mc_map = {r['major']: r['code'] for r in lrows if r['code'] and r['major']}
        frows, ftxt = parse_pdf(fp, '复试', college, problems, mc_map)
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

    scope = ('复试端=各学院2026年硕士复试名单公示PDF(考生编号12位,前5位=10319),剔除缺考/放弃行;'
             '录取端=各学院2026年硕士录取名单公示PDF,剔除推免行(备注含推免)、可识别调剂(编号前5位!=10319)与少干/士兵专项行;'
             '全校拟录取名单(研究生招生网,公示期2026-05-14至05-20)已撤,'
             '化科/教科/海洋/食品/美术学院拟录取公示页亦撤(仅复试端,不产出);'
             '网站有瑞数WAF,原始件经Playwright浏览器会话下载。')
    source_meta = dict(site='*.njnu.edu.cn',
                       label='南京师范大学各学院2026年硕士复试名单+录取名单公示',
                       article_url='https://yjszs.njnu.edu.cn/info/1017/17432.htm',
                       title='南京师范大学2026年硕士研究生复试名单/拟录取名单公示(各学院)',
                       file='各学院复试名单PDF+录取名单PDF')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    print('migration:', path, n, 'rows')
    log_source(SCHOOL, log_lines)
    tf = sum(a['fushi'] for a in agg.values())
    tl = sum(a['luqu'] for a in agg.values())
    out_json(SCHOOL, dict(rows_produced=n, fushi=tf, luqu=tl,
                          problems=problems + probs))
    print('PROBLEMS:', len(problems) + len(probs))
    for p in (problems + probs)[:20]:
        print('  !', p)


if __name__ == '__main__':
    main()
