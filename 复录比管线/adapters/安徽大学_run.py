# -*- coding: utf-8 -*-
"""安徽大学(10357) 2026 复录比推算（v2 修正版 → migration 0261）

【届次鉴定血泪记录】
原始件中上一 agent 下载的 一志愿复试名单.pdf(编号10357 4xxx) 与
拟录取名单A/B.pdf(10357 9xxx,含030501/085204等旧目录代码) 与2026届官方文件
(士兵专项名单/商学院复试排序, 编号1035762xxx) 交叉比对重合度=0，
确证为旧年份文件，全部弃用(skip)。

2026届真实数据源：
- 复试端 = 复试笔试考场安排2026.xlsx（2026-03-29公示,调剂公告04-05发布,
  故全部为10357一志愿；5057人；含士兵计划25/26人）。
  源: graschool.ahu.edu.cn/_upload/article/files/c8/bc/.../1c35fee7-....xlsx
- 拟录取端 = 复试成绩总表.pdf（=2026拟录取名单含编号完整版,4852人,
  与官方公示名单总数4852一致, sme-gov转载版#1苏明远/#2李玥宣(调剂)均在列;
  含调剂564人按编号前5位剔除）。
  注: 拟录取名单公示页(2026/0424/c9539a390363)附件因WAF 412不可得,
  总表为校内同源文件(上一agent遗留), 已多锚点验证为2026届。

质量红线处理：艺术学院135700/135600/135200、创新发展研究院035200等
复试无专业课笔试(考场表无记录)或覆盖不全导致 录取>复试 的组 → 不出行,记problems。
"""
import sys, os, re, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pipeline import (parse_xlsx_rows, pdf_text_lines, aggregate, verify,
                      emit_migration, out_json, log_source)

SCHOOL = '安徽大学'
CODE = '10357'
MIG_NO = 261   # 0260 为基于旧年文件的废弃版本，本号为修正迁移
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, '原始件', SCHOOL)
CAND = re.compile(r'^(1\d{14})\s*(.*)$')
URL_FS = 'https://graschool.ahu.edu.cn/_upload/article/files/c8/bc/53e5ddd744c0b54c9ca1003fbe7e/1c35fee7-bb49-4360-aac4-50acfd0f9847.xlsx'
URL_LQ = 'https://graschool.ahu.edu.cn/2026/0424/c9539a390363/page.htm'


def parse_fushi():
    rows = parse_xlsx_rows(os.path.join(RAW, '复试笔试考场安排2026.xlsx'))
    out = []
    for r in rows[1:]:
        if len(r) > 4 and re.fullmatch(r'1\d{14}', r[3] or ''):
            out.append({'college': r[0].strip(), 'code': r[1].strip(),
                        'major': r[2].strip(), 'direction': '',
                        'cand': r[3], 'kind': '复试', 'note': ''})
    print('复试端(考场安排):', len(out))
    return out


def parse_luqu():
    ls = [l for _, l in pdf_text_lines(os.path.join(RAW, '复试成绩总表.pdf'))]
    idx = [i for i, l in enumerate(ls) if CAND.match(l)]
    CODE_RE = re.compile(r'\d{6}|\d{4,5}Z\d{1,2}', re.I)
    out, bad = [], []
    for k, i in enumerate(idx):
        end = idx[k + 1] if k + 1 < len(idx) else len(ls)
        seg = ls[i + 1:end]
        m = CAND.match(ls[i])
        cand, tail = m.group(1), m.group(2)
        # 学院代码(3位)有时合并进编号行尾
        inline_cc = re.search(r'(\d{3})$', tail)
        if seg and re.fullmatch(r'\d{3}', seg[0] or ''):
            rest = seg[1:]
        elif inline_cc:
            rest = seg
        else:
            bad.append(ls[i])
            continue
        if not rest:
            bad.append(ls[i])
            continue
        # 模式C: 学院名+专业代码粘连在同一字段
        mm = re.match(r'^([\u4e00-\u9fff（）()·]+?)(\d{6}|\d{4,5}Z\d{1,2})$',
                      rest[0], re.I)
        if mm:
            college, code = mm.group(1), mm.group(2)
            major = rest[1] if len(rest) > 1 else ''
        elif len(rest) >= 2 and CODE_RE.fullmatch(rest[1] or ''):
            college, code = rest[0], rest[1]
            major = rest[2] if len(rest) > 2 else ''
        elif len(rest) >= 3 and CODE_RE.fullmatch(rest[2] or '') \
                and re.fullmatch(r'[\u4e00-\u9fff（）()·]+', rest[0] or '') \
                and re.fullmatch(r'[\u4e00-\u9fff（）()·]+', rest[1] or ''):
            # 学院名跨两行拆分
            college, code = rest[0] + rest[1], rest[2]
            major = rest[3] if len(rest) > 3 else ''
        else:
            bad.append(ls[i])
            continue
        if not re.search(r'[\u4e00-\u9fff]', college):
            bad.append(ls[i])
            continue
        out.append({'college': college.strip(), 'code': code.strip(),
                    'major': major.strip(), 'direction': '',
                    'cand': cand, 'kind': '拟录取', 'note': ''})
    print('拟录取端(总表):', len(out), '坏行:', len(bad))
    for b in bad[:5]:
        print('  坏行样例:', b)
    return out


def main():
    fs, lq = parse_fushi(), parse_luqu()
    rows = fs + lq
    agg = aggregate(rows, CODE)
    problems, rep = verify(agg, SCHOOL)

    # 质量红线：复试 < 统考录取 的组剔除（emit_migration 只挡 fushi=0，这里补挡）
    dropped = []
    for k in list(agg):
        a = agg[k]
        tongkao = a['luqu'] - a['luqu_tiaoji']
        if 0 < a['fushi'] < tongkao:
            dropped.append((k, a['fushi'], a['luqu'], tongkao))
            del agg[k]
    for k, f, l, t in dropped:
        problems.append(f'复试({f})<统考录取({t})，组剔除: {k}'
                        '（该类复试无专业课笔试/考场表未覆盖，复试端不全）')
    problems.append('复试端=复试笔试考场安排(一志愿,含少量未报到者;'
                    '艺术学院135200/135600/135700等无笔试专业复试人数缺、相关组已剔除)；'
                    '原一志愿复试名单公示页附件因WAF 412不可得')
    problems.append('原始件中 一志愿复试名单.pdf/拟录取名单A.pdf/拟录取名单B.pdf '
                    '经交叉验证为旧年份文件(与2026届编号0重合)，已弃用')
    problems.append('migration 0260 系基于旧年文件的错误版本，废弃勿用，以 0261 为准')

    meta = {'site': 'graschool.ahu.edu.cn',
            'label': '安徽大学2026年复试笔试考场安排+拟录取名单公示(复试成绩总表)',
            'article_url': URL_LQ,
            'title': '安徽大学2026年硕士研究生拟录取名单公示',
            'file': '原始件/安徽大学/复试笔试考场安排2026.xlsx;原始件/安徽大学/复试成绩总表.pdf'}
    scope_extra = ('复试端=全校一志愿复试笔试考场安排(2026-03-29,调剂前发布故无一志愿外考生,'
                   '含士兵/少骨等专项,未剔除未报到者)；'
                   '拟录取端=全校拟录取4852人(不含推免;含调剂564人已按编号前5位剔除)；'
                   '全日制/非全日制合并统计；无笔试专业(艺术学院等)复试端缺失组已剔除；'
                   f'复试端源文件: {URL_FS}')
    path, n = emit_migration(SCHOOL, CODE, agg, meta, MIG_NO, scope_extra)
    out_json(SCHOOL, {'agg': {str(k): v for k, v in agg.items()},
                      'problems': problems, 'report': rep,
                      'dropped': dropped}, '聚合.json')
    log_source(SCHOOL, [
        '【2026届真实源】复试笔试考场安排(2026-03-29): ' + URL_FS,
        '【2026届真实源】拟录取名单公示(2026-04-24): ' + URL_LQ + ' (附件WAF412不可得; 复试成绩总表.pdf为其含编号同源版,4852人与官方名单总数一致)',
        '士兵专项复试名单: https://graschool.ahu.edu.cn/_upload/article/files/02/28/ff1b3bf44958b6dd4c3e6bd7b789/ed317a2c-493d-4d73-b813-e5185efaeb42.pdf',
        '【弃用-旧年份】一志愿复试名单.pdf(103574xxx,疑2024届)/拟录取名单A.pdf(1035792xxx,疑2019届,含030501/085204旧代码)/拟录取名单B.pdf —— 与2026届官方编号交叉比对重合度为0',
    ])
    print('\n'.join(rep))
    print(f'剔除组数: {len(dropped)}')
    print('problems:'); [print(' -', p) for p in problems]
    print('migration:', path, '行数:', n)


if __name__ == '__main__':
    main()
