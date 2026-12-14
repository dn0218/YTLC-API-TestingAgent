# -*- coding: utf-8 -*-
"""Probe N-with-details variants on TRUNK (report style) + empty list variant.

Variants:
  V1: N + [{"autoReloadType":"1","reloadAmount":"10","lowBalanceThreshold":"10"}]  (report-style selective disable)
  V2: N + [{"autoReloadType":"2"}]  (selective disable of currently-active type2)
  V3: N + []  (empty list)
  V4: N + [{"autoReloadType":"1"}]  (minimal detail, type1 not active)
After each: query state. Restore Y type2 day=28 amount=10 at the end.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kit import api as kit_api
from common.runner import call_api

kit_api.BASE_URL = "http://10.26.128.14:9097/api/transferRest"
M = "011480007902"


def q():
    r = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": "4",
        "msisdn": M, "autoType": "1"})
    b = r.json()
    res = b.get("result") or {}
    return res.get("autoReloadInfo")


def step(tag, payload):
    rec = call_api("setAutoReload", payload)
    body = rec.get("body") or {}
    res = body.get("result") or {}
    print("[%s] http=%s res_code=%s code=%s msg=%s" % (
        tag, rec.get("http_status"), body.get("res_code"),
        res.get("resultCode"), str(res.get("resultMsg"))[:70]))
    return res


print("[baseline]", json.dumps(q(), ensure_ascii=False))
step("V1-N+type1detail", {"msisdn": M, "enableFlag": "N",
                          "autoReloadDetailDtoList": [
                              {"autoReloadType": "1", "reloadAmount": "10",
                               "lowBalanceThreshold": "10"}]})
print("  -> state:", json.dumps(q(), ensure_ascii=False))
step("V2-N+type2detail", {"msisdn": M, "enableFlag": "N",
                          "autoReloadDetailDtoList": [{"autoReloadType": "2"}]})
print("  -> state:", json.dumps(q(), ensure_ascii=False))
step("V3-N+emptylist", {"msisdn": M, "enableFlag": "N",
                        "autoReloadDetailDtoList": []})
print("  -> state:", json.dumps(q(), ensure_ascii=False))
step("V4-restore-Y-type2", {"msisdn": M, "enableFlag": "Y",
                            "autoReloadDetailDtoList": [
                                {"autoReloadType": "2", "reloadAmount": "10",
                                 "reloadDayofMonth": "28"}]})
print("  -> state:", json.dumps(q(), ensure_ascii=False))
