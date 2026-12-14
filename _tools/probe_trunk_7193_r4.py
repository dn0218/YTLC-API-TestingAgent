# -*- coding: utf-8 -*-
"""Round 4: re-apply type2 restore with long polling; distinguish
Success-but-stale vs silently-dropped vs delayed-materialize."""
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
    rid = res.get("requestId")
    print("[%s] http=%s code=%s msg=%s elapsed=%sms rid=%s" % (
        tag, rec.get("http_status"), res.get("resultCode"),
        str(res.get("resultMsg"))[:70], rec.get("elapsed_ms"), rid))
    return res


step("R4-Y-type2-day28", {"msisdn": M, "enableFlag": "Y",
                          "autoReloadDetailDtoList": [
                              {"autoReloadType": "2", "reloadAmount": "10",
                               "reloadDayofMonth": "28"}]})
print("poll immediate + 1..12s:")
for i in range(13):
    info = q("t%d" % i)
    lst = (info or {}).get("autoReloadDetailDtoList") or []
    if any(d.get("reloadDayofMonth") == "28" for d in lst):
        print("  -> day28 materialized at poll t%d (%ds)" % (i, i))
        break
    if i < 12:
        time.sleep(1)
