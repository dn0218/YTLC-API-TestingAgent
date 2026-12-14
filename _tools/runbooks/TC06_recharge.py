# -*- coding: utf-8 -*-
"""runbooks/TC06_recharge.py -- TC-06 Prepaid Reload (POST /recharge).

Lineage (proven winner, DO NOT regress):
    source : _tools/a2_tc06_postrollback.py
    result : resultCode=0, +RM2.00 on 011308738770 (Agent-2 post-rollback PASS;
             same number as Agent-4's pre-rollback TC-06 PASS)

Recipe (from shared_brain):
    - channelId = 2 (MyYesApp / MBSC) -- NOT the usual "4"
    - rechargeType = 1
    - rechargeAmount = a denomination string taken from the live
      GET /queryReloadList reloadAmountDtoList (prefer "2.00")
    - paymentTxnInfo (singular!) with method CA (cash)
      NOTE: recharge uses paymentTxnInfo, other APIs use paymentTxnDtoList.

Usage:
    python _tools/runbooks/TC06_recharge.py [msisdn=011308738770] [amount=2.00|auto]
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


def rc_of(data):
    r = (data or {}).get("result", {}) or {}
    return str(r.get("resultCode", (data or {}).get("resultCode", "")))


def main():
    msisdn = sys.argv[1] if len(sys.argv) > 1 else "011308738770"
    want = sys.argv[2] if len(sys.argv) > 2 else "auto"

    # ===== Step 1: queryReloadList =====
    print("===== STEP 1: queryReloadList =====")
    s1 = send_request("GET", "queryReloadList", params={
        "requestId": gen_request_id(), "channelId": "2", "msisdn": msisdn}).json()
    rl = (((s1 or {}).get("result") or {}).get("reloadAmountDtoList")) or []
    amounts = [it.get("reloadAmount") for it in rl if it.get("reloadAmount")]
    print(f"Step1 resultCode={rc_of(s1)} denominations={amounts}")
    if rc_of(s1) != "0" or not amounts:
        print(">>> TC-06 STEP1 FAIL -> BLOCKED |", extract_err(s1))
        return 1

    if want == "auto":
        amt = "2.00" if "2.00" in amounts else amounts[0]
    else:
        amt = want
    print(f"CHOSEN amount={amt}")

    # ===== Step 2: recharge =====
    print("===== STEP 2: recharge =====")
    body = {"requestId": gen_request_id("TC06"), "channelId": "2",
            "msisdn": msisdn, "rechargeType": "1", "rechargeAmount": amt,
            "paymentTxnInfo": {"amount": amt, "paymentMethod": "CA"}}
    n = send_request("POST", "recharge", json=body).json()
    rc = rc_of(n)
    res = ((n or {}).get("result") or {}) if rc == "0" else {}
    print(f">>> TC-06 FINAL: {'SUCCESS' if rc == '0' else 'FAIL rc=%s' % rc}")
    print(f"balanceDtoList={res.get('balanceDtoList')}")
    if rc != "0":
        print(">>> TC-06 DETAIL:", extract_err(n))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
