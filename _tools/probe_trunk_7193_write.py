# -*- coding: utf-8 -*-
"""Sequential N -> Y write probe on YTLC-TRUNK (report main path reproduction).

011480007902: N (disable) -> query -> Y (enable type1, report-style) -> query
Side-effect note: restores state to Y at the end (baseline was Y type2 day=28).
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kit import api as kit_api
from common.runner import call_api, ok

kit_api.BASE_URL = "http://10.26.128.14:9097/api/transferRest"
M = "011480007902"
log = []


def q(m):
    r = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": "4",
        "msisdn": m, "autoType": "1"})
    try:
        b = r.json().get("result", {})
    except Exception:
        b = {"_raw": r.text[:300]}
    return b.get("autoReloadInfo")


def step(tag, payload):
    rec = call_api("setAutoReload", payload)
    body = rec.get("body") or {}
    line = "[step %s] http=%s code=%s msg=%s elapsed=%sms" % (
        tag, rec.get("http_status"), body.get("resultCode"),
        str(body.get("resultMsg"))[:50], rec.get("elapsed_ms"))
    print(line)
    log.append(line)
    return rec


# step 0: baseline
print("[baseline]", json.dumps(q(M), ensure_ascii=False))

# step 1: N (bare disable, like report)
r1 = step("N-bare", {"msisdn": M, "enableFlag": "N"})
print("[after N]", json.dumps(q(M), ensure_ascii=False))

# step 2: Y immediately (report-style type1 detail)
r2 = step("Y-type1", {"msisdn": M, "enableFlag": "Y",
                      "autoReloadDetailDtoList": [
                          {"autoReloadType": "1", "reloadAmount": "10",
                           "lowBalanceThreshold": "10"}]})
print("[after Y]", json.dumps(q(M), ensure_ascii=False))

# restore original-ish state: Y type2 day=28 amount=10
r3 = step("Y-type2-restore", {"msisdn": M, "enableFlag": "Y",
                              "autoReloadDetailDtoList": [
                                  {"autoReloadType": "2", "reloadAmount": "10",
                                   "reloadDayofMonth": "28"}]})
print("[after restore]", json.dumps(q(M), ensure_ascii=False))
