# -*- coding: utf-8 -*-
"""厦门大学 2026 复录比推算（定制适配器，迁移号 0111）
数据形态（2026-12 采集，公示期后）：
  复试端 = 各院系一志愿复试名单（聚创汇总页 357818 收录的官方附件链接逐一探测，
           管理学院/会计学系/财务研究院/经济学院等附件已随公示撤下 410，
           存活 6 个单位：中国语言文学系、台湾研究院、戏剧影视系×2、数字媒体技术系×2；
           马克思主义学院为扫描件无文本层、艺术学院为 rar 压缩包，均无法解析 → 记 problems）
  录取端 = 厦门大学2026年拟录取硕士研究生名单(不含推免) 全校 PDF（52页4054人，
           zs.xmu.edu.cn 2026-05-08 公示原件，经高考直通车转存镜像获取，
           表格解析行数=文字流编号数=4054，无跨页丢失）
口径：复录比=复试人数÷统考录取；统考录取=拟录取中考生编号前5位=10384（一志愿）者，
      前5位≠10384 记调剂剔除；推免不在名单内（名单本身不含推免）。
"""
import sys, os, re, json, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_pdf_tables, parse_xlsx_rows, pdf_text_lines,
                      CAND_RE2, is_tiaoji, emit_migration, out_json, log_source)

SCHOOL = '厦门大学'
CODE = '10384'
MIG_NO = 111
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)

# (文件, 院系所名[与拟录取名单一致], 备注)
FUSHI_FILES = [
    ('fushi_09_厦门大学中国语言文学系2026年硕士研究生复试名单.xlsx', '中国语言文学系'),
    ('fushi_38_台湾研究院2026年硕士研究生复试名单.xlsx.xlsx', '台湾研究院'),
    ('fushi_25_戏剧影视系-艺术学复试名单.pdf.pdf', '戏剧影视系'),
    ('fushi_26_戏剧影视系-戏剧与影视复试名单.pdf.pdf', '戏剧影视系'),
    ('fushi_27_数字媒体技术系-计算机科学与技术复试名单.pdf.pdf', '数字媒体技术系'),
    ('fushi_28_数字媒体技术系-软件工程复试名单.pdf.pdf', '数字媒体技术系'),
]
SECTION_RE = re.compile(r'专业代码和专业名称[：:]\s*(\d{4}[A-Z]\d|\d{5}[0-9A-Z]\d?|\d{6})\s*(.*)')


def parse_fushi_xlsx(path, college):
    """xlsx：section 头行 + 数据行（序号/考生编号/姓名/.../学习方式/报考类别/备注）"""
    out = []
    cur = ('', '')
    for r in parse_xlsx_rows(path):
        joined = ' '.join(c for c in r if c)
        m = SECTION_RE.search(joined)
        if m:
            cur = (m.group(1), re.sub(r'\s+', '', m.group(2)))
            continue
        cm = CAND_RE2.search(joined)
        if not cm:
            continue
        mode = ''
        for c in r:
            if '非全' in (c or ''):
                mode = '非全日制'
                break
            if (c or '').strip() == '全日制':
                mode = '全日制'
        out.append(dict(college=college, code=cur[0], major=cur[1],
                        direction=mode, cand=cm.group(1)))
    return out


def parse_fushi_pdf(path, college):
    """PDF 单专业（或含 section 头）。跨页续页：逐表扫编号锚点，不依赖表头。"""
    out = []
    cur = ('', '')
    n_text = len(CAND_RE2.findall(' '.join(l for _, l in pdf_text_lines(path))))
    for pno, t in parse_pdf_tables(path):
        for r in t:
            joined = ' '.join(c for c in r if c)
            m = SECTION_RE.search(joined)
            if m:
                cur = (m.group(1), re.sub(r'\s+', '', m.group(2)))
                continue
            cm = CAND_RE2.search(joined)
            if not cm:
                continue
            mode = ''
            for c in r:
                if '非全' in (c or ''):
                    mode = '非全日制'
                    break
                if (c or '').strip() == '全日制':
                    mode = '全日制'
            out.append(dict(college=college, code=cur[0], major=cur[1],
                            direction=mode, cand=cm.group(1)))
    n_parsed = len({r['cand'] for r in out})
    assert n_parsed == n_text, f'跨页丢失: {path} 文字流{n_text} vs 解析{n_parsed}'
    return out


def load_admit():
    """全校拟录取 PDF → {(院系所, 专业, 学习方式): [总数, 调剂数]}"""
    agg = collections.Counter()
    tj = collections.Counter()
    n = 0
    for pno, t in parse_pdf_tables(os.path.join(RAW, '全校拟录取名单2026_不含推免.pdf')):
        for r in t:
            if len(r) < 10:
                continue
            m = CAND_RE2.search(r[1] or '')
            if not m:
                continue
            n += 1
            key = (re.sub(r'\s+', '', r[2] or ''), re.sub(r'\s+', '', r[3] or ''),
                   re.sub(r'\s+', '', r[8] or ''))
            agg[key] += 1
            if is_tiaoji(m.group(1), CODE):
                tj[key] += 1
    assert n == 4054, f'拟录取名单行数异常 {n}'
    return agg, tj


def main():
    problems = ['马克思主义学院复试名单为扫描件无文本层，未采集',
                '艺术学院复试名单为rar压缩包且环境无unrar，未采集',
                '管理学院(会计学系125300会计/125700审计、学硕120201会计学等)、财务管理与会计研究院、'
                '经济学院等院系复试名单附件已过公示期撤下(HTTP 410/404)，复试端仅覆盖6个单位']
    # 1) 复试端
    fushi_rows = []
    for fn, college in FUSHI_FILES:
        p = os.path.join(RAW, fn)
        rows = parse_fushi_xlsx(p, college) if fn.endswith('xlsx') else parse_fushi_pdf(p, college)
        mj = collections.Counter((r['code'], r['major'], r['direction']) for r in rows)
        print(f'{college} [{fn[:20]}]: {len(rows)}行', dict(mj))
        fushi_rows.extend(rows)
    # 2) 录取端
    admit, admit_tj = load_admit()
    # 3) 配对（院系所+专业+学习方式 精确匹配）
    groups = collections.Counter()
    for r in fushi_rows:
        groups[(r['college'], r['code'], r['major'], r['direction'])] += 1
    agg = {}
    for (college, code, major, direction), tf in sorted(groups.items()):
        a1v = atj = 0
        matched = False
        for (c2, m2, d2), tot in admit.items():
            if c2 == college and d2 == direction and (m2 == major):
                a1v += tot - admit_tj[(c2, m2, d2)]
                atj += admit_tj[(c2, m2, d2)]
                matched = True
        if not matched:
            problems.append(f'复试组无录取端匹配: {college} {code} {major} {direction} 复试{tf}')
            continue
        if a1v == 0:
            problems.append(f'一志愿录取为0: {college} {major} 复试{tf}/调剂{atj}')
            continue
        if a1v > tf:
            problems.append(f'录取>复试(失真,不产出): {college} {major} 复试{tf}/一志愿录取{a1v}')
            continue
        agg[(college, code, major, direction)] = dict(
            fushi=tf, luqu=a1v + atj, luqu_tiaoji=atj, luqu_unknown_id=0)
    print('产出组数', len(agg))
    for k, a in sorted(agg.items()):
        print(f"  {k[0]}|{k[1]}|{k[2]}|{k[3]} 复试{a['fushi']} 拟录取{a['luqu']}(调剂{a['luqu_tiaoji']}) "
              f"ratio={a['fushi']/(a['luqu']-a['luqu_tiaoji']):.2f}")
    scope = ('复试端=院系一志愿复试名单(聚创考研汇总页收录的官方附件,2026-03公示,现原站多已撤下);'
             '录取端=厦门大学2026年拟录取硕士研究生名单(不含推免)全校PDF(52页4054人,'
             'zs.xmu.edu.cn 2026-05-08公示,公示期后撤下,经高考直通车转存官方文件镜像获取);'
             '统考录取=拟录取中考生编号前5位=10384者,其余记调剂剔除;'
             '推免生不在该名单内;复试端仅覆盖6个院系单位(其余院系公示件已撤下)。')
    source_meta = dict(
        site='厦门大学招生网/院系网站',
        label='厦门大学2026年拟录取硕士研究生名单(不含推免)+各院系一志愿复试名单',
        article_url='https://app.gaokaozhitongche.com/newsguide/h/oG7k1pkG',
        title='厦门大学2026年拟录取硕士研究生(不含推荐免试考生)名单公示(原zs.xmu.edu.cn 2026-05-08)',
        file='复录比管线/原始件/厦门大学/全校拟录取名单2026_不含推免.pdf')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, MIG_NO, scope_extra=scope)
    print('migration:', path, n, 'rows')
    out_json(SCHOOL, {'problems': problems,
                      'agg': {str(k): v for k, v in agg.items()},
                      'fushi_total': sum(a['fushi'] for a in agg.values()),
                      'luqu_total': sum(a['luqu'] for a in agg.values())})
    log_source(SCHOOL, [
        '厦门大学2026年拟录取硕士研究生名单(不含推免).pdf | 原 zs.xmu.edu.cn 2026-05-08公示(公示期5/8-5/14,已撤下) | 镜像 https://app.gaokaozhitongche.com/newsguide/h/oG7k1pkG 附件 https://img.gaokaozhitongche.com/uploads/file/2026/0508/1778232829128125.pdf | 52页4054人',
        '复试名单来源汇总页(聚创考研整理官方链接) https://m.juyingonline.com/news/357818.html | 院系附件现多数410',
        '存活复试名单: 中文系xlsx(0501各专业)/台湾研究院xlsx/戏剧影视系pdf×2/数字媒体技术系pdf×2',
        '撤下记problems: 管理学院(会计学系会计125300/审计125700等)、财务管理与会计研究院、经济学院、法学院、教育研究院等',
    ])
    for p in problems:
        print('PROBLEM:', p)


if __name__ == '__main__':
    main()
