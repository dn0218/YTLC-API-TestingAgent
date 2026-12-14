# -*- coding: utf-8 -*-
"""runbooks/TC02_postpaid.py -- TC-02 Postpaid New Registration (POST /newConnection).

Lineage (proven winner, DO NOT regress):
    source : _tools/a5_tc02_run.py  (per v26_postrollback/TC-02_report_a5.md)
    result : resultCode=0, custOrderNo=1220996, plan 101442 / 50.90, one-shot PASS
    NOTE   : _tools/a5_tc02_run2.py (top-level newBillingAcctInfo variant) was an
             earlier probe -- the winning shape is item-level newBillingAcctInfo.

Proven request shape = TC-01 skeleton (item-level newBillingAcctInfo, no
dealerBranchCode, no msisdn/simICCID -> dummy assign, env token) with:
    - plan 101442 Infinite Basic RAHMAH_Disc (offer.state='A', no forced goods)
    - paymentTxnDtoList.amount = 50.90 (= qryFeeTotal for this plan)
    - billingAddressInfo.state = WILAYAH PERSEKUTUAN KUALA LUMPUR (POST_STATE)

Usage:
    python _tools/runbooks/TC02_postpaid.py [plan=101442] [amount=50.90]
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


def build_body(plan, amount, cust="104302958"):
    return {
        "requestId": gen_request_id("TC02"),
        "channelId": "4",
        "custCode": cust,
        "eligibleCheck": "N",
        "billingAcctInfo": {},
        "newConnectionDtoList": [{
            "simType": "PHYSICAL",
            "agreementPlanCode": plan,
            "activateImmediately": "Y",
            "preferredLanguage": "EN",
            "newBillingAcctInfo": {
                "accountName": "TC02 Postpaid BA",
                "billingAddressInfo": {
                    "address1": "Level 10, Menara Yes, Jalan Bangsar Utama 1",
                    "city": "Kuala Lumpur",
                    "postCode": "59000",
                    "state": "WILAYAH PERSEKUTUAN KUALA LUMPUR",
                    "country": "Malaysia",
                    "email": "sanity.test02@ytlc.example",
                    "emailVerificationFlag": "Y",
                },
            },
        }],
        "paymentTxnDtoList": [{"amount": amount, "paymentMethod": "01"}],
    }


def main():
    plan = sys.argv[1] if len(sys.argv) > 1 else "101442"
    amount = sys.argv[2] if len(sys.argv) > 2 else "50.90"
    cust = sys.argv[3] if len(sys.argv) > 3 else "104302958"
    body = build_body(plan, amount, cust)
    print(f"TC-02 postpaid newConnection plan={plan} amount={amount} cust={cust}")
    resp = send_request("POST", "newConnection", json=body)
    try:
        data = resp.json()
    except Exception:
        print("NON-JSON RESPONSE:", extract_err(resp.text))
        return 1
    res = data.get("result") or {}
    rc = str(res.get("resultCode", ""))
    print(f"resultCode={rc} custOrderNo={res.get('custOrderNo')}")
    if rc == "0":
        print(">>> TC-02 SUCCESS:", res.get("custOrderNo"))
        return 0
    print(">>> TC-02 FAIL:", extract_err(data))
    err = str(res.get("errorMsg") or "")
    if "qryFeeTotal" in err:
        import re
        m = re.search(r"qryFeeTotal is ([\d.]+)", err)
        if m:
            print(f">>> RERUN WITH: python _tools/runbooks/TC02_postpaid.py {plan} {m.group(1)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
