# -*- coding: utf-8 -*-
"""Agent-6 round2: verify termination order 1221042 (read-only)."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.api import send_request, gen_request_id
from kit.db import query

print("== API queryOrderHis 0008313000000 ==")
d = send_request("GET", "queryOrderHis", params={
    "requestId": gen_request_id("CK"), "channelId": "4",
    "msisdn": "0008313000000", "queryFlag": "1"}).json()
r = d.get("result") or {}
print("   rc =", r.get("resultCode"))
for o in (r.get("custOrderDtoList") or [])[:5]:
    print("   order", o.get("custOrderNo"), o.get("status"), o.get("orderType"))

print("== DB cust_order 1221042 ==")
for row in query("""
    SELECT cust_order_nbr, order_state, TO_CHAR(accept_date, 'MM-DD HH24:MI')
    FROM CRM.cust_order WHERE cust_order_nbr = :1
""", ["1221042"]):
    print("   ", tuple(row))

print("== DB order_item 1221042 ==")
for row in query("""
    SELECT i.acc_nbr, i.order_state, i.offer_id
    FROM CRM.order_item i
    WHERE i.cust_order_id = (SELECT cust_order_id FROM CRM.cust_order
                             WHERE cust_order_nbr = :1)
""", ["1221042"]):
    print("   ", tuple(row))

print("== DB subs state of 0008313000000 ==")
for row in query("""
    SELECT s.acc_nbr, s.subs_state
    FROM subs s WHERE s.acc_nbr = :1
""", ["0008313000000"]):
    print("   ", tuple(row))
