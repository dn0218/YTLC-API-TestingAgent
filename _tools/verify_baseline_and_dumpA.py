# -*- coding: utf-8 -*-
"""Verify baselines restored + print compact Phase A evidence."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kit import api as kit_api

kit_api.BASE_URL = "http://10.26.128.14:9097/api/transferRest"

for m in ("011480007902", "011480004222"):
    r = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": "4",
        "msisdn": m, "autoType": "1"})
    info = ((r.json().get("result") or {}).get("autoReloadInfo"))
    print("[baseline]", m, json.dumps(info, ensure_ascii=False))

ev = json.load(open(os.path.join(ROOT, 'v27_retest_7193', 'evidence_scn.json'), encoding='utf-8'))
for rnd in ev['rounds']:
    print('\n==', rnd['round'], rnd['design'], '->', rnd['verdict'])
    for i, rq in enumerate(rnd['requests'], 1):
        res = ((rq.get('response') or {}).get('result') or {})
        print('  req%d http=%s code=%s msg=%s elapsed=%sms' % (
            i, rq.get('http_status'), res.get('resultCode'),
            str(res.get('resultMsg'))[:55], rq.get('elapsed_ms')))
        print('    payload:', json.dumps(rq.get('payload'), ensure_ascii=False))
        print('    response:', json.dumps(rq.get('response'), ensure_ascii=False)[:260])
    fi = rnd.get('final_info') or {}
    print('  final:', json.dumps(fi, ensure_ascii=False))
