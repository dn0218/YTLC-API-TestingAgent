# -*- coding: utf-8 -*-
"""Extract per-trial codes/final from evidence_sweep.json and reclassify verdicts:
  DEFECT_LOST_UPDATE: final enabled=N  (user enable intent lost)
  REJECT_CHANGE_1012: final enabled=Y, amount!=30 (change rejected as 'already enabled')
  PASS: final enabled=Y and amount=30
"""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ev = json.load(open(os.path.join(ROOT, 'v27_retest_7193', 'evidence_sweep.json'), encoding='utf-8'))

rows = []
for t in ev['trials']:
    codes = t['codes']
    fin = t['final_info'] or {}
    en = fin.get('autoReloadEnabled')
    lst = fin.get('autoReloadDetailDtoList') or []
    amt = (lst or [{}])[0].get('reloadAmount')
    msgs = []
    for r in t['requests']:
        res = ((r.get('response') or {}).get('result') or {})
        msgs.append("%s@%sms" % (res.get('resultCode'), r.get('dispatch_ms')))
    if en == 'N':
        cls = 'DEFECT_LOST_UPDATE'
    elif en == 'Y' and amt == '30':
        cls = 'PASS'
    else:
        cls = 'REJECT_CHANGE_1012 (enabled=%s amt=%s)' % (en, amt)
    print('interval=%5dms gaps=%s codes=%s final=%s/%s -> %s' % (
        t['interval_ms'], t['gaps'], codes, en, amt, cls))
    print('   dispatch/code map:', ' '.join(msgs))
    rows.append((t['interval_ms'], en, amt, cls))

print()
print('sum:',
      'lost_update@', [r[0] for r in rows if r[3] == 'DEFECT_LOST_UPDATE'],
      '| pass@', [r[0] for r in rows if r[3] == 'PASS'])
