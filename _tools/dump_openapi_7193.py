# -*- coding: utf-8 -*-
"""Dump setAutoReload / queryAutoPaymentStatus / queryReloadList from OpenAPI."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(os.path.join(ROOT, 'Default module.openapi.json'), encoding='utf-8'))
out = []
for p in ['/setAutoReload', '/queryAutoPaymentStatus', '/queryReloadList']:
    node = (d.get('paths') or {}).get(p)
    out.append('##### PATH %s' % p)
    out.append(json.dumps(node, ensure_ascii=False, indent=1)[:4000])
    out.append('')
dst = os.path.join(ROOT, '_tools', '_openapi_7193.txt')
with open(dst, 'w', encoding='utf-8') as f:
    f.write('\n'.join(out))
print('written ->', dst)
