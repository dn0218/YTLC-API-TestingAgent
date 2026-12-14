# -*- coding: utf-8 -*-
"""One-shot TC-10 retry (Agent-4 rerun round): reserved new msisdn 011303458860 already in place.
Output -> _diag_tc10_retry.out"""
import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

body = {"requestId": gen_request_id("RC2"), "channelId": "4", "operationType": "1",
        "msisdnInfoDtoList": [{"msisdn": "011308738770", "newMsisdn": "011303458860"}]}
r = send_request("POST", "changeMsisdn", json=body).json()
res = r.get("result") or {}
line = "rc=%s custOrderNo=%s | %s" % (res.get("resultCode"), res.get("custOrderNo"),
                                      extract_err(r)[:80])
with open(os.path.join(_ROOT, "_diag_tc10_retry.out"), "w", encoding="utf-8") as f:
    f.write(line)
