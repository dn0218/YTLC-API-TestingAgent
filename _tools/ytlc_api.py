# -*- coding: utf-8 -*-
"""Shared HTTP runner for YTLC-BETA API tests."""
import json, sys, io, time, os
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

BASE_URL = 'http://10.26.128.7:9097/api/transferRest'
AUTH_LITERAL = '<revoked-openapi-example-token>'        # OpenAPI literal example (revoked, 401)
AUTH_TOKEN = os.environ.get('YTLC_TOKEN', '')          # {{token}} env var (never hardcoded)

CHANNEL_YES_SHOP = '4'    # YESS / YESSHOP  (DB confirmed)
CHANNEL_USSP = '24'       # USSP            (DB confirmed)
CHANNEL_MYYES = '2'       # MBSC / MOBILESELFCARE (semantic match)
CHANNEL_XPORTAL = '34'    # XPORTAL
DEALER = 'YesStore MyStore'

_SEQ = [0]

def rid():
    _SEQ[0] += 1
    return f'{int(time.time() * 1000)}{_SEQ[0]:03d}'

def call(api, body, auth=None, timeout=60):
    import requests
    if auth is None:
        auth = os.environ.get('YTLC_TOKEN') or AUTH_LITERAL
    url = f'{BASE_URL}/{api}'
    headers = {'Content-Type': 'application/json', 'Authorization': auth}
    t0 = time.time()
    try:
        r = requests.post(url, json=body, headers=headers, timeout=timeout)
    except Exception as e:
        print(f'[{api}] HTTP TRANSPORT ERROR: {str(e)[:200]}')
        return None
    dt = time.time() - t0
    print(f'[{api}] HTTP {r.status_code}  ({dt:.1f}s)')
    try:
        data = r.json()
    except Exception:
        print('  RAW(200):', r.text[:200])
        return None
    # compact print: truncate any long string value (esp. errorMsg) to 50 chars
    def trunc(o, limit=50):
        if isinstance(o, str):
            return o if len(o) <= limit else o[:limit] + f'...<{len(o)}ch>'
        if isinstance(o, dict):
            return {k: trunc(v, limit) for k, v in o.items()}
        if isinstance(o, list):
            return [trunc(v, limit) for v in o[:5]]
        return o
    print('  RESP:', json.dumps(trunc(data), ensure_ascii=False))
    return data
