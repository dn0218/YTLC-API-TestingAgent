# -*- coding: utf-8 -*-
"""Verify generated report: headings + table spot checks."""
import docx
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '[任务单7193]并发场景复测报告.docx')

d = docx.Document(SRC)
print('tables:', len(d.tables), 'paras:', len(d.paragraphs))
print('--- headings ---')
for p in d.paragraphs:
    if p.style.name.startswith('Heading') and p.text.strip():
        print('[%s] %s' % (p.style.name, p.text.strip()[:90]))
print('--- T0 change history rows ---')
for r in d.tables[0].rows:
    print(' | '.join(c.text.strip()[:60] for c in r.cells))
print('--- 2.1 table key rows ---')
t = d.tables[3]
for ri in (0, 1, 4, 6, 8, 10):
    print('R%d: %s' % (ri, t.rows[ri].cells[0].text.strip()[:200].replace('\n', ' || ')))
print('--- 2.5 table steps tail ---')
t = d.tables[7]
txt = t.rows[6].cells[0].text
for ln in txt.split('\n'):
    if 'interval=' in ln or 'CONCLUSION' in ln or 'VERDICT' in ln:
        print(' ', ln[:150])
print('--- 2.5 result head ---')
print(t.rows[8].cells[0].text[:300].replace('\n', ' || '))
sz = os.path.getsize(SRC)
print('file size: %.1f KB' % (sz / 1024))
