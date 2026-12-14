# -*- coding: utf-8 -*-
"""Blast-radius probe: is queryEstimateETC itself healthy despite the list outage?"""
import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

MSISDN = "011748498010"
TARGETS = ["102631", "101475"]  # proven from archive: Infinite Ultra 178 / Ultra 128

for tgt in TARGETS:
    q = {"requestId": gen_request_id(), "channelId": "4", "msisdn": MSISDN,
         "collectionDate": "01-12-2026", "targetAgreementPlanCode": tgt}
    d = send_request("GET", "queryEstimateETC", params=q).json()
    r = d.get("result") or {}
    if str(r.get("resultCode")) == "0":
        print(f"ETC target={tgt}: OK estimatedETC={r.get('estimatedETC')} "
              f"net={r.get('netEstimatedETC')} discount={r.get('discountAmount')}")
    else:
        print(f"ETC target={tgt}: ERR rc={r.get('resultCode')} | {extract_err(d, 50)}")

# no-target variant (post-conversion ETC state per runbook)
q = {"requestId": gen_request_id(), "channelId": "4", "msisdn": MSISDN,
     "collectionDate": "01-12-2026"}
d = send_request("GET", "queryEstimateETC", params=q).json()
r = d.get("result") or {}
if str(r.get("resultCode")) == "0":
    print(f"ETC no-target: OK estimatedETC={r.get('estimatedETC')} net={r.get('netEstimatedETC')}")
else:
    print(f"ETC no-target: ERR rc={r.get('resultCode')} | {extract_err(d, 50)}")
