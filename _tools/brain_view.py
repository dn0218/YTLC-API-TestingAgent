# -*- coding: utf-8 -*-
"""Print line range from a text file: python brain_view.py <file> <start> <end>"""
import sys

path, a, b = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
lines = open(path, encoding='utf-8').read().splitlines()
for i in range(a, min(b, len(lines))):
    print(f"{i}\t{lines[i]}")
