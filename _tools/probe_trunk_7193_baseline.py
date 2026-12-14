# -*- coding: utf-8 -*-
"""Probe YTLC-TRUNK (10.26.128.14:9097) connectivity + baseline state of test MSISDNs."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kit import api as kit_api

# --- retarget to YTLC-TRUNK (user-provided env) ---
kit_api.BASE_URL = "http://10.26.128.14:9097/api/transferRest"
print("[probe] BASE_URL ->", kit_api.BASE_URL)
print("[probe] token head:", kit_api.get_token()[:16], "...")

MSISDNS = ["011480007902", "011480004222"]

# 1) queryAutoPaymentStatus with autoType=1 (auto reload) per OpenAPI
for m in MSISDNS:
    resp = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(),
        "channelId": kit_api.CHANNEL_YES_SHOP,
        "msisdn": m,
        "autoType": "1",
    })
    print("=" * 60)
    print("[query]", m, "autoType=1 -> HTTP", resp.status_code)
    print(resp.text[:1200])

# 2) also try autoType=RELOAD spelling used in scenario file (verify which is right)
resp = kit_api.get("queryAutoPaymentStatus", params={
    "requestId": kit_api.gen_request_id(),
    "channelId": kit_api.CHANNEL_YES_SHOP,
    "msisdn": MSISDNS[0],
    "autoType": "RELOAD",
})
print("=" * 60)
print("[query] 011480007902 autoType=RELOAD -> HTTP", resp.status_code)
print(resp.text[:800])
