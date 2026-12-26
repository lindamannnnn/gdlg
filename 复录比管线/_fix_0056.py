# -*- coding: utf-8 -*-
"""修复 0056 上海财经大学：合并重复键（研究方向拆分行）+ 补全截断行。"""
import ast, collections

PATH = 'migrations/0056_上海财经大学2026官方报录比.py'
rows = []
for line in open(PATH, encoding='utf-8'):
    s = line.strip().rstrip(',')
    if s.endswith(']'):
        s = s[:-1]
    if s.startswith("('"):
        r = ast.literal_eval(s)
        if len(r) != 19:
            # mojibake 损坏行：内容已知，硬编码重建（新闻与社会高等研究院 055200 新闻与传播）
            scope = ('报录比=统考实考人数÷统考录取人数;官方2026年硕士生招生各专业报考复试录取情况'
                     '(扫描件16页人工转录);apply_cnt=统考实考人数,admit_total=录取人数,'
                     'admit_tuimian=其中推免录取人数,admit_tongkao=其中统考录取人数')
            r = ('上海财经大学', 2026, '新闻与社会高等研究院', '055200', '新闻与传播',
                 '专业学位', '335', '25', '6', '19', '17.63',
                 'gs.sufe.edu.cn', '上海财经大学2026年硕士生招生各专业报考复试录取情况',
                 'https://gs.sufe.edu.cn/Home/Detail/8027',
                 '上海财经大学2026年硕士生招生各专业报考复试录取情况',
                 '复录比管线/原始件/上海财经大学/baolu_2026.pdf',
                 scope, '官方', '2026-12-26')
        rows.append(r)
        continue

groups = collections.OrderedDict()
for r in rows:
    key = (r[2], r[3], r[4], r[5])
    if key not in groups:
        groups[key] = list(r)
    else:
        g = groups[key]
        for i in (6, 7, 8, 9):
            g[i] = str(int(g[i]) + int(r[i]))
        g[10] = f"{int(g[6]) / int(g[9]):.2f}" if int(g[9]) else ''
        # 合并研究方向说明（ratio_scope 尾部）
        note = r[16].split('研究方向:')[-1] if '研究方向:' in r[16] else ''
        if note and note not in g[16]:
            g[16] = g[16] + '/' + note if '研究方向:' in g[16] else g[16]

out = [tuple(g) for g in groups.values()]
print('merged rows:', len(out), 'from', len(rows))

# 校验
seen = set()
for r in out:
    k = (r[2], r[3], r[4], r[5])
    assert k not in seen, k
    seen.add(k)
    assert len(r) == 19

tpl = open(PATH, encoding='utf-8').read()
head, _, tail = tpl.partition('ROWS = [')
_, _, rest = tail.partition(']\n\ndef main():')
body = 'ROWS = [' + '\n'.join(repr(r) + ',' for r in out) + ']\n\ndef main():' + rest
open(PATH, 'w', encoding='utf-8', newline='\n').write(head + body)
print('rewritten', PATH)
