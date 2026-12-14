# -*- coding: utf-8 -*-
"""Agent-6: 备选号 0008123456 只读预检 (querySubsInfo + queryOrderHis)."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

MS = "0008123456"

d = send_request("GET", "querySubsInfo", params={
    "requestId": gen_request_id("CK"), "channelId": "4", "msisdn": MS}).json()
r = d.get("result") or {}
print("[querySubsInfo] rc =", r.get("resultCode"),
      "plan =", r.get("agreementPlanName"),
      "status =", r.get("subsStatus"))
if str(r.get("resultCode")) != "0":
    print("   detail:", extract_err(d)[:120])

d2 = send_request("GET", "queryOrderHis", params={
    "requestId": gen_request_id("CK"), "channelId": "4",
    "msisdn": MS, "queryFlag": "1"}).json()
r2 = d2.get("result") or {}
print("[queryOrderHis] rc =", r2.get("resultCode"))
for o in (r2.get("custOrderDtoList") or [])[:5]:
    print("   order", o.get("custOrderNo"), o.get("status"), o.get("orderType"))
