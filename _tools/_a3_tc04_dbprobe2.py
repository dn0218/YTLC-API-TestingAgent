# -*- coding: utf-8 -*-
"""TC-04 evidence: PAYMENT row by id + EVENT_PAYMENT for acct 301321070."""
import sys, io
sys.path.insert(0, '.')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from kit.db import query, query_one

print("== acct_id of 301321070 ==")
print(query_one("SELECT acct_id FROM acct WHERE acct_nbr = :1", ['301321070']))

print("\n== PAYMENT payment_id=1182257759 ==")
try:
    for r in query("SELECT payment_id, acc_nbr, submit_amount, payment_date, created_date "
                   "FROM payment WHERE payment_id = :1", ['1182257759']):
        print(r)
except Exception as e:
    print("ERR:", str(e)[:150])

print("\n== PAYMENT today for this acct ==")
try:
    for r in query("SELECT payment_id, acc_nbr, submit_amount, payment_date, created_date "
                   "FROM payment WHERE acc_nbr = :1 AND created_date >= TRUNC(SYSDATE) "
                   "ORDER BY created_date DESC", ['301321070']):
        print(r)
except Exception as e:
    print("ERR:", str(e)[:150])

print("\n== EVENT_PAYMENT for acct 301321070 today ==")
acct = query_one("SELECT acct_id FROM acct WHERE acct_nbr = :1", ['301321070'])
if acct:
    for r in query("SELECT event_payment_id, charge, acct_id, created_date FROM event_payment "
                   "WHERE acct_id = :1 AND created_date >= TRUNC(SYSDATE) ORDER BY created_date DESC",
                   [acct[0]]):
        print(r)
