import os, sys
sys.stdout.reconfigure(encoding='utf-8')

for f in ['INDEX.md', 'shared_brain.md']:
    print('=' * 25, f, '=' * 25)
    try:
        data = open(f, 'rb').read()
        # detect encoding
        if data.startswith(b'\xff\xfe') or data.startswith(b'\xfe\xff'):
            print(data.decode('utf-16'))
        else:
            try:
                print(data.decode('utf-8'))
            except UnicodeDecodeError:
                print('[not utf-8, decoding as gbk]')
                print(data.decode('gbk', errors='replace'))
    except Exception as e:
        print('ERR', e)

print('--- tools dirs ---')
for d in ['tools', 'tools/runbooks', '_tools', '_tools/runbooks', '_tools/archive', 'v26_postrollback']:
    if os.path.isdir(d):
        print(d, '->', sorted(os.listdir(d))[:40])
    else:
        print(d, 'NOT EXIST')
