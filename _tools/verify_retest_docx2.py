# -*- coding: utf-8 -*-
"""Verify content rows (3/5/7/9/11) of each test table."""
import docx
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, '[任务单7193]并发场景复测报告.docx')

d = docx.Document(SRC)
names = ['2.1', '2.2', '2.3', '2.4', '2.5']
for k, t in zip(names, d.tables[3:]):
    print('=' * 30, k)
    pre = t.rows[3].cells[0].text
    exp = t.rows[5].cells[0].text
    steps = t.rows[7].cells[0].text
    res = t.rows[9].cells[0].text
    com = t.rows[11].cells[0].text
    print('PRE   (%d chars): %s...' % (len(pre), pre[:100].replace('\n', ' | ')))
    print('EXPECT(%d chars): %s' % (len(exp), exp[:120].replace('\n', ' | ')))
    print('STEPS (%d chars): %s...' % (len(steps), steps[:150].replace('\n', ' | ')))
    print('RESULT(%d chars): last300: %s' % (len(res), res[-300:].replace('\n', ' | ')))
    print('COMM  (%d chars): %s...' % (len(com), com[:150].replace('\n', ' | ')))
    # payload/response presence
    n_payload = steps.count('payload:')
    n_resp = res.count('response:')
    print('payloads in steps: %d, responses in result: %d' % (n_payload, n_resp))
