# -*- coding: utf-8 -*-
"""Basic-parameter validation on 011480004222 (pristine baseline Y type2 day29 amt10).

Covers: E05 (type1 w/o threshold), C02 (type4 enum), C01 (enableFlag='y'),
E01 (mixed types), then restores baseline.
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


def step(tag, payload):
    rec = call_api("setAutoReload", payload)
    res = (rec.get("body") or {}).get("result") or {}
    print("[%s] code=%s msg=%s" % (tag, res.get("resultCode"), str(res.get("resultMsg"))[:60]))
    return res.get("resultCode")


def settle_n():
    step("disable", {"msisdn": M, "enableFlag": "N", "autoReloadDetailDtoList": []})
    for i in range(6):
        time.sleep(1)
        info = q("settle%d" % (i + 1))
        if (info or {}).get("autoReloadEnabled") == "N":
            return


q("baseline")
# E05: type1 WITHOUT lowBalanceThreshold (from clean N state)
settle_n()
code = step("E05-Y-type1-noThreshold", {"msisdn": M, "enableFlag": "Y",
                                        "autoReloadDetailDtoList": [
                                            {"autoReloadType": "1", "reloadAmount": "10"}]})
time.sleep(2)
q("after-E05")
# C02: invalid enum autoReloadType=4 (disable first for clean state)
settle_n()
step("C02-Y-type4", {"msisdn": M, "enableFlag": "Y",
                     "autoReloadDetailDtoList": [{"autoReloadType": "4", "reloadAmount": "10"}]})
# C01: enableFlag='y' lowercase (state N -> clean)
step("C01-Y-lowercase", {"msisdn": M, "enableFlag": "y",
                         "autoReloadDetailDtoList": [
                             {"autoReloadType": "1", "reloadAmount": "10",
                              "lowBalanceThreshold": "10"}]})
time.sleep(2)
q("after-C01")
# E01: mixed type1+type2 in one request (disable first)
settle_n()
step("E01-mixed-type1+type2", {"msisdn": M, "enableFlag": "Y",
                               "autoReloadDetailDtoList": [
                                   {"autoReloadType": "1", "reloadAmount": "10",
                                    "lowBalanceThreshold": "10"},
                                   {"autoReloadType": "2", "reloadAmount": "30",
                                    "reloadDayofMonth": "1"}]})
q("after-E01")
# restore baseline: Y type2 day29 amt10
settle_n()
step("restore", {"msisdn": M, "enableFlag": "Y",
                 "autoReloadDetailDtoList": [{"autoReloadType": "2", "reloadAmount": "10",
                                              "reloadDayofMonth": "29"}]})
for i in range(10):
    time.sleep(1)
    info = q("final%d" % (i + 1))
    lst = (info or {}).get("autoReloadDetailDtoList") or []
    if any(d.get("reloadDayofMonth") == "29" for d in lst):
        print("-> baseline restored (Y type2 day29 amt10)")
        break
else:
    print("-> WARNING: baseline not confirmed")
