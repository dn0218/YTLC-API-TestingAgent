# -*- coding: utf-8 -*-
"""Agent-6 TC-11 销户目标号码只读预检 (SELECT only).

1) 默认目标 01721216780 现状（回滚前轮已提交销户 1220955，可能已 Terminated）
2) 备选：postpaid + 合约已过期/无合约 + prod_state=A 的活跃订户（<=10 个）
"""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.db import query

SQL_TARGET = """
SELECT s.acc_nbr, a.postpaid, p.agreement_name,
       TO_CHAR(p.agreement_exp_date,'YYYY-MM-DD') expd, p.prod_state,
       an.acc_nbr_state
FROM subs s
JOIN acc_nbr an ON an.acc_nbr=s.acc_nbr
JOIN used_res ur ON ur.res_id=an.acc_nbr_id AND ur.res_type='A'
JOIN prod p ON p.prod_id=ur.prod_id
JOIN acct a ON a.acct_id=s.acct_id
WHERE s.acc_nbr IN ('01721216780')
"""

SQL_BACKUP = """
SELECT * FROM (
  SELECT s.acc_nbr, a.postpaid, p.agreement_name,
         TO_CHAR(p.agreement_exp_date,'YYYY-MM-DD') expd, p.prod_state,
         an.acc_nbr_state
  FROM subs s
  JOIN acc_nbr an ON an.acc_nbr=s.acc_nbr AND an.acc_nbr_state='C'
  JOIN used_res ur ON ur.res_id=an.acc_nbr_id AND ur.res_type='A'
  JOIN prod p ON p.prod_id=ur.prod_id AND p.prod_state='A'
  JOIN acct a ON a.acct_id=s.acct_id
  WHERE a.postpaid='Y'
    AND (p.agreement_exp_date IS NULL OR p.agreement_exp_date < SYSDATE)
  ORDER BY s.acc_nbr
) WHERE ROWNUM<=10
"""

print("== TC-11 默认目标 01721216780 现状 ==")
for r in query(SQL_TARGET):
    print("  ", tuple(r))

print("== TC-11 备选池: postpaid + 合约过期/无 + 活跃 ==")
for r in query(SQL_BACKUP):
    print("  ", tuple(r))
