# -*- coding: utf-8 -*-
"""Agent-1: read-only DB double-check for TC-01 (1221005) / TC-02 (1221006)."""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

if hasattr(sys.stdout, "buffer") and \
        getattr(sys.stdout, "encoding", "").lower() not in ("utf-8", "utf8"):
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                                  errors="replace", line_buffering=True)

from kit.db import query

cols = query("SELECT column_name FROM all_tab_columns WHERE owner='CRM' AND table_name='CUST_ORDER' ORDER BY column_id")
print("CUST_ORDER cols:", [c[0] for c in cols])

for nbr in ("1221005", "1221006"):
    print("== cust_order", nbr, "==")
    try:
        rows = query(
            "SELECT cust_order_nbr, order_state, "
            "TO_CHAR(accept_date, 'YYYY-MM-DD HH24:MI:SS') "
            "FROM CRM.cust_order WHERE cust_order_nbr = :1", [nbr])
        for r in rows:
            print("  order:", r)
        rows = query(
            "SELECT o.order_item_id, o.cust_order_id, o.acc_nbr, o.offer_id, o.order_state "
            "FROM CRM.order_item o JOIN CRM.cust_order c ON c.cust_order_id = o.cust_order_id "
            "WHERE c.cust_order_nbr = :1", [nbr])
        for r in rows:
            print("  item :", r)
        if not rows:
            print("  (no order_item rows)")
    except Exception as exc:
        print("  ERR:", str(exc)[:200])
print("done")
