# -*- coding: utf-8 -*-
"""runbooks/TC07_addon.py -- TC-07 purchaseAddon (paid add-on, XPORTAL).

Lineage (proven winner, DO NOT regress):
    source : _tools/a2_tc07_postrollback.py  (per v26_postrollback/TC-07_report.md)
    result : resultCode=0, custOrderNo=1220990, offer "5g adv RM20 50GB" @20.00
    (pre-rollback twin _tools/tc789_run5.py passed with "5g adv RM1 1GB" @1.06.)

Flow (two-phase Y-probe, the only pattern that survives the 1043/2041 rules):
    Step 1  GET /queryAvailableAddon (channelId=34, Accept-Language: zh-CN)
            -> pick target DYNAMICALLY: first paid offer, autoRenewal=Y preferred.
               Never hardcode offerCode -- a purchased offer leaves the list.
    Step 2a POST /purchaseAddon eligibleCheck=Y
            -> price = priceInfo.withBalance.totalPriceInclTax.
               MUST use this, NOT the list priceInclTax (21.20 list -> 20.00
               actual; using the list price gives 1043 "amount is incorrect").
    Step 2b POST /purchaseAddon eligibleCheck=N
            + paymentTxnDtoList(amount=Y-probe price, method 01 cash)
    Fallback: 2041/1043 without payment -> one retry with probed price.

Other proven details:
    - enableAutoRenew='N' is only legal on autoRenewal=Y offers
    - channelId=34 (XPORTAL) + Accept-Language: zh-CN header

Usage:
    python _tools/runbooks/TC07_addon.py [msisdn=01493766270]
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

LANG = {"Accept-Language": "zh-CN"}


def rc_of(data):
    r = (data or {}).get("result", {}) or {}
    return str(r.get("resultCode", (data or {}).get("resultCode", "")))


def post_addon(msisdn, offer, auto, elig, amount=None):
    dto = {"offerCode": offer}
    if auto:
        dto["enableAutoRenew"] = "N"     # only allowed on autoRenewal=Y offers
    body = {"requestId": gen_request_id("TC07"), "channelId": "34",
            "msisdn": msisdn, "offerOrderDtoList": [dto],
            "eligibleCheck": elig}
    if amount is not None:
        body["paymentTxnDtoList"] = [{"amount": amount, "paymentMethod": "01"}]
    return send_request("POST", "purchaseAddon", json=body, headers=LANG).json()


def main():
    msisdn = sys.argv[1] if len(sys.argv) > 1 else "01493766270"

    # ===== Step 1: queryAvailableAddon (dynamic target selection) =====
    print("===== STEP 1: queryAvailableAddon =====")
    s1 = send_request("GET", "queryAvailableAddon", headers=LANG, params={
        "requestId": gen_request_id(), "channelId": "34",
        "msisdn": msisdn}).json()
    lst = (((s1 or {}).get("result") or {}).get("addonDtoList")) or []
    print(f"Step1 resultCode={rc_of(s1)} addons={len(lst)}")
    for a in lst:
        print(f"  - offerCode={a.get('offerCode')} | priceInclTax={a.get('priceInclTax')}"
              f" | autoRenewal={a.get('autoRenewal')} | {str(a.get('offerName'))[:30]}")
    paid = [a for a in lst if str(a.get("priceInclTax")) not in ("0", "0.00", "None", None)]
    target = (([a for a in paid if str(a.get("autoRenewal")) == "Y"]) or paid or lst or [None])[0]
    if target is None:
        print(">>> TC-07 STEP1 EMPTY -> BLOCKED")
        return 1
    offer = target.get("offerCode")
    is_paid = str(target.get("priceInclTax")) not in ("0", "0.00")
    is_auto = str(target.get("autoRenewal")) == "Y"
    print(f"CHOSEN offerCode={offer} paid={is_paid} autoRenewal={is_auto}")

    # ===== Step 2a: Y-probe =====
    print("===== STEP 2a: purchaseAddon Y-probe =====")
    y = post_addon(msisdn, offer, is_auto, "Y")
    r = (y or {}).get("result") or {}
    print("Yprobe core:", {k: r.get(k) for k in ("resultCode", "isEligible", "custOrderNo")})
    price = ((r.get("priceInfo") or {}).get("withBalance") or {}).get("totalPriceInclTax")
    print(f"Y-probe price withBalance.totalPriceInclTax={price}")
    if rc_of(y) != "0":
        print("Y-probe rejected; will still try N submit once (info only)")
        price = None

    # ===== Step 2b: N actual submit =====
    print("===== STEP 2b: purchaseAddon N submit =====")
    use_amt = price if (is_paid and price not in (None, "", "0", "0.00")) else None
    n = post_addon(msisdn, offer, is_auto, "N", use_amt)
    rc = rc_of(n)
    print(f"N-submit resultCode={rc}")

    # one fallback: 2041/1043 without payment -> retry with Y-probe price
    if rc in ("2041", "1043") and use_amt is None:
        amt = price if price not in (None, "", "0", "0.00") else "0.00"
        print(f"fallback retry with paymentTxnDtoList amount={amt}")
        n = post_addon(msisdn, offer, is_auto, "N", amt)
        rc = rc_of(n)
        print(f"retry resultCode={rc}")

    final = (n or {}).get("result") or {}
    print(f">>> TC-07 FINAL: {'SUCCESS' if rc == '0' else 'FAIL rc=%s' % rc}")
    print(f"custOrderNo={final.get('custOrderNo')} "
          f"orderItems={final.get('orderItemDtoList')}")
    if rc != "0":
        print(">>> TC-07 DETAIL:", extract_err(n))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
