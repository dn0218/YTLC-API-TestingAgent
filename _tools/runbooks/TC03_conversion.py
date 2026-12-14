# -*- coding: utf-8 -*-
"""runbooks/TC03_conversion.py -- TC-03 Plan Conversion Prepaid->Postpaid.

Lineage (proven winner, DO NOT regress):
    source : _tools/a2_tc03_postrollback.py  (per v26_postrollback/TC-03_report.md)
    result : resultCode=0, custOrderNo=1220986, 011752025930 -> Infinite Basic 58
    (older sibling _tools/a2_tc03_final.py passed pre-rollback with 1220982.)

Flow (two-phase, conversionType probe kept optional -- DB showed the param
defaults to the full list, so Step 1 works without it):
    Step 1  GET /querySubsPlanForConversion (channelId=4)
            -> pick target subsPlanCode/agreementPlanCode from the live list
    Step 2a POST /subsPlanConversion eligibleCheck=Y  -> price probe
            (priceInfo.withBalance.totalPriceInclTax = official amount)
    Step 2b POST /subsPlanConversion eligibleCheck=N
            + paymentTxnDtoList(amount=Y-probe price, method 01) if priced > 0
            2041 fallback: one retry with the probed amount attached.

Usage:
    python _tools/runbooks/TC03_conversion.py [msisdn=011752025930]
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
    msisdn = sys.argv[1] if len(sys.argv) > 1 else "011752025930"

    # ===== Step 1: querySubsPlanForConversion =====
    print("===== STEP 1: querySubsPlanForConversion =====")
    s1 = send_request("GET", "querySubsPlanForConversion", params={
        "requestId": gen_request_id(), "channelId": "4", "msisdn": msisdn}).json()
    lst = (((s1 or {}).get("result") or {}).get("subsPlanDtoList")) or []
    print(f"Step1 resultCode={rc_of(s1)} plans={len(lst)}")
    if rc_of(s1) != "0" or not lst:
        print(">>> TC-03 STEP1 FAIL -> BLOCKED |", extract_err(s1))
        return 1

    # pick "Infinite Basic 0" style target (docx matrix), else first plan
    tgt = next((p for p in lst if p.get("subsPlanCode") == "Infinite Basic 0"), lst[0])
    agl = (tgt.get("agreementPlanDtoList") or [{}])[0]
    plan = tgt.get("subsPlanCode")
    agreement = agl.get("agreementPlanCode")
    print(f"TARGET: subsPlanCode={plan} agreementPlanCode={agreement} "
          f"convType={tgt.get('conversionType')}")

    def base_body(elig):
        return {"requestId": gen_request_id(), "channelId": "4", "msisdn": msisdn,
                "targetSubsPlanCode": plan, "targetAgreementPlanCode": agreement,
                "eligibleCheck": elig}

    # ===== Step 2a: Y-probe =====
    print("===== STEP 2a: subsPlanConversion Y-probe =====")
    y = send_request("POST", "subsPlanConversion", json=base_body("Y")).json()
    print(f"Y-probe resultCode={rc_of(y)}")
    amount = (((y or {}).get("result") or {}).get("priceInfo") or {}) \
        .get("withBalance", {}).get("totalPriceInclTax")
    print(f"Y-probe priceInfo.withBalance.totalPriceInclTax={amount}")

    # ===== Step 2b: N submit =====
    print("===== STEP 2b: subsPlanConversion N submit =====")
    body = base_body("N")
    if amount and amount not in ("0", "0.00"):
        body["paymentTxnDtoList"] = [{"amount": amount, "paymentMethod": "01"}]
        print(f"attach paymentTxnDtoList amount={amount} method=01")
    n = send_request("POST", "subsPlanConversion", json=body).json()
    rc = rc_of(n)
    print(f"N-submit resultCode={rc}")

    # 2041 requires payment -> one retry with the Y-probe amount (or 0.00 cash)
    if rc == "2041":
        print("2041 hit -> retry once with paymentTxnDtoList")
        body2 = base_body("N")
        amt = amount if amount else "0.00"
        body2["paymentTxnDtoList"] = [{"amount": amt, "paymentMethod": "01"}]
        n = send_request("POST", "subsPlanConversion", json=body2).json()
        rc = rc_of(n)
        print(f"retry resultCode={rc}")

    res = ((n or {}).get("result") or {}) if rc == "0" else {}
    print(f">>> TC-03 FINAL: {'SUCCESS' if rc == '0' else 'FAIL rc=%s' % rc}")
    print(f"custOrderNo={res.get('custOrderNo')} isEligible={res.get('isEligible')}")
    return 0 if rc == "0" else 1


if __name__ == "__main__":
    sys.exit(main())
