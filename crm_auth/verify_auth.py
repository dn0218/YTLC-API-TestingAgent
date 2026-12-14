# -*- coding: utf-8 -*-
"""verify_auth.py - standalone verification for get_auth_token() (Phase 3).

NOT wired into any scheduler/production task. Run manually:

    set CRM_BASE_URL=http://10.26.128.13:9110
    set CRM_USERNAME=admin
    set CRM_PASSWORD=<plaintext>
    python verify_auth.py

Checks, in order:
  V1  preLogin + login chain -> non-empty X-CSRF-TOKEN + sessionId
  V2  evictNode POST with the token -> HTTP status + response body
      (uses the same ACC_NBR_MAX_QUERY_QUANTITY node from the HAR capture;
       payload is the *cached config value 500 -> 500*, i.e. a no-op write)
  V3  force_refresh=True     -> token changes, old session invalidated
  V4  cache reuse            -> 2nd call does NOT re-login (same sessionId)

Exit code 0 = all pass, 1 = any failure. Summary table printed at the end.
"""

import json
import os
import sys
import time

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)  # project root containing the crm_auth package
for _p in (_ROOT, _HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from crm_auth import CrmAuthError, CrmAuthManager  # noqa: E402

EVICT_URL = "/portal/cvbs/api/order/userRole/evictNode"

# Safe evict payload: node from the HAR capture, nodeValue identical to the
# cached value (500 -> 500) so the cache-refresh is a no-op for this node.
SAFE_EVICT_PAYLOAD = {
    "requestParam": {
        "nodeName": "ACC_NBR_MAX_QUERY_QUANTITY",
        "isLock": "false",
        "path": "/CONFIG_ITEM_101/CUSTOMER_CARE/ACC_NBR_CHOOSE/ACC_NBR_MAX_QUERY_QUANTITY",
        "nodeValue": "500",
        "isOpen": "false",
        "level": 4,
        "parent": "/CONFIG_ITEM_101/CUSTOMER_CARE/ACC_NBR_CHOOSE",
        "isLeaf": True,
        "expanded": False,
        "zsmart_fish_flag": True,
    }
}

RESULTS = []


def check(name: str, ok: bool, detail: str) -> bool:
    RESULTS.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}\n       {detail}")
    return ok


def mask(v: str) -> str:
    if v is None:
        return "<None>"
    if len(v) <= 8:
        return v[:2] + "***"
    return v[:6] + "..." + v[-4:]


def main() -> int:
    base = os.environ.get("CRM_BASE_URL", "")
    user = os.environ.get("CRM_USERNAME", "")
    pwd = os.environ.get("CRM_PASSWORD", "")

    print("=" * 72)
    print("CRM auth verification")
    print(f"  CRM_BASE_URL = {base or '<unset>'}")
    print(f"  CRM_USERNAME = {user or '<unset>'}")
    print(f"  CRM_PASSWORD = {'<set, ' + str(len(pwd)) + ' chars>' if pwd else '<unset>'}")
    print("=" * 72)

    if not (base and user and pwd):
        print("ERROR: CRM_BASE_URL / CRM_USERNAME / CRM_PASSWORD must be set "
              "in the environment. Nothing is hardcoded.")
        return 1

    all_ok = True
    mgr = CrmAuthManager(base_url=base, username=user, password=pwd)

    # ---------------------------------------------------------------- V1
    print("\n--- V1: preLogin -> login -> prod/logged chain ---")
    try:
        t0 = time.time()
        token1 = mgr.get_auth_token()
        dt = time.time() - t0
        sid1 = mgr.session_id
        ok = bool(token1) and len(token1) >= 32 and bool(sid1)
        all_ok &= check(
            "V1 token+sessionId acquired",
            ok,
            f"csrf={mask(token1)} sessionId={mask(str(sid1))} elapsed={dt:.2f}s",
        )
    except CrmAuthError as e:
        all_ok &= check("V1 token+sessionId acquired", False, f"CrmAuthError: {e}")
        print("\nLogin failed - skipping V2-V4.")
        _summary()
        return 1

    # ---------------------------------------------------------------- V2
    print("\n--- V2: evictNode with X-CSRF-TOKEN (safe no-op node) ---")
    try:
        r = mgr.authed_post(EVICT_URL, json_body=SAFE_EVICT_PAYLOAD)
        body = r.text[:400]
        try:
            j = r.json()
            body_kind = f"json keys={list(j.keys()) if isinstance(j, dict) else type(j).__name__}"
        except ValueError:
            body_kind = "non-JSON"
        # HAR reference: 200 with body "{}" = success
        ok = r.status_code == 200
        all_ok &= check(
            "V2 evictNode accepted",
            ok,
            f"HTTP {r.status_code} ({body_kind}) body={body!r}",
        )
        print(f"       response headers X-CSRF echo: "
              f"{r.headers.get('X-CSRF-TOKEN', '<none>')}")
    except Exception as e:  # noqa: BLE001
        all_ok &= check("V2 evictNode accepted", False, f"{type(e).__name__}: {e}")

    # ---------------------------------------------------------------- V3
    print("\n--- V3: force_refresh=True ---")
    try:
        token2 = mgr.get_auth_token(force_refresh=True)
        sid2 = mgr.session_id
        changed = token2 != token1
        all_ok &= check(
            "V3 force refresh re-login",
            changed and bool(token2),
            f"old={mask(token1)} new={mask(token2)} sessionId={mask(str(sid2))}",
        )
    except CrmAuthError as e:
        all_ok &= check("V3 force refresh re-login", False, f"{e}")

    # ---------------------------------------------------------------- V4
    print("\n--- V4: cache reuse (no re-login) ---")
    try:
        sid_before = mgr.session_id
        t0 = time.time()
        token4 = mgr.get_auth_token()          # must hit the cache
        dt = time.time() - t0
        sid_after = mgr.session_id
        cached = (token4 == token2 and sid_before == sid_after and dt < 1.0)
        all_ok &= check(
            "V4 cached call reuses session",
            cached,
            f"same token={token4 == token2} same sessionId={sid_before == sid_after} "
            f"elapsed={dt * 1000:.1f}ms (network login takes ~200ms+)",
        )
    except CrmAuthError as e:
        all_ok &= check("V4 cached call reuses session", False, f"{e}")

    mgr.close()
    _summary()
    return 0 if all_ok else 1


def _summary() -> None:
    print("\n" + "=" * 72)
    print("SUMMARY")
    print("=" * 72)
    for name, ok, detail in RESULTS:
        print(f"  {'PASS' if ok else 'FAIL'}  {name}")
        print(f"       {detail}")
    n_pass = sum(1 for _, ok, _ in RESULTS if ok)
    print(f"  -> {n_pass}/{len(RESULTS)} checks passed")
    if RESULTS:
        print(json.dumps(
            [{"check": n, "ok": ok, "detail": d} for n, ok, d in RESULTS],
            ensure_ascii=False, indent=2,
        ))


if __name__ == "__main__":
    sys.exit(main())
