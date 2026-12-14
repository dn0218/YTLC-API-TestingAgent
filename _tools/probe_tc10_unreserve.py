# -*- coding: utf-8 -*-
"""Recycle reserved-but-unconsumed msisdn (Agent-4 rerun round): 011170200620 (prev round) + 011303458860 (this round).
Output -> _diag_unreserve.out"""
import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

lines = []
for m in ("011170200620", "011303458860"):
    body = {"requestId": gen_request_id("UR"), "channelId": "4", "msisdn": m}
    try:
        r = send_request("POST", "unreserveMsisdn", json=body).json()
        res = r.get("result") or {}
        lines.append("[unreserveMsisdn %s] rc=%s | %s" % (
            m, res.get("resultCode"), extract_err(r)[:80]))
    except Exception as e:
        lines.append("[unreserveMsisdn %s] EXC=%r" % (m, e))
with open(os.path.join(_ROOT, "_diag_unreserve.out"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))
