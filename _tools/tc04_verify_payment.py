# -*- coding: utf-8 -*-
"""TC-04 verify payment record for paymentId=1182257765 (candidate tables)."""
import os, sys
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.db import query

for tbl, col in [("payment", "payment_id"), ("payment_his", "payment_id"),
                 ("recv_payment", "payment_id"), ("payment_log", "payment_id")]:
    try:
        rows = query(f"SELECT * FROM {tbl} WHERE {col} = :1", ["1182257765"])
        print(f"[{tbl}] rows={len(rows or [])}")
        for r in rows or []:
            print("   ", r)
    except Exception as e:
        print(f"[{tbl}] skip: {str(e)[:60]}")
