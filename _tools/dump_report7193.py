# -*- coding: utf-8 -*-
import docx, os

SRC = r'C:\Users\User\.cptr\uploads\1e2e5483-bcbe-422b-b06b-30d1c8f42c61'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '_report7193_dump.txt')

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

with open(OUT, 'w', encoding='utf-8') as f:
    f.write('\n'.join(lines))
print('paras=%d tables=%d lines=%d -> %s' % (len(d.paragraphs), len(d.tables), len(lines), OUT))
