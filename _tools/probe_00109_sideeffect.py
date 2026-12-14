# -*- coding: utf-8 -*-
"""Agent-6: 确认本轮失败尝试无新订单副作用 (SELECT only)."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.db import query

print("== 今日两号在 CRM.cust_order 的最新订单 ==")
rows = query("""
    SELECT i.acc_nbr, c.cust_order_nbr, c.order_state,
           TO_CHAR(c.accept_date, 'MM-DD HH24:MI') acc
    FROM CRM.cust_order c
    JOIN CRM.order_item i ON i.cust_order_id = c.cust_order_id
    WHERE i.acc_nbr IN ('01721216780', '0008123456')
      AND c.accept_date >= TRUNC(SYSDATE)
    ORDER BY c.accept_date DESC
""")
print("rowcnt:", len(rows))
for r in rows:
    print("   ", tuple(r))
