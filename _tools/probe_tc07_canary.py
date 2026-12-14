# -*- coding: utf-8 -*-
"""One-shot diag (Agent-4 rerun round): canary + alt-offer Y-probe. Output -> _diag_canary.out"""
import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

out = []
d = send_request("GET", "querySubsInfo", params={
    "requestId": gen_request_id("CAN"), "channelId": "4",
    "msisdn": "01493766270"}).json()
r = d.get("result") or {}
out.append("[canary querySubsInfo] rc=%s | %s" % (r.get("resultCode"), extract_err(d)[:80]))

body = {"requestId": gen_request_id("TC07X"), "channelId": "34",
        "msisdn": "01493766270",
        "offerOrderDtoList": [{"offerCode": "5g adv RM1 1GB", "enableAutoRenew": "N"}],
        "eligibleCheck": "Y"}
y = send_request("POST", "purchaseAddon", json=body,
                 headers={"Accept-Language": "zh-CN"}).json()
yr = y.get("result") or {}
out.append("[Yprobe RM1 1GB] rc=%s | %s" % (yr.get("resultCode"), extract_err(y)[:80]))
out.append("price=%s" % (((yr.get("priceInfo") or {}).get("withBalance") or {}).get("totalPriceInclTax")))

with open(os.path.join(_ROOT, "_diag_canary.out"), "w", encoding="utf-8") as f:
    f.write("\n".join(out))
