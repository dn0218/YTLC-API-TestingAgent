# -*- coding: utf-8 -*-
"""TC-11 恢复探测：健康对照组 + 受影响组金丝雀 (read-only APIs)"""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

MSISDN = "01721216780"

# 对照组: queryOrderHis（故障期间健康）
d = send_request("GET", "queryOrderHis", params={
    "requestId": gen_request_id("CK"), "channelId": "4",
    "msisdn": MSISDN, "queryFlag": "1"}).json()
res = d.get("result") or {}
print("[control queryOrderHis] resultCode =", res.get("resultCode"))
for o in (res.get("custOrderDtoList") or [])[:4]:
    print("   order", o.get("custOrderNo"), o.get("status"), o.get("orderType"))

# 金丝雀: querySubsInfo（上轮故障在爆炸半径内）
d2 = send_request("GET", "querySubsInfo", params={
    "requestId": gen_request_id("CK"), "channelId": "4", "msisdn": MSISDN}).json()
r2 = d2.get("result") or {}
print("[canary querySubsInfo] resultCode =", r2.get("resultCode"),
      "plan =", r2.get("agreementPlanName"), "status =", r2.get("subsStatus"))
if str(r2.get("resultCode")) != "0":
    print("   detail:", extract_err(d2)[:100])
