# -*- coding: utf-8 -*-
import ast, glob, os

files = sorted(glob.glob('migrations/00[5-9]*.py'))
tot, bad = 0, []
for f in files:
    rows = []
    in_rows = False
    for line in open(f, encoding='utf-8'):
        s = line.strip()
        if s.startswith('ROWS'):
            in_rows = True
            continue
        if in_rows and s.startswith('def '):
            break
        if in_rows and s.startswith("('"):
            s = s.rstrip(',')
            if s.endswith(']'):
                s = s[:-1].rstrip(',')
            try:
                rows.append(ast.literal_eval(s))
            except Exception as e:
                bad.append((os.path.basename(f), s[:60], str(e)[:40]))
    nb = 0
    for r in rows:
        ratio = r[10]
        if ratio and not str(ratio).startswith('<'):
            try:
                if float(ratio) < 1.0 and r[17] == '官方名单推算':
                    nb += 1
                    bad.append((os.path.basename(f), r[2] + ' ' + r[4],
                                'ratio=' + str(ratio)))
            except Exception:
                pass
    tot += len(rows)
    print(os.path.basename(f)[:46], len(rows), 'ratio<1:', nb)
print('TOTAL rows:', tot, 'BAD:', len(bad))
for b in bad[:20]:
    print('BAD', b)
