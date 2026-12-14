# -*- coding: utf-8 -*-
"""Agent-6: 查 1220955 订单类型与 item 明细 (SELECT only)."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.db import query

print("== cust_order 1220955 ==")
rows = query("""
    SELECT cust_order_nbr, order_state,
           TO_CHAR(accept_date, 'MM-DD HH24:MI')
    FROM CRM.cust_order WHERE cust_order_nbr = :1
""", ["1220955"])
print("rowcnt:", len(rows))
for r in rows:
    print("   ", tuple(r))

print("== order_item of 1220955 ==")
rows2 = query("""
    SELECT i.acc_nbr, i.order_state, i.offer_id
    FROM CRM.order_item i
    WHERE i.cust_order_id = (SELECT cust_order_id FROM CRM.cust_order
                             WHERE cust_order_nbr = :1)
""", ["1220955"])
print("rowcnt:", len(rows2))
for r in rows2:
    print("   ", tuple(r))
