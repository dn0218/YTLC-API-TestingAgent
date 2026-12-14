# -*- coding: utf-8 -*-
"""Agent-4 TC-10 源号码只读预检 (SELECT only)"""
import os, sys
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.db import query

SQL_CAND = """
SELECT s.acc_nbr, a.postpaid, p.agreement_name,
       TO_CHAR(p.agreement_exp_date,'YYYY-MM-DD') expd, p.prod_state,
       an.acc_nbr_state
FROM subs s
JOIN acc_nbr an ON an.acc_nbr=s.acc_nbr
JOIN used_res ur ON ur.res_id=an.acc_nbr_id AND ur.res_type='A'
JOIN prod p ON p.prod_id=ur.prod_id
JOIN acct a ON a.acct_id=s.acct_id
WHERE s.acc_nbr IN ('011308738770','01493766270','01148000977','011614820300')
"""
print("== TC-10 候选源号码状态 ==")
for r in query(SQL_CAND):
    print(tuple(r))

SQL_NEW = """
SELECT an.acc_nbr, an.acc_nbr_state,
       CASE WHEN EXISTS(SELECT 1 FROM subs s WHERE s.acc_nbr=an.acc_nbr)
            THEN 'IN_SUBS' ELSE 'FREE' END st
FROM acc_nbr an WHERE an.acc_nbr_state='A' AND ROWNUM<=6
"""
print("== 号码池 A 态空闲样例 ==")
for r in query(SQL_NEW):
    print(tuple(r))
