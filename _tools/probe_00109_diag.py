# -*- coding: utf-8 -*-
"""Agent-6: TC-11 termination 9999/POST-CUSTOMERCARE-00109 诊断 (SELECT only + Y-probe).

假设池：00109 = 销户资格校验拒绝（在途订单/欠费/合约/状态）。
输出：目标号 DB 四类证据 + eligibleCheck=Y 只读探测结果。
"""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.api import send_request, gen_request_id
from kit.errwin import extract_err
from kit.db import query

MSISDN = "01721216780"

print("== 1) DB: 该号码最近在途/近期订单 (CRM.cust_order) ==")
try:
    rows = query("""
        SELECT c.cust_order_nbr, c.order_state,
               TO_CHAR(c.accept_date,'MM-DD HH24:MI') acc
        FROM CRM.cust_order c
        JOIN CRM.order_item i ON i.cust_order_id = c.cust_order_id
        WHERE i.acc_nbr = :1
        ORDER BY c.accept_date DESC FETCH FIRST 5 ROWS ONLY
    """, [MSISDN])
    for r in rows:
        print("   ", tuple(r))
    if not rows:
        print("    (0 rows)")
except Exception as e:
    print("    ERR:", str(e)[:120])

print("== 2) DB: 未结账目 outstanding (bill JOIN acct) ==")
try:
    rows = query("""
        SELECT b.bill_id, b.due, b.recv_charge,
               (NVL(b.due,0) - NVL(b.recv_charge,0)) outstanding
        FROM bill b JOIN acct a ON a.acct_id = b.acct_id
        WHERE a.acct_nbr = (SELECT s.acct_id FROM subs s WHERE s.acc_nbr = :1
                            AND ROWNUM = 1)
        ORDER BY b.bill_id FETCH FIRST 8 ROWS ONLY
    """, [MSISDN])
    for r in rows:
        print("   ", tuple(r))
    if not rows:
        print("    (0 rows)")
except Exception as e:
    print("    ERR:", str(e)[:120])

print("== 3) DB: 合约/产品状态 ==")
try:
    rows = query("""
        SELECT p.agreement_name, TO_CHAR(p.agreement_exp_date,'YYYY-MM-DD'),
               p.prod_state, an.acc_nbr_state,
               TO_CHAR(p.activate_date,'YYYY-MM-DD') actd
        FROM subs s
        JOIN acc_nbr an ON an.acc_nbr = s.acc_nbr
        JOIN used_res ur ON ur.res_id = an.acc_nbr_id AND ur.res_type = 'A'
        JOIN prod p ON p.prod_id = ur.prod_id
        WHERE s.acc_nbr = :1
    """, [MSISDN])
    for r in rows:
        print("   ", tuple(r))
except Exception as e:
    print("    ERR:", str(e)[:120])

print("== 4) API: eligibleCheck=Y 只读资格探测 ==")
d = send_request("POST", "termination", json={
    "requestId": gen_request_id("T11D"), "channelId": "4",
    "msisdn": MSISDN, "terminationType": "1",
    "eligibleCheck": "Y",
    "orderReasonCode": "",
    "orderComments": "TC-11 diagnostic Y-probe"})
try:
    res = d.json().get("result") or {}
except Exception:
    res = {"parse_err": extract_err(d.text)[:100]}
print("    resultCode =", res.get("resultCode"),
      "custOrderNo =", res.get("custOrderNo"),
      "isEligible =", res.get("isEligible"))
for k in ("resultDesc", "errorDesc", "errorCode", "reason", "msg"):
    if res.get(k):
        print(f"    {k} =", str(res.get(k))[:150])
if str(res.get("resultCode")) != "0":
    print("    extract_err:", extract_err(d.json() if d.headers.get('content-type','').startswith('application/json') else d.text)[:200])
