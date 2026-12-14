# -*- coding: utf-8 -*-
"""Agent-6 round2: TC-11 precheck (SELECT only). Proven JOINs from probe_tc11_target.py.
1) stuck order 1220955  2) fresh candidate pool  3) in-flight orders on candidates.
"""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.db import query

print("== 1) stuck order 1220955 ==")
for r in query("""
    SELECT cust_order_nbr, order_state, TO_CHAR(accept_date, 'MM-DD HH24:MI')
    FROM CRM.cust_order WHERE cust_order_nbr = :1
""", ["1220955"]):
    print("   ", tuple(r))

print("== 2) candidate pool: postpaid + contract expired/none + active ==")
POOL = """
SELECT * FROM (
  SELECT s.acc_nbr, a.postpaid, p.agreement_name,
         TO_CHAR(p.agreement_exp_date, 'YYYY-MM-DD') expd, p.prod_state,
         an.acc_nbr_state
  FROM subs s
  JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr AND an.acc_nbr_state = 'C'
  JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'
  JOIN prod p ON p.prod_id = ur.prod_id AND p.prod_state = 'A'
  JOIN acct a ON a.acct_id = s.acct_id
  WHERE a.postpaid = 'Y'
    AND (p.agreement_exp_date IS NULL OR p.agreement_exp_date < SYSDATE)
  ORDER BY s.acc_nbr
) WHERE ROWNUM <= 15
"""
cands = []
for r in query(POOL):
    t = tuple(r)
    cands.append(t[0])
    print("   ", t)

KNOWN = ["0008123456", "0008313000000", "0008313000010", "0008313000020",
         "0008313000030", "0008313000040", "0008313000050", "0008313000060",
         "0008313000070"]
targets = sorted(set(cands) | set(KNOWN))

print("== 3) in-flight orders on targets (not C/X/E) ==")
ph = ",".join(":%d" % (i + 1) for i in range(len(targets)))
rows = query("""
    SELECT i.acc_nbr, o.cust_order_nbr, o.order_state,
           TO_CHAR(o.accept_date, 'MM-DD HH24:MI')
    FROM CRM.order_item i
    JOIN CRM.cust_order o ON o.cust_order_id = i.cust_order_id
    WHERE i.acc_nbr IN (%s) AND o.order_state NOT IN ('C', 'X', 'E')
""" % ph, targets)
print("   rowcnt:", len(rows))
for r in rows:
    print("   ", tuple(r))
