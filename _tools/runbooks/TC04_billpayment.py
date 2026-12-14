# -*- coding: utf-8 -*-
"""runbooks/TC04_billpayment.py -- TC-04 Bill Payment (USSP).

Lineage (proven winner, DO NOT regress):
    source : _tools/tc04_run.py scenario "A_doc_standard", with the ONE fatal
             fix recorded in v26_prerollback/TC-04测试报告.md:
             dealerBranchCode MUST BE OMITTED (the legacy runner always sent
             DEALER="YesStore MyStore" -> resultCode=1003 00036).
    result : resultCode=0, paymentId=1182255763, bill.recv_charge posting
             verified in DB for acct 301321070.

Proven request shape:
    - Authorization = env {{token}} (literal -> 401 20313)
    - channelId = 24 (USSP)
    - msisdn + accountNumber both provided
    - paymentAmount = live SUM(due-recv_charge) of the target account
      (upstream re-scales amounts; keep the snapshot figure unless re-measured)
    - paymentTxnDtoList method 21 = Online Banking
    - NO dealerBranchCode field at all

Usage:
    python _tools/runbooks/TC04_billpayment.py [msisdn=01148000977] [acct=301321070] [amount=610000]
    amount="auto" -> query live due amount from CC DB (kit.db).
"""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# idempotent UTF-8 stdout guard (safe when several runbooks are imported
# into one process: never re-wrap an already-utf8 stdout)
if hasattr(sys.stdout, "buffer") and \
        getattr(sys.stdout, "encoding", "").lower() not in ("utf-8", "utf8"):
    import io
    _prev = sys.stdout          # keep referenced: GC would close the buffer
    sys.stdout = io.TextIOWrapper(_prev.buffer, encoding="utf-8",
                                  errors="replace", line_buffering=True)

from kit.api import send_request, gen_request_id
from kit.errwin import extract_err

SQL_LIVE_DUE = """
SELECT NVL(SUM(NVL(b.due,0) - NVL(b.recv_charge,0)), 0)
FROM bill b
JOIN acct a ON a.acct_id = b.acct_id
WHERE a.acct_nbr = :1
"""


def live_amount(acct):
    """Read the account's outstanding amount from CC DB (SELECT-only)."""
    from kit.db import query_one
    row = query_one(SQL_LIVE_DUE, [str(acct)])
    due = int(row[0]) if row and row[0] is not None else 0
    return str(due) if due > 0 else None


def main():
    msisdn = sys.argv[1] if len(sys.argv) > 1 else "01148000977"
    acct = sys.argv[2] if len(sys.argv) > 2 else "301321070"
    amount = sys.argv[3] if len(sys.argv) > 3 else "610000"
    if amount == "auto":
        got = live_amount(acct)
        if not got:
            print(f">>> TC-04 BLOCKED: acct {acct} has no outstanding due (auto).")
            return 1
        amount = got
        print(f"auto amount from DB = {amount}")

    body = {
        "requestId": gen_request_id("TC04"),
        "channelId": "24",
        # dealerBranchCode deliberately ABSENT (1003 if present)
        "msisdn": msisdn,
        "accountNumber": acct,
        "paymentAmount": amount,
        "paymentTxnDtoList": [{"amount": amount, "paymentMethod": "21"}],
    }
    print(f"TC-04 billPayment msisdn={msisdn} acct={acct} amount={amount}")
    resp = send_request("POST", "billPayment", json=body)
    try:
        data = resp.json()
    except Exception:
        print("NON-JSON RESPONSE:", extract_err(resp.text))
        return 1
    res = data.get("result") or {}
    rc = str(res.get("resultCode", ""))
    print(f"resultCode={rc} paymentId={res.get('paymentId')}")
    if rc == "0":
        print(">>> TC-04 SUCCESS paymentId=%s (verify PAYMENT/bill.recv_charge in DB)"
              % res.get("paymentId"))
        return 0
    print(">>> TC-04 FAIL:", extract_err(data))
    return 1


if __name__ == "__main__":
    sys.exit(main())
