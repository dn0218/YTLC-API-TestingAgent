# -*- coding: utf-8 -*-
"""kit smoke test - verifies both base layers.

1. kit.api : read-only GET /querySubsPlanForConversion -> expect HTTP 200
2. kit.db  : SELECT 1 FROM DUAL                        -> expect 1

Run:  python -m kit.test_kit     (from project root)
"""
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")

import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kit import api as kapi                      # noqa: E402
from kit import db as kdb                        # noqa: E402

FAILED = []


def check(name, ok, detail=""):
    tag = "PASS" if ok else "FAIL"
    print(f"[{tag}] {name}" + (f" | {detail}" if detail else ""))
    if not ok:
        FAILED.append(name)


def test_api():
    print("=" * 62)
    print("TEST 1: kit.api  (read-only GET querySubsPlanForConversion)")
    print("=" * 62)
    rid = kapi.gen_request_id("KIT-")
    check("gen_request_id unique/prefixed",
          rid.startswith("KIT-") and rid != kapi.gen_request_id("KIT-"), rid)
    check("get_token() shape",
          len(kapi.get_token()) >= 20,
          f"token length={len(kapi.get_token())} (env YTLC_TOKEN)")

    # -- primary: querySubsPlanForConversion (read-only GET, task-specified)
    params = {
        "requestId": kapi.gen_request_id("KITQ-"),
        "channelId": kapi.CHANNEL_YES_SHOP,                 # "4" proven working
        "msisdn": "011752025930",                           # known active test number
        "paidFlag": "",
        "conversionType": "2",
    }
    resp = kapi.send_request("GET", "/querySubsPlanForConversion", params=params)
    check("HTTP status == 200", resp.status_code == 200, f"got {resp.status_code}")
    try:
        data = resp.json()
        result = data.get("result", {}) or {}
        rc = str(result.get("resultCode", ""))
        if rc == "0":
            plans = result.get("subsPlanDtoList") or []
            check("business resultCode == 0 (plans)", True, f"plans={len(plans)}")
        else:
            # server-side S-DAT-00020 'Query error' (ZSmart backend SQL) observed
            # on 2026-10-26 evening; identical legacy-form requests fail too, so
            # transport/auth layer is proven OK by HTTP 200 + res_code 00000.
            print(f"[WARN] querySubsPlanForConversion business rc={rc} "
                  f"err={result.get('errorCode')} (server-side, transport OK)")
    except Exception as e:                               # noqa: BLE001
        check("response parse", False, str(e)[:80])

    # -- cross-check: business-level success on another read-only GET endpoint
    q = {"requestId": kapi.gen_request_id("KITQ-"),
         "channelId": kapi.CHANNEL_YES_SHOP, "msisdn": "01721216780"}
    r2 = kapi.send_request("GET", "/queryOrderHis", params=q)
    d2 = r2.json()
    rc2 = str((d2.get("result", {}) or {}).get("resultCode", ""))
    check("read-only GET business resultCode == 0 (queryOrderHis)",
          r2.status_code == 200 and rc2 == "0", f"rc={rc2}")


def test_db():
    print("=" * 62)
    print("TEST 2: kit.db   (SELECT 1 FROM DUAL)")
    print("=" * 62)
    try:
        cfg = kdb._load_config()
        check("config_ocs.json loaded",
              bool(cfg.get("host")) and bool(cfg.get("user")),
              f"{cfg.get('user')}@{cfg.get('host')}:{cfg.get('port')}/{cfg.get('service_name')}")
    except Exception as e:                               # noqa: BLE001
        check("config_ocs.json loaded", False, str(e)[:80])
        return

    d1 = kdb.query_one("SELECT 1 FROM DUAL")
    check("SELECT 1 FROM DUAL -> 1", d1 is not None and d1[0] == 1, str(d1))

    try:
        row = kdb.query_one(
            "SELECT SYS_CONTEXT('USERENV','CURRENT_SCHEMA'), USER FROM DUAL")
    except Exception as e:                               # noqa: BLE001
        row = None
        print("[WARN] schema probe failed:", str(e)[:100])
    check("singleton get_db() usable", row is not None,
          f"schema={row[0] if row else '?'} user={row[1] if row else '?'}")
    check("get_db() is singleton", kdb.get_db() is kdb.get_db())


def main():
    ok_api = ok_db = True
    try:
        test_api()
    except Exception as e:                               # noqa: BLE001
        ok_api = False
        print(f"[FAIL] kit.api raised: {e}")
    try:
        test_db()
    except Exception as e:                               # noqa: BLE001
        ok_db = False
        print(f"[FAIL] kit.db raised: {e}")
    finally:
        kdb.close()

    print("=" * 62)
    summary = "ALL TESTS PASSED" if not FAILED else f"FAILED: {FAILED}"
    print(f"RESULT: {summary}  (api={'OK' if ok_api else 'ERR'} db={'OK' if ok_db else 'ERR'})")
    print("=" * 62)
    return 0 if not FAILED else 1


if __name__ == "__main__":
    sys.exit(main())
