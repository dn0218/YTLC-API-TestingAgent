# -*- coding: utf-8 -*-
"""runbooks/TC1011_msisdn_term.py -- TC-10 changeMsisdn + TC-11 termination.

Lineage (proven winners, DO NOT regress):
    TC-10 source : _tools/reserve_change.py + success record in
                   _tools/tc10_results.txt / v26_prerollback/TC-10-11_测试报告.md
    TC-10 result : custOrderNo=1220948 (C), acc_nbr 011614820300 -> T,
                   011302854840 -> C; /querySubsInfo confirmed plan carried over
    TC-11 source : _tools/tc11_actual.py (+ eligibleCheck=Y probe from tc11_test.py)
    TC-11 result : custOrderNo=1220955 (G=processing, async termination accepted)

Hard-won prescriptions encoded here:
    TC-10:
    - newMsisdn MUST be reserved first: POST /reserveMsisdn, number taken from
      GET /queryMsisdnList?noOfMsisdn=N&commonPoolFlag=Y
      (DB acc_nbr_state='A' alone is NOT enough -> resultCode=1011)
    - dealerBranchCode MUST be omitted (any value -> 1003 00036)
    - operationType=1 = change with new msisdn; missing fields -> 1001
    - channelId=4 works; 24 returns 1019 when a duplicate pending order exists
    TC-11:
    - eligibleCheck=Y is CHECK-ONLY (custOrderNo=null); real termination =N
    - terminationType=1; prepaid target gives 9999; unknown msisdn 2035
    - order goes G (processing) -> C (completed) asynchronously

Usage:
    python _tools/runbooks/TC1011_msisdn_term.py tc10 [src=011614820300]
    python _tools/runbooks/TC1011_msisdn_term.py tc11 [msisdn=01721216780]
    python _tools/runbooks/TC1011_msisdn_term.py tc11-check [msisdn=...]   # Y-probe only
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


def post(path, body):
    resp = send_request("POST", path, json=body)
    try:
        return resp.json()
    except Exception:
        return {"http_error": extract_err(resp.text)}


# ------------------------------------------------------------------ TC-10
def pick_and_reserve_new_msisdn():
    """queryMsisdnList (common pool) -> reserveMsisdn -> return the number."""
    d = send_request("GET", "queryMsisdnList", params={
        "requestId": gen_request_id("GA"), "channelId": "4",
        "noOfMsisdn": "3", "commonPoolFlag": "Y"}).json()
    lst = ((d.get("result") or {}).get("msisdnDtoList")) or []
    cands = [x["msisdn"] for x in lst if x.get("msisdn")]
    print("queryMsisdnList candidates:", cands)
    if not cands:
        return None
    new = cands[0]
    r = post("reserveMsisdn", {"requestId": gen_request_id("RS"),
                               "channelId": "4", "msisdn": new})
    rc = str(((r.get("result") or {}).get("resultCode", "")))
    print(f"[reserveMsisdn {new}] resultCode={rc}")
    if rc != "0":
        return None
    return new


def run_tc10(src_msisdn):
    print("===== TC-10: reserve -> changeMsisdn =====")
    new = pick_and_reserve_new_msisdn()
    if not new:
        print(">>> TC-10 BLOCKED: no reservable msisdn from common pool")
        return 1
    body = {"requestId": gen_request_id("RC"), "channelId": "4",
            "operationType": "1",
            "msisdnInfoDtoList": [{"msisdn": src_msisdn, "newMsisdn": new}]}
    r = post("changeMsisdn", body)
    res = r.get("result") or {}
    rc = str(res.get("resultCode", ""))
    print(f">>> TC-10 FINAL: {'SUCCESS' if rc == '0' else 'FAIL rc=%s' % rc}")
    print(f"custOrderNo={res.get('custOrderNo')} orderItems={res.get('orderItemDtoList')}")
    # business confirmation on the new number (read-only)
    if rc == "0":
        d = send_request("GET", "querySubsInfo", params={
            "requestId": gen_request_id("CF"), "channelId": "4",
            "msisdn": new}).json()
        info = d.get("result") or {}
        print(f"[querySubsInfo {new}] plan={info.get('agreementPlanName')} "
              f"status={info.get('subsStatus') or info.get('status')}")
        return 0
    print(">>> TC-10 DETAIL:", extract_err(r))
    return 1


# ------------------------------------------------------------------ TC-11
def run_tc11(msisdn, check_only=False):
    label = "CHECK (eligibleCheck=Y)" if check_only else "ACTUAL (eligibleCheck=N)"
    print(f"===== TC-11 termination {label} on {msisdn} =====")
    body = {"requestId": gen_request_id("T11"), "channelId": "4",
            "msisdn": msisdn, "terminationType": "1",
            "eligibleCheck": "Y" if check_only else "N",
            "orderReasonCode": "",
            "orderComments": "Sanity rollback test TC-11"}
    r = post("termination", body)
    res = r.get("result") or {}
    rc = str(res.get("resultCode", ""))
    if check_only:
        okc = rc == "0" and res.get("custOrderNo") in (None, "")
        print(f">>> TC-11 CHECK: {'PASS' if okc else 'FAIL'} "
              f"rc={rc} custOrderNo={res.get('custOrderNo')} "
              f"isEligible={res.get('isEligible')}")
        return 0 if okc else 1
    print(f">>> TC-11 FINAL: {'SUCCESS' if rc == '0' else 'FAIL rc=%s' % rc}")
    print(f"custOrderNo={res.get('custOrderNo')} orderItems={res.get('orderItemDtoList')}")
    if rc != "0":
        print(">>> TC-11 DETAIL:", extract_err(r))
        return 1
    print("NOTE: termination is async (order G -> C); re-check /queryOrderHis later.")
    return 0


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "tc10"
    arg = sys.argv[2] if len(sys.argv) > 2 else None
    if mode == "tc10":
        return run_tc10(arg or "011614820300")
    if mode == "tc11":
        return run_tc11(arg or "01721216780", check_only=False)
    if mode == "tc11-check":
        return run_tc11(arg or "01721216780", check_only=True)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
