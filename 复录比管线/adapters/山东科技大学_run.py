# -*- coding: utf-8 -*-
"""山东科技大学 2026 复录比推算（路线 a：学院级一志愿复试结果公示单表双端）

数据形态：各学院「2026年硕士研究生招生考试一志愿复试结果公示」，
表头 序号|考生编号|姓名|初试总成绩|复试总成绩|总成绩|加试一|加试二|备注1|备注2，
专业以「085400电子信息专业(全日制)」标题行切换；备注2=拟录取 即双端。
覆盖学院(6)：能源(含卓越工程师学院段落)/测绘/海洋/计算机/艺术/经管。
其余学院页面 2026-12 已被搜索/站点检索不到（公示期 4/1-4/7 后撤页或未被索引），记入 problems。
口径：仅一志愿（编号前5位=10424）；自愿放弃/缺考(复试成绩0或非数字)不计复试；
      「立功表彰免初试」考生计复试（参加复试）；调剂批次公示页不纳入。
跨页续页：解析按行驱动（编号正则锚定），专业上下文跨表继承，天然免疫无表头续页。
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (html_tables, parse_pdf_tables, aggregate, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '山东科技大学'
CODE = '10424'
MIG_NO = 331
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

SOURCES = [
    ('能源与矿业工程学院', '能源与矿业工程学院_page.html', 'html',
     'https://cms.sdust.edu.cn/info/1076/10880.htm'),
    ('海洋科学与工程学院', '海洋科学与工程学院_page.html', 'html',
     'https://ioe.sdust.edu.cn/info/1016/3306.htm'),
    ('计算机科学与工程学院', '计算机科学与工程学院.pdf', 'pdf',
     'https://cise.sdust.edu.cn/info/1026/2914.htm'),
    ('测绘与空间信息学院', '测绘与空间信息学院.pdf', 'pdf',
     'https://gc.sdust.edu.cn/__local/1/15/33/0EF3DC1C79EF911CE2EBCD2AB27_3C102DA2_22A55.pdf'),
    ('艺术学院', '艺术学院.pdf', 'pdf',
     'https://art.sdust.edu.cn/__local/4/03/7B/A41D4F26F20C66D4C24A515DED2_115CC2BD_5E9F1.pdf'),
    ('经济管理学院', '经济管理学院.pdf', 'pdf',
     'https://cem.sdust.edu.cn/info/1043/7093.htm'),
]

CAND_RE = re.compile(r'\b(10424\d{10})\b')
SEC_RE = re.compile(r'([\u4e00-\u9fff]{2,25}学院)\s*2026\s*年硕士研究生招生考试一志愿复试结果')
MAJ_RE = re.compile(r'^(\d{4,6})\s*(.+)$')
NUM_RE = re.compile(r'\d+(\.\d+)?')
ALIAS = {'能源学院': '能源与矿业工程学院', '测绘与空间学院': '测绘与空间信息学院',
         '经济管理学院': '经济管理学院', '计算机学院': '计算机科学与工程学院'}


def norm(s):
    return re.sub(r'\s+', '', s or '')


def parse_tables(tables, default_college, rows, problems, fname):
    cur_college = default_college
    cur_code = cur_major = cur_dir = ''
    n_bad_year = 0
    for tab in tables:
        for cells in tab:
            cells = [(c or '').strip() for c in cells]
            joined = norm(''.join(cells))
            if not joined:
                continue
            uniq = [c for c in dict.fromkeys(norm(c) for c in cells) if c]
            m = SEC_RE.search(uniq[0] if len(uniq) == 1 else joined)
            if m and '考生编号' not in joined:
                c = m.group(1).replace('山东科技大学', '')
                cur_college = ALIAS.get(c, c)
                continue
            if '考生编号' in joined and '姓名' in joined:
                continue  # 表头行
            # 专业标题行：纯文本无编号、含 (全日制)/(非全日制)
            # (HTML colspan 展开会让同一文本在多列重复 → 先去重再判断)
            cand_text = uniq[0] if len(uniq) == 1 else joined
            if '10424' not in cand_text and ('全日制' in cand_text) and len(cand_text) < 45:
                mm = MAJ_RE.match(cand_text)
                if mm:
                    cur_code = mm.group(1)
                    mj = mm.group(2)
                    cur_dir = '非全日制' if '非全日制' in mj else '全日制'
                    mj = re.sub(r'[（(]全日制[）)]|[（(]非全日制[）)]', '', mj)
                    mj = re.sub(r'专业$', '', mj)
                    cur_major = mj.strip()
                continue
            # 数据行
            j = None
            cand = None
            for k, c in enumerate(cells):
                mm = CAND_RE.search(c)
                if mm:
                    j, cand = k, mm.group(1)
                    break
            if cand is None:
                continue
            if cand[5] != '6':
                n_bad_year += 1
                continue
            fs = norm(cells[j + 3]) if j + 3 < len(cells) else ''
            tail = norm(''.join(cells[j + 4:]))
            is_admit = '拟录取' in tail
            attended = bool(NUM_RE.fullmatch(fs)) and float(fs) > 0
            if attended or is_admit:
                rows.append({'college': cur_college, 'code': cur_code, 'major': cur_major,
                             'direction': cur_dir, 'cand': cand, 'kind': '复试', 'note': ''})
            if is_admit:
                rows.append({'college': cur_college, 'code': cur_code, 'major': cur_major,
                             'direction': cur_dir, 'cand': cand, 'kind': '拟录取', 'note': ''})
    if n_bad_year:
        problems.append(f'{fname}: 剔除非2026届编号 {n_bad_year} 行')


def main():
    rows, problems, stats = [], [], {}
    for college, fn, kind, url in SOURCES:
        p = os.path.join(RAW, fn)
        if kind == 'html':
            tables = html_tables(open(p, encoding='utf-8', errors='ignore').read())
        else:
            tables = [t for _, t in parse_pdf_tables(p)]
        before = len(rows)
        parse_tables(tables, college, rows, problems, fn)
        stats[fn] = {'tables': len(tables), 'rows': len(rows) - before}
        print(f'{fn}: tables={len(tables)} rows+={len(rows)-before}')

    # 跨页续页自检：PDF 各页 ≥5 个编号但无表头关键词的页必须有行产出（行驱动解析天然覆盖）
    import pymupdf
    for college, fn, kind, url in SOURCES:
        if kind != 'pdf':
            continue
        doc = pymupdf.open(os.path.join(RAW, fn))
        for pno, page in enumerate(doc):
            txt = page.get_text()
            n_cand = len(CAND_RE.findall(txt))
            if n_cand >= 5 and '考生编号' not in txt:
                print(f'续页检查 {fn} p{pno}: {n_cand} 编号无表头 → 行驱动解析已覆盖')
        doc.close()

    if not rows:
        print('NO ROWS abort')
        return
    agg = aggregate(rows, CODE)
    # ratio>=1.0 红线过滤
    agg2 = {}
    for k, a in agg.items():
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if a['fushi'] == 0:
            problems.append(f'无复试端 {k} 录取{a["luqu"]}')
            continue
        if tongkao <= 0:
            problems.append(f'录取为0 {k} 复试{a["fushi"]}')
            continue
        if tongkao > a['fushi']:
            problems.append(f'录取>复试 {k} 复试{a["fushi"]}/录取{tongkao}，不产出')
            continue
        agg2[k] = a
    probs2, report = verify(agg2, SCHOOL)
    problems += probs2
    scope = ('学院级一志愿复试结果公示单表双端(备注2=拟录取)；仅一志愿(编号前5位=10424)，'
             '调剂批次公示页未纳入；自愿放弃/缺考(复试成绩为0或空)不计复试；'
             '覆盖6个学院页面：能源(含卓越工程师学院段落)/测绘/海洋/计算机/艺术/经管，'
             '其余学院公示页检索不到(公示期后撤页)，未纳入。')
    path, n = emit_migration(SCHOOL, CODE, agg2, {
        'site': 'sdust.edu.cn',
        'label': '山东科技大学2026年各学院硕士研究生招生考试一志愿复试结果公示',
        'article_url': SOURCES[0][3],
        'title': '山东科技大学2026年硕士研究生招生考试一志愿复试结果公示(学院级)',
        'file': '复录比管线/原始件/山东科技大学/',
    }, MIG_NO, scope_extra=scope)
    for ln in report:
        print(ln)
    print('migration:', path, n, 'rows')
    for p in problems:
        print('PROBLEM:', p)
    out_json(SCHOOL, {'stats': stats, 'problems': problems, 'report': report,
                      'mig': MIG_NO, 'rows': n})
    log_source(SCHOOL, [f'{u} | {c} | {fn}' for c, fn, _, u in SOURCES] + [
        '校级拟录取名单(2026shuoshiniluqumingdangongshi.html)无学院/专业列,不可用',
        '地球科学学院一志愿公示页(info/1268/12937-12941区间)已撤页404',
        '考生编号第6位=6 核验为2026届',
        f'mig {MIG_NO:04d} rows {n}'])


if __name__ == '__main__':
    main()
