# -*- coding: utf-8 -*-
"""Agent-4 一次性诊断: TC-07 9999/S-DAT-00020 -> 查号码状态 + 换号 Y-probe"""
import os, sys
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.api import send_request, gen_request_id

LANG = {"Accept-Language": "zh-CN"}

def core(d):
    r = (d or {}).get("result", {}) or {}
    return {"resultCode": str(r.get("resultCode", (d or {}).get("resultCode", ""))),
            "errorCode": r.get("errorCode") or (d or {}).get("errorCode"),
            "errorDesc": (r.get("errorDesc") or (d or {}).get("errorDesc") or (d or {}).get("res_message"))}

for msisdn in ["01493766270", "011308738770"]:
    print("=====", msisdn, "=====")
    # 1) 订购状态
    d = send_request("GET", "querySubsInfo", params={
        "requestId": gen_request_id("DG"), "msisdn": msisdn}).json()
    r = (d.get("result") or {})
    subs = (r.get("subsInfoDto") or r) if isinstance(r, dict) else {}
    print("querySubsInfo rc=%s state=%s plan=%s" % (
        (d.get("result") or {}).get("resultCode", d.get("resultCode")),
        subs.get("subsStatus") or subs.get("status"),
        subs.get("planName") or subs.get("offerName")))
    # 2) purchaseAddon Y-probe (诊断性)
    body = {"requestId": gen_request_id("TC07DG"), "channelId": "34",
            "msisdn": msisdn,
            "offerOrderDtoList": [{"offerCode": "5g adv RM1 1GB", "enableAutoRenew": "N"}],
            "eligibleCheck": "Y"}
    d2 = send_request("POST", "purchaseAddon", json=body, headers=LANG).json()
    r2 = (d2.get("result") or {})
    pi = (r2.get("priceInfo") or {}).get("withBalance") or {}
    print("Yprobe:", core(d2), "price=", pi.get("totalPriceInclTax"), "isEligible=", r2.get("isEligible"))
    if str(r2.get("resultCode", d2.get("resultCode"))) not in ("0",):
        print("  full:", str(d2)[:600])
