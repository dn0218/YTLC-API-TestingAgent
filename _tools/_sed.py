# -*- coding: utf-8 -*-
"""Print a line range of a text file: python _sed.py <file> <start> <end>"""
import io, sys

path = sys.argv[1]
start = int(sys.argv[2]) if len(sys.argv) > 2 else 1
end = int(sys.argv[3]) if len(sys.argv) > 3 else start + 200
lines = io.open(path, encoding='utf-8-sig').read().splitlines()
sel = lines[start - 1:end]
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
for i, ln in enumerate(sel, start):
    print('%4d| %s' % (i, ln))
print('[EOF shown up to line %d of %d]' % (end, len(lines)))
