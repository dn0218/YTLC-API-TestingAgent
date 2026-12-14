# -*- coding: utf-8 -*-
"""Restore 011480007902 baseline: N+[] full-disable -> settle -> Y type2 day28 amt10."""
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
    info = ((r.json().get("result") or {}).get("autoReloadInfo"))
    print("[q %s]" % tag, json.dumps(info, ensure_ascii=False))
    return info


def step(tag, payload):
    rec = call_api("setAutoReload", payload)
    res = (rec.get("body") or {}).get("result") or {}
    print("[%s] code=%s msg=%s" % (tag, res.get("resultCode"), str(res.get("resultMsg"))[:50]))


q("pre")
step("disable", {"msisdn": M, "enableFlag": "N", "autoReloadDetailDtoList": []})
for i in range(6):
    time.sleep(1)
    info = q("settle%d" % (i + 1))
    if (info or {}).get("autoReloadEnabled") == "N":
        break
step("restore", {"msisdn": M, "enableFlag": "Y",
                 "autoReloadDetailDtoList": [{"autoReloadType": "2", "reloadAmount": "10",
                                              "reloadDayofMonth": "28"}]})
for i in range(10):
    time.sleep(1)
    info = q("final%d" % (i + 1))
    lst = (info or {}).get("autoReloadDetailDtoList") or []
    if any(d.get("reloadDayofMonth") == "28" for d in lst):
        print("-> baseline restored (Y type2 day28 amt10)")
        break
else:
    print("-> WARNING: baseline not confirmed after 10s")
