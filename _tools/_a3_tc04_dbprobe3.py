# -*- coding: utf-8 -*-
"""TC-04 final: today's payment stream for MSISDN 01148000977 + exp decode note."""
import sys, io
sys.path.insert(0, '.')
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
from kit.db import query

print("== PAYMENT today (acc_nbr=01148000977) ==")
for r in query("SELECT payment_id, acc_nbr, submit_amount, payment_date "
               "FROM payment WHERE acc_nbr = :1 AND created_date >= TRUNC(SYSDATE) "
               "ORDER BY created_date DESC", ['01148000977']):
    print(r)
