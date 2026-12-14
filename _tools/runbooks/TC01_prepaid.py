# -*- coding: utf-8 -*-
"""runbooks/TC01_prepaid.py -- TC-01 Prepaid New Registration (POST /newConnection).

Lineage (proven winner, DO NOT regress):
    source : _tools/tc0102_run5.py  (per v26_postrollback/TC-01_2report.md)
    result : resultCode=0, custOrderNo=1220992, plan 100044 / 49.00, DB closed-loop
    NOTE   : _tools/a5_tc01_run.py is a DOCUMENTED-FAILED rerun (1012/1079) -- not used.

Proven request shape (all six deviations from the docx are mandatory):
    - Authorization = env {{token}}           (literal token -> 401 20313)
    - dealerBranchCode OMITTED               (any value -> 1003 00036)
    - no msisdn / no simICCID                (stock cards all is_binding_flag=N -> 1012;
                                              omit => system dummy-assign path)
    - plan 100044 YES FT5G Prepaid           (100080 is D-state -> 1079 00447)
    - item-level newBillingAcctInfo          (top-level is ignored -> 1001)
    - paymentTxnDtoList.amount = plan fee    (1065 requires amount = qryFeeTotal)
    - billingAddressInfo.state must match CC.POST_STATE exactly
      ("WILAYAH PERSEKUTUAN KUALA LUMPUR", not "Federal Territory" -> 1020)

Usage:
    python _tools/runbooks/TC01_prepaid.py [plan=100044] [amount=49.00]
"""
import os
import sys

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

# GBK-console guard: API payloads may contain non-ASCII; never crash on print
# idempotent UTF-8 stdout guard (safe when several runbooks are imported
# into one process: never re-wrap an already-utf8 stdout)
if hasattr(sys.stdout, "buffer") and \
        getattr(sys.stdout, "encoding", "").lower() not in ("utf-8", "utf8"):
    import io
    _prev = sys.stdout          # keep referenced: GC would close the buffer
    sys.stdout = io.TextIOWrapper(_prev.buffer, encoding="utf-8",
                                  errors="replace", line_buffering=True)

from kit.api import send_request, gen_request_id   # forced env-token transport
from kit.errwin import extract_err                 # 50-char error window


def build_body(plan, amount, cust="104302958"):
    return {
        "requestId": gen_request_id("TC01"),
        "channelId": "4",
        "custCode": cust,
        "eligibleCheck": "N",
        "billingAcctInfo": {},
        # NOTE: no msisdn / simICCID here -> system dummy-assign (proven)
        "newConnectionDtoList": [{
            "simType": "PHYSICAL",
            "agreementPlanCode": plan,
            "activateImmediately": "Y",
            "preferredLanguage": "EN",
            "newBillingAcctInfo": {
                "accountName": "TC01 Prepaid BA",
                "billingAddressInfo": {
                    "address1": "Level 10, Menara Yes, Jalan Bangsar Utama 1",
                    "city": "Kuala Lumpur",
                    "postCode": "59000",
                    "state": "WILAYAH PERSEKUTUAN KUALA LUMPUR",
                    "country": "Malaysia",
                    "email": "sanity.test01@ytlc.example",
                    "emailVerificationFlag": "Y",
                },
            },
        }],
        "paymentTxnDtoList": [{"amount": amount, "paymentMethod": "01"}],
    }


def main():
    plan = sys.argv[1] if len(sys.argv) > 1 else "100044"
    amount = sys.argv[2] if len(sys.argv) > 2 else "49.00"
    cust = sys.argv[3] if len(sys.argv) > 3 else "104302958"
    body = build_body(plan, amount, cust)
    print(f"TC-01 prepaid newConnection plan={plan} amount={amount} cust={cust}")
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
        print(">>> TC-01 SUCCESS:", res.get("custOrderNo"))
        return 0
    print(">>> TC-01 FAIL:", extract_err(data))
    # 1065 hint: backend tells the exact expected fee inside errorMsg
    err = str(res.get("errorMsg") or "")
    if "qryFeeTotal" in err:
        import re
        m = re.search(r"qryFeeTotal is ([\d.]+)", err)
        if m:
            print(f">>> RERUN WITH: python _tools/runbooks/TC01_prepaid.py {plan} {m.group(1)}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
