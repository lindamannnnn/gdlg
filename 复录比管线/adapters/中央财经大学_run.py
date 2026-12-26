# -*- coding: utf-8 -*-
"""中央财经大学 2026 复录比推算（定制适配器）
来源: gs.cufe.edu.cn/info/1028/6885.htm 附件PDF组
  - 全日制拟录取结果公示.pdf(主名单,含录取状态=拟录取/未拟录取 → 双端齐)
  - 全日制一志愿拟录取递补结果公示.pdf + 第二次递补.pdf(追加录取)
口径: 复录比=复试人数÷统考录取；复试=主名单全部行(一志愿),录取=拟录取+递补;
      考生编号前5位≠10034 记调剂剔除(主名单为一志愿名单,预期无)。
"""
import sys, os, re, collections
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (fetch, save_raw, parse_pdf_tables, log_source,
                      emit_migration, out_json, next_mig_no)

SCHOOL = '中央财经大学'
CODE = '10034'
PAGE = 'https://gs.cufe.edu.cn/info/1028/6885.htm'
DL = ('https://gs.cufe.edu.cn/system/_content/download.jsp?'
      'urltype=news.DownloadAttachUrl&owner=2130149070&wbfileid=')
MAIN = DL + '079084B8C41ED93916551E9DB80049DE'          # 全日制拟录取结果公示
BU1 = DL + '65315493467C5CB91F4CABE06FBD7F8F'           # 递补
BU2 = DL + 'DDAC704F97B1DF6CDD9854872629CF7C'           # 第二次递补

CAND_RE = re.compile(r'\b(\d{15})\b')
RAW = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   '原始件', SCHOOL)


def load_pdf(url, name):
    p = os.path.join(RAW, name)
    if not os.path.exists(p):
        c = fetch(url)
        assert c[:4] == b'%PDF', c[:40]
        save_raw(SCHOOL, name, c)
    return p


def rows_from_pdf(path):
    """提取 (cand, college, major, status)；返回 list[dict]
    parse_pdf_tables 返回 [(page_no, rows)]，rows 内每行为单元格列表。"""
    out = []
    for tb in parse_pdf_tables(path):
        if isinstance(tb, (list, tuple)) and len(tb) == 2 and isinstance(tb[1], list):
            rows = tb[1]
        else:
            rows = tb
        for row in rows:
            if not row or not isinstance(row, (list, tuple)):
                continue
            cells = [str(c or '').replace('\n', '') for c in row]
            m = CAND_RE.search(' '.join(cells))
            if not m:
                continue
            cand = m.group(1)
            # 定位列：考生编号/姓名/学院/专业/.../总成绩/录取状态
            ci = next((i for i, c in enumerate(cells) if cand in c), None)
            status = ''
            for c in reversed(cells):
                if '未' in c and '拟录取' in c:
                    status = '未拟录取'
                    break
                if c == '拟录取':
                    status = '拟录取'
                    break
            college = cells[ci + 2] if ci is not None and len(cells) > ci + 3 else ''
            major = cells[ci + 3] if ci is not None and len(cells) > ci + 3 else ''
            out.append(dict(cand=cand, college=re.sub(r'\s+', '', college),
                            major=re.sub(r'\s+', '', major), status=status))
    return out


def main():
    os.makedirs(RAW, exist_ok=True)
    main_rows = rows_from_pdf(load_pdf(MAIN, 'admit_full_079084.pdf'))
    bu_rows = []
    for u, n in ((BU1, 'admit_bu1_653154.pdf'), (BU2, 'admit_bu2_DDAC70.pdf')):
        try:
            bu_rows += rows_from_pdf(load_pdf(u, n))
        except Exception as e:
            print('递补件失败', n, e)
    print('主名单行数', len(main_rows), '递补行数', len(bu_rows))

    fushi = collections.Counter()       # (college, major)
    admit = collections.Counter()
    tiaoji = 0
    no_status = 0
    for r in main_rows:
        key = (r['college'], r['major'])
        if not r['cand'].startswith(CODE):
            tiaoji += 1
            continue
        fushi[key] += 1
        if r['status'] == '拟录取':
            admit[key] += 1
        elif r['status'] != '未拟录取':
            no_status += 1
    for r in bu_rows:
        key = (r['college'], r['major'])
        if r['cand'].startswith(CODE):
            admit[key] += 1

    rows = []
    stats = {'复试': 0, '拟录取': 0, '统考录取': 0, '调剂': tiaoji}
    problems = []
    for key, tf in sorted(fushi.items()):
        al = admit.get(key, 0)
        if al > tf:
            problems.append(f'录取>复试 {key} 复试{tf}/录取{al}')
        stats['复试'] += tf
        stats['统考录取'] += al
        rows.append(dict(college=key[0], major=key[1], fushi=tf,
                         admit_1v=al, tiaoji=0))
    stats['拟录取'] = stats['统考录取']
    bad_status = no_status
    print('组数', len(rows), '状态缺失行', bad_status)
    print('复试', stats['复试'], '录取', stats['统考录取'], '调剂', tiaoji)

    scope = (f'复录比=复试人数÷统考录取。复试端=全日制拟录取结果公示.pdf全部行'
             f'(含拟录取/未拟录取状态列,共{len(main_rows)}行);'
             f'录取端=拟录取+两次递补({len(bu_rows)}行);'
             f'考生编号前5位=10034记一志愿(调剂{tiaoji}行剔除,状态缺失{bad_status}行按未录取计);'
             f'专业代码未公示,仅学院+专业名。')
    agg = {}
    for r in rows:
        if r['admit_1v'] == 0 or r['admit_1v'] > r['fushi']:
            if r['admit_1v'] > r['fushi']:
                problems.append(f"剔除失真 {r['college']} {r['major']}")
            continue
        agg[(r['college'], '', r['major'], '')] = dict(
            fushi=r['fushi'], luqu=r['admit_1v'], luqu_tiaoji=0,
            luqu_unknown_id=0)
    source_meta = dict(site='gs.cufe.edu.cn',
                       label='中央财经大学2026年硕士研究生招生考试拟录取结果公示(含递补)',
                       article_url=PAGE,
                       title='关于2026年硕士研究生招生考试拟录取结果公示的通知',
                       file='admit_full_079084.pdf')
    path, n = emit_migration(SCHOOL, CODE, agg, source_meta, next_mig_no(),
                             scope_extra=scope)
    print('migration:', path, n, 'rows')
    log_source(SCHOOL, [
        f'{PAGE} | 拟录取结果公示通知页 | 含15个PDF附件',
        f'{MAIN} | 全日制拟录取结果公示.pdf | 双端主名单{len(main_rows)}行',
        f'{BU1} | 递补.pdf | {len(bu_rows)}行(含第二次递补)'])
    out_json(SCHOOL, dict(stats=stats, rows=rows, problems=problems))
    print('PROBLEMS:', problems)


if __name__ == '__main__':
    main()
