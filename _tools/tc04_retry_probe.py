# -*- coding: utf-8 -*-
"""TC-04 one-shot retry probe: drill into bill rows of acct 301321070,
find the source of the insane auto amount, then retry payment per row."""
import os, sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from kit.db import query
from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

rows = query("""
SELECT b.bill_id, b.acct_id, b.due, b.recv_charge,
       NVL(b.due,0)-NVL(b.recv_charge,0) AS outstanding
FROM bill b JOIN acct a ON a.acct_id=b.acct_id
WHERE a.acct_nbr = :1
ORDER BY b.bill_id
""", ["301321070"])
print("bill rows of acct 301321070:")
for r in rows or []:
    print("  bill_id=%s acct_id=%s due=%s recv_charge=%s outstanding=%s"
          % (r[0], r[1], r[2], r[3], r[4]))

# pick the single bill row with sane outstanding, retry with per-row amount
cand = None
for r in rows or []:
    outstanding = int(r[4]) if r[4] is not None else 0
    if 0 < outstanding <= 100000000:  # sane: <= RM1,000,000.00 in cents-scale
        cand = (r[0], outstanding)
        break
if not cand:
    print(">>> no sane outstanding row; retry blocked at DB level")
    sys.exit(1)

bill_id, amt = cand
print(f"RETRY with bill_id={bill_id} amount={amt}")
body = {
    "requestId": gen_request_id("TC04"),
    "channelId": "24",
    "msisdn": "01148000977",
    "accountNumber": "301321070",
    "paymentAmount": str(amt),
    "paymentTxnDtoList": [{"amount": str(amt), "paymentMethod": "21"}],
}
resp = send_request("POST", "billPayment", json=body)
try:
    data = resp.json()
except Exception:
    print("NON-JSON:", extract_err(resp.text)); sys.exit(1)
res = data.get("result") or {}
print("resultCode=%s paymentId=%s" % (res.get("resultCode"), res.get("paymentId")))
if str(res.get("resultCode")) == "0":
    print(">>> TC-04 RETRY SUCCESS paymentId=%s" % res.get("paymentId"))
else:
    print(">>> TC-04 RETRY FAIL:", extract_err(data))
    sys.exit(1)
