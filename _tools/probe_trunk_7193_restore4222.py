# -*- coding: utf-8 -*-
"""Restore 011480004222 as close to baseline as the API allows.
Original baseline was Y type2 day=29 amt=10, but API enforces day 1-28 (1011),
so restore with day=28 and record the deviation.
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
M = "011480004222"


def q(tag):
    r = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": "4",
        "msisdn": M, "autoType": "1"})
    info = ((r.json().get("result") or {}).get("autoReloadInfo"))
    print("[q %s]" % tag, json.dumps(info, ensure_ascii=False))
    return info


rec = call_api("setAutoReload", {"msisdn": M, "enableFlag": "Y",
                                 "autoReloadDetailDtoList": [
                                     {"autoReloadType": "2", "reloadAmount": "10",
                                      "reloadDayofMonth": "28"}]})
res = (rec.get("body") or {}).get("result") or {}
print("[restore day28] code=%s msg=%s" % (res.get("resultCode"), str(res.get("resultMsg"))[:60]))
for i in range(10):
    time.sleep(1)
    info = q("final%d" % (i + 1))
    lst = (info or {}).get("autoReloadDetailDtoList") or []
    if any(d.get("reloadDayofMonth") == "28" for d in lst):
        print("-> restored: Y type2 day28 amt10 (original day29 not API-reachable, 1-28 enforced)")
        break
else:
    print("-> WARNING: not confirmed")
