# -*- coding: utf-8 -*-
"""Round 2 targeted probes on TRUNK:

P0: re-query current state (verify V3 empty-list no-op)
P1: raw body of Y+type1 enable (earlier code=None - dump envelope)
P2: N + type2 FULL detail {2,10,28} -> expect disable current type
P3: Y + type2 day=15 -> add or replace?
P4: N + type2 FULL detail day=15 -> selective remove
P5: query final state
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


def q(tag):
    r = kit_api.get("queryAutoPaymentStatus", params={
        "requestId": kit_api.gen_request_id(), "channelId": "4",
        "msisdn": M, "autoType": "1"})
    res = (r.json().get("result") or {})
    print("[q %s]" % tag, json.dumps(res.get("autoReloadInfo"), ensure_ascii=False))
    return res.get("autoReloadInfo")


def step(tag, payload, dump=False):
    rec = call_api("setAutoReload", payload)
    body = rec.get("body") or {}
    res = body.get("result") or {}
    print("[%s] http=%s res_code=%s code=%s msg=%s elapsed=%sms" % (
        tag, rec.get("http_status"), body.get("res_code"),
        res.get("resultCode"), str(res.get("resultMsg"))[:70], rec.get("elapsed_ms")))
    if dump:
        print("   raw:", json.dumps(body, ensure_ascii=False)[:600])
    return res


q("P0")
step("P1-Y-type1", {"msisdn": M, "enableFlag": "Y",
                    "autoReloadDetailDtoList": [
                        {"autoReloadType": "1", "reloadAmount": "10",
                         "lowBalanceThreshold": "10"}]}, dump=True)
step("P2-N-type2full", {"msisdn": M, "enableFlag": "N",
                        "autoReloadDetailDtoList": [
                            {"autoReloadType": "2", "reloadAmount": "10",
                             "reloadDayofMonth": "28"}]})
q("after-P2")
step("P3-Y-type2-day15", {"msisdn": M, "enableFlag": "Y",
                          "autoReloadDetailDtoList": [
                              {"autoReloadType": "2", "reloadAmount": "10",
                               "reloadDayofMonth": "15"}]})
q("after-P3")
step("P4-N-type2-day15", {"msisdn": M, "enableFlag": "N",
                          "autoReloadDetailDtoList": [
                              {"autoReloadType": "2", "reloadAmount": "10",
                               "reloadDayofMonth": "15"}]})
q("after-P4")
