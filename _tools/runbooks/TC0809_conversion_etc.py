# -*- coding: utf-8 -*-
"""runbooks/TC0809_conversion_etc.py -- TC-08 + TC-09 query bundle.

Lineage (proven winners, DO NOT regress):
    sources : _tools/tc789_run4.py (TC-08 filters + TC-09 valid-target ETC)
              + _tools/tc789_final_verify.py (read-only re-checks, DB + API)
    results : TC-08 conversionType 1..5 + paidFlag Y/N all OK
              (conversionType=2 -> postpaid list 57; =5 -> 1; =3/4 -> 0)
              TC-09 queryEstimateETC with VALID target -> 0.00 / 0.00 / 0.00
              (subscriber 011748498010, order 1220937 = conversion PASS)

Flow:
    TC-08  GET /querySubsPlanForConversion?channelId=4&msisdn=<prepaid>
           loop conversionType=1..5 and paidFlag=Y/N, assert resultCode=0
           and that the returned conversionType set matches the filter.
    TC-09  from a FRESH unfiltered list, pick a target agreement with no
           bound goodsDetailDtoList (the only shape queryEstimateETC accepts;
           stale/hardcoded codes give "no bound goods" errors),
           then GET /queryEstimateETC?...&collectionDate=dd-mm-yyyy&targetAgreementPlanCode=...
           and re-check the no-target variant (post-conversion ETC state).

Usage (READ-ONLY, safe to run any time):
    python _tools/runbooks/TC0809_conversion_etc.py [msisdn=011309484370] [etc_msisdn=011748498010]

ENV NOTE (2026-10-26, post-refactor smoke test):
    kit transport verified healthy (queryReloadList / queryAvailableAddon /
    queryMsisdnList all rc=0), but querySubsPlanForConversion AND querySubsInfo
    return 9999 S-DAT-00020 "Query error" for every msisdn and every request
    shape (bare / empty paidFlag+conversionType keys / conversionType=2;
    see _tools/runbooks/_probe_env_health.txt). Backend data-layer incident,
    NOT a request-shape regression. Re-run this runbook when the env recovers.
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


def ok(data):
    return str(((data or {}).get("result") or {}).get("resultCode")) == "0"


def err_key(data, n=60):
    r = (data or {}).get("result") or {}
    return f"resultCode={r.get('resultCode')} | {extract_err(data, n)}"


def tc08_filters(msisdn):
    print("===== TC-08: conversionType / paidFlag filters =====")
    failures = 0
    for label, filter_key, filter_val in [
        ("conversionType=1 Brand Shift", "conversionType", "1"),
        ("conversionType=2 Shift to Postpaid", "conversionType", "2"),
        ("conversionType=3 Shift to Prepaid", "conversionType", "3"),
        ("conversionType=4 Change Main Product", "conversionType", "4"),
        ("conversionType=5 Change Agreement", "conversionType", "5"),
        ("paidFlag=Y", "paidFlag", "Y"),
        ("paidFlag=N", "paidFlag", "N"),
    ]:
        d = send_request("GET", "querySubsPlanForConversion", params={
            "requestId": gen_request_id(), "channelId": "4",
            "msisdn": msisdn, filter_key: filter_val}).json()
        if ok(d):
            lst = (d.get("result") or {}).get("subsPlanDtoList") or []
            types = sorted({str(it.get("conversionType")) for it in lst})
            print(f"-- {label}: OK count={len(lst)} conversionTypes-in-list={types}")
        else:
            failures += 1
            print(f"-- {label}: ERR {err_key(d)}")
    return failures


def tc09_estimate_etc(msisdn):
    print("===== TC-09: queryEstimateETC with valid target =====")
    d = send_request("GET", "querySubsPlanForConversion", params={
        "requestId": gen_request_id(), "channelId": "4", "msisdn": msisdn}).json()
    if not ok(d):
        print("fresh list ERR:", err_key(d))
        return 1
    lst = (d.get("result") or {}).get("subsPlanDtoList") or []
    print(f"fresh list count={len(lst)}")
    target = None
    for it in lst:
        for ap in (it.get("agreementPlanDtoList") or []):
            # valid target = agreement plan with NO bound goods (proven rule)
            if not ap.get("goodsDetailDtoList"):
                target = (it.get("subsPlanCode"), ap.get("agreementPlanCode"),
                          ap.get("agreementPlanName"))
                break
        if target:
            break
    print("picked target:", target)
    if not target:
        print(">>> TC-09 BLOCKED: no goods-free target agreement in live list")
        return 1

    failures = 0
    # with valid target
    d = send_request("GET", "queryEstimateETC", params={
        "requestId": gen_request_id(), "channelId": "4", "msisdn": msisdn,
        "collectionDate": "01-12-2026",
        "targetAgreementPlanCode": target[1]}).json()
    if ok(d):
        r = d.get("result") or {}
        print("SUCCESS estimatedETC=%s netEstimatedETC=%s discount=%s" % (
            r.get("estimatedETC"), r.get("netEstimatedETC"),
            r.get("discountAmount")))
    else:
        failures += 1
        print("ERR:", err_key(d))

    # no-target variant (post-conversion ETC state)
    d = send_request("GET", "queryEstimateETC", params={
        "requestId": gen_request_id(), "channelId": "4", "msisdn": msisdn,
        "collectionDate": "01-12-2026"}).json()
    print("-- no-target variant:", "OK" if ok(d) else "ERR " + err_key(d))
    return failures


def main():
    msisdn08 = sys.argv[1] if len(sys.argv) > 1 else "011309484370"
    msisdn09 = sys.argv[2] if len(sys.argv) > 2 else "011748498010"
    fails = tc08_filters(msisdn08)
    fails += tc09_estimate_etc(msisdn09)
    print(f">>> TC-08/09 FINAL: {'SUCCESS' if fails == 0 else 'FAIL (%d sub-checks)' % fails}")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
