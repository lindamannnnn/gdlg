import subprocess, os, re, time
os.chdir(os.path.dirname(os.path.abspath(__file__)) + '/..')
urls = [l.strip() for l in open('tmp_dl/att_urls.txt', encoding='utf-8') if l.strip()]
os.makedirs('tmp_dl/caps', exist_ok=True)
for i, u in enumerate(urls):
    ck = f'tmp_dl/caps/ck{i}.txt'
    m = re.match(r'(https://[^/]+)', u)
    base = m.group(1)
    subprocess.run(['curl', '-s', '-c', ck, '-b', ck, '-o', 'tmp_dl/caps/dummy.html', u], check=True)
    time.sleep(0.3)
    r = subprocess.run(['curl', '-s', '-c', ck, '-b', ck, '-o', f'tmp_dl/caps/cap{i}.jpg', '-w', '%{http_code} %{size_download}', f'{base}/system/resource/js/filedownload/createimage.jsp?randnum={int(time.time()*1000)}'], capture_output=True, text=True)
    print(i, r.stdout, u)
    time.sleep(0.3)
