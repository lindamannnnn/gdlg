import subprocess, os, sys, time
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/..')
codes = "3957 1325 1223 1650 7094 7379 6026 7638 1967 7405 7383 9771 4057 3447 1321 2231 1762 0982 4272 3377 3243 2840 2370 4062 0210 3640 4708 8412 1854".split()
# 允许命令行覆盖单个: idx code
if len(sys.argv) == 3:
    codes[int(sys.argv[1])] = sys.argv[2]
urls = [l.strip() for l in open('tmp_dl/att_urls.txt', encoding='utf-8') if l.strip()]
idxs = [int(sys.argv[1])] if len(sys.argv) == 3 else range(len(urls))
fails = []
for i in idxs:
    u, code = urls[i], codes[i]
    ck = f'tmp_dl/caps/ck{i}.txt'
    out = f'tmp_dl/att{i}.pdf'
    sep = '&' if '?' in u else '?'
    r = subprocess.run(['curl', '-s', '-b', ck, '-o', out, '-w', '%{size_download}', f'{u}&codeValue={code}'], capture_output=True, text=True)
    magic = open(out, 'rb').read(5)
    ok = magic == b'%PDF-'
    print(i, r.stdout, 'OK' if ok else 'FAIL', u[-50:])
    if not ok:
        fails.append(i)
    time.sleep(0.2)
print('FAILS:', fails)
