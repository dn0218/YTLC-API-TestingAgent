import re, sys
sys.stdout.reconfigure(encoding='utf-8')

def read(p):
    d = open(p, 'rb').read()
    try:
        return d.decode('utf-8')
    except UnicodeDecodeError:
        return d.decode('gbk', errors='replace')

# search brain + report for alt customer custCode
for path in ['shared_brain.md', 'v26_postrollback/TC-01_report.md', 'v26_postrollback/TC-02_report.md']:
    try:
        t = read(path)
    except Exception as e:
        print(path, 'ERR', e)
        continue
    print('=' * 20, path, '=' * 20)
    blocks = re.split(r'\n(?=#{2,4} )', t)
    hit = False
    for b in blocks:
        if re.search(r'alt|备|1221002|2064|quota|配额', b, re.I):
            print(b[:1800])
            print('-' * 50)
            hit = True
    if not hit:
        print('(no alt/quota blocks; tail:)')
        print(t[-1200:])
