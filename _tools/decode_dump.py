# -*- coding: utf-8 -*-
"""Decode possibly UTF-16/GBK files to UTF-8 text files for reading."""
import sys, os

def decode_any(path):
    data = open(path, 'rb').read()
    if data.startswith(b'\xff\xfe') or data.startswith(b'\xfe\xff'):
        return data.decode('utf-16')
    for enc in ('utf-8', 'gbk', 'latin-1'):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode('utf-8', errors='replace')

if __name__ == '__main__':
    src = sys.argv[1]
    dst = sys.argv[2]
    text = decode_any(src)
    with open(dst, 'w', encoding='utf-8') as f:
        f.write(text)
    print('WROTE', dst, os.path.getsize(dst))
