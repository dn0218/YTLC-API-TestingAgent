# -*- coding: utf-8 -*-
"""Agent-4 复核探针: TC-07(1221024) / TC-10(1221025) 订单状态 + TC-10 新号在册 (read-only only)"""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, _ROOT)

from kit.api import send_request, gen_request_id
from kit.errwin import extract_err


def his(msisdn, tag):
    d = send_request("GET", "queryOrderHis", params={
        "requestId": gen_request_id("VF"), "channelId": "4",
        "msisdn": msisdn, "queryFlag": "1"}).json()
    res = d.get("result") or {}
    print(f"[{tag}] queryOrderHis rc =", res.get("resultCode"))
    for o in (res.get("custOrderDtoList") or [])[:5]:
        print("   order", o.get("custOrderNo"), "| status =", o.get("custOrderStatus") or o.get("status"),
              "| type =", o.get("orderType"))
    if str(res.get("resultCode")) != "0":
        print("   detail:", extract_err(d)[:100])


def subs(msisdn, tag):
    d = send_request("GET", "querySubsInfo", params={
        "requestId": gen_request_id("VF"), "channelId": "4", "msisdn": msisdn}).json()
    r = d.get("result") or {}
    print(f"[{tag}] querySubsInfo rc =", r.get("resultCode"),
          "| plan =", r.get("agreementPlanName"), "| status =", r.get("subsStatus"))
    if str(r.get("resultCode")) != "0":
        print("   detail:", extract_err(d)[:100])


print("===== TC-07 verify (1221024 on 01493766270) =====")
his("01493766270", "TC07")
print()
print("===== TC-10 verify (1221025; old 011308738770 -> new 011572912240) =====")
his("011308738770", "TC10-old")
subs("011572912240", "TC10-new")
