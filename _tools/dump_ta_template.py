# -*- coding: utf-8 -*-
"""Dump TA_template.docx structure (paragraphs + tables with styles)."""
import docx
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, 'TA_template.docx')

d = docx.Document(SRC)
lines = []
for p in d.paragraphs:
    t = p.text.strip()
    if t:
        lines.append('[P][%s] %s' % (p.style.name, t))
for ti, tbl in enumerate(d.tables):
    lines.append('[T%d][TABLE] rows=%d cols=%d' % (ti, len(tbl.rows), len(tbl.columns)))
    for ri, row in enumerate(tbl.rows):
        cells = [c.text.strip().replace('\n', ' / ') for c in row.cells]
        lines.append('[T%d.R%d][ROW] %s' % (ti, ri, ' | '.join(cells)))

out = os.path.join(ROOT, '_tools', '_ta_template_dump.txt')
open(out, 'w', encoding='utf-8').write('\n'.join(lines))
print('paras=%d tables=%d -> %s' % (len(d.paragraphs), len(d.tables), out))
