# -*- coding: utf-8 -*-
"""Dump ARL-E group cases + history.py format reference."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

d = json.load(open(os.path.join(ROOT, 'apis/setAutoReload/test_cases.json'), encoding='utf-8'))
lines = []
for c in d['cases']:
    if c['case_id'].startswith('ARL-E'):
        lines.append(json.dumps(c, ensure_ascii=False, indent=1))

hist = open(os.path.join(ROOT, 'common/history.py'), encoding='utf-8').read()
lines.append('===== common/history.py =====')
lines.append(hist)

out = os.path.join(ROOT, '_tools', '_tcE_dump.txt')
open(out, 'w', encoding='utf-8').write('\n'.join(lines))
print('ok ->', out)
