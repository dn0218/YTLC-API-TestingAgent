# -*- coding: utf-8 -*-
"""runbooks/TC05_changesim.py -- TC-05 changeSimCard (SIM swap).

Lineage (proven winner, DO NOT regress):
    source : _tools/a5_tc05_final.py ("Try C" final)
    result : resultCode=0, custOrderNo=1220999, order state C
             (per task_progress.md [TC-05] post-rollback record:
              "dummy SIM + top-level paymentTxnDtoList(10.00/01) won")

Key prescription from shared_brain (the 2041 recipe, TC-03/TC-07/TC-09 proven):
    withoutBalance semantics = pay via TOP-LEVEL paymentTxnDtoList,
    amount = exact Y-probe totalPriceInclTax, method 01 (cash) / 21 fallback.
    Schema confirmed changeSimCard accepts top-level paymentTxnDtoList.

Caveats carried over from the failed variants (documented, do NOT retry):
    - formal newICCID path -> 1011 (no virgin stock) + reserveSimCard 404
    - Y-probe usually returns no price -> fallback 10.00 (1043 amount hint)

Usage:
    python _tools/runbooks/TC05_changesim.py [msisdn=011752025930] [oldICCID=8960152231063492593]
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

PRICE_INFO = {"withoutBalance": {"totalPriceInclTax": "0.00",
                                 "totalPriceExclTax": "0.00",
                                 "totalTaxAmount": "0.00"}}


def rc_of(data):
    r = (data or {}).get("result", {}) or {}
    return str((data or {}).get("resultCode", r.get("resultCode", "")))


def base(msisdn, old_iccid, elig):
    return {"requestId": gen_request_id("TC05"), "channelId": "4",
            "msisdn": msisdn, "simType": "PHYSICAL", "oldICCID": old_iccid,
            "activateImmediately": "Y", "eligibleCheck": elig,
            "priceInfo": PRICE_INFO}          # omit newICCID -> dummy SIM path


def submit(msisdn, old_iccid, amount, method):
    body = base(msisdn, old_iccid, "N")
    body["paymentTxnDtoList"] = [{"amount": amount, "paymentMethod": method}]
    return send_request("POST", "changeSimCard", json=body).json()


def main():
    msisdn = sys.argv[1] if len(sys.argv) > 1 else "011752025930"
    old_iccid = sys.argv[2] if len(sys.argv) > 2 else "8960152231063492593"

    # ---- Stage 1: Y-probe for the official price ----
    print("===== STAGE 1: Y-probe (dummy SIM + priceInfo.withoutBalance) =====")
    d = send_request("POST", "changeSimCard",
                     json=base(msisdn, old_iccid, "Y")).json()
    r = (d or {}).get("result") or {}
    pi = r.get("priceInfo") or {}
    wb = pi.get("withoutBalance") or {}
    amt = (wb.get("totalPriceInclTax") or wb.get("totalPriceExclTax")
           or wb.get("totalTaxAmount") or "")
    print("Y-probe rc =", rc_of(d), "| price =", amt or "(none returned)")
    if not amt:
        amt = "10.00"
        print("no price in Y-probe -> fallback amt =", amt, "(1043 hint from history)")

    # ---- Stage 2: N submit with top-level paymentTxnDtoList (2041 recipe) ----
    print("===== STAGE 2: N submit + top-level paymentTxnDtoList =====")
    d2 = submit(msisdn, old_iccid, amt, "01")
    rc2 = rc_of(d2)
    print(f">>> TC-05 FINAL: {'SUCCESS' if rc2 == '0' else 'FAIL rc=%s' % rc2}")
    print("custOrderNo:", ((d2 or {}).get("result") or {}).get("custOrderNo"))
    if rc2 == "0":
        return 0

    # ---- Stage 3 (only if 2041 persists): method 21 retry, same amount ----
    if rc2 == "2041":
        print("===== STAGE 3: 2041 persisted -> one retry with method 21 =====")
        d3 = submit(msisdn, old_iccid, amt, "21")
        rc3 = rc_of(d3)
        print(f">>> TC-05 RETRY: {'SUCCESS' if rc3 == '0' else 'FAIL rc=%s' % rc3}")
        print("custOrderNo:", ((d3 or {}).get("result") or {}).get("custOrderNo"))
        return 0 if rc3 == "0" else 1

    print(">>> TC-05 DETAIL:", extract_err(d2))
    return 1


if __name__ == "__main__":
    sys.exit(main())
