# -*- coding: utf-8 -*-
"""TC-04 DB evidence probe (read-only). Columns of PAYMENT/EVENT_PAYMENT + today's rows."""
import sys, io
sys.path.insert(0, '.')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from kit.db import query

rows = query("SELECT table_name, column_name FROM user_tab_columns "
             "WHERE table_name IN ('PAYMENT','EVENT_PAYMENT') ORDER BY table_name, column_id")
cur = None
for t, c in rows:
    if t != cur:
        print("\n==", t, "==")
        cur = t
    print(c, end=' ')
print()

print("\n== PAYMENT rows for acct 301321070 (latest 5) ==")
try:
    for r in query("SELECT * FROM (SELECT p.* FROM payment p WHERE p.acct_nbr = :1 "
                   "ORDER BY p.created_date DESC) WHERE ROWNUM <= 5", ['301321070']):
        print(r)
except Exception as e:
    print("payment by acct_nbr failed:", str(e)[:120])

print("\n== EVENT_PAYMENT today (latest 5) ==")
try:
    for r in query("SELECT * FROM (SELECT e.* FROM event_payment e "
                   "WHERE e.created_date >= TRUNC(SYSDATE) ORDER BY e.created_date DESC) WHERE ROWNUM <= 5"):
        print(r)
except Exception as e:
    print("event_payment today failed:", str(e)[:120])
