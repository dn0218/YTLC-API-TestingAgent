# -*- coding: utf-8 -*-
"""Round 3: measure async commit window + retry semantics probe.

S1: poll query every 1s x8 - did P1's type1 eventually materialize?
S2: Y + type2 day=15 (retry after event order completes) -> append or replace?
S3: poll - final detail list
S4: N + [] (proven full-disable) -> cleanup
S5: Y + type2 day=28 amount=10 -> restore baseline
"""
import json
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kit import api as kit_api
from common.runner import call_api

kit_api.BASE_URL = "http://10.26.128.14:9097/api/transferRest"
M = "011480007902"


def q(tag):
    r = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": "4",
        "msisdn": M, "autoType": "1"})
    res = (r.json().get("result") or {})
    info = res.get("autoReloadInfo")
    print("[q %s]" % tag, json.dumps(info, ensure_ascii=False))
    return info


def step(tag, payload):
    rec = call_api("setAutoReload", payload)
    body = rec.get("body") or {}
    res = body.get("result") or {}
    print("[%s] http=%s code=%s msg=%s elapsed=%sms" % (
        tag, rec.get("http_status"), res.get("resultCode"),
        str(res.get("resultMsg"))[:70], rec.get("elapsed_ms")))
    return res


print("== S1: poll for P1 type1 materialization (8 x 1s) ==")
for i in range(8):
    info = q("poll%d" % (i + 1))
    lst = (info or {}).get("autoReloadDetailDtoList") or []
    if any(d.get("autoReloadType") == "1" for d in lst):
        print("  -> type1 materialized at poll", i + 1)
        break
    time.sleep(1)

print("== S2: Y + type2 day=15 ==")
step("S2-Y-type2-day15", {"msisdn": M, "enableFlag": "Y",
                          "autoReloadDetailDtoList": [
                              {"autoReloadType": "2", "reloadAmount": "10",
                               "reloadDayofMonth": "15"}]})
print("== S3: poll after S2 (5 x 1s) ==")
final = None
for i in range(5):
    final = q("postS2-%d" % (i + 1))
    lst = (final or {}).get("autoReloadDetailDtoList") or []
    if any(d.get("reloadDayofMonth") == "15" for d in lst):
        print("  -> day15 visible at poll", i + 1)
        break
    time.sleep(1)

print("== S4: cleanup N+[] ==")
step("S4-N-empty", {"msisdn": M, "enableFlag": "N",
                    "autoReloadDetailDtoList": []})
time.sleep(2)
q("after-S4")

print("== S5: restore baseline Y type2 day=28 amount=10 ==")
step("S5-restore", {"msisdn": M, "enableFlag": "Y",
                    "autoReloadDetailDtoList": [
                        {"autoReloadType": "2", "reloadAmount": "10",
                         "reloadDayofMonth": "28"}]})
time.sleep(2)
q("final")
