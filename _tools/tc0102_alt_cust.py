# -*- coding: utf-8 -*-
"""Wrapper: reuse proven runbook build_body, swap custCode (2064 quota unblock).

Usage:
    python _tools/tc0102_alt_cust.py <runbook.py> <custCode> [plan] [amount]
"""
import os
import sys
import json
import importlib.util

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

if hasattr(sys.stdout, "buffer") and \
        getattr(sys.stdout, "encoding", "").lower() not in ("utf-8", "utf8"):
    import io
    _prev = sys.stdout
    sys.stdout = io.TextIOWrapper(_prev.buffer, encoding="utf-8",
                                  errors="replace", line_buffering=True)

rb_name = sys.argv[1]
cust_code = sys.argv[2]
plan = sys.argv[3] if len(sys.argv) > 3 else None
amount = sys.argv[4] if len(sys.argv) > 4 else None

spec = importlib.util.spec_from_file_location("rb", os.path.join(_ROOT, "_tools", "runbooks", rb_name))
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)

# defaults: proven golden params (brain: TC01=100044/49.00, TC02=101442/50.90)
_GOLDEN = {
    "TC01_prepaid.py": ("100044", "49.00"),
    "TC02_postpaid.py": ("101442", "50.90"),
}
_g = _GOLDEN.get(rb_name, ("100044", "49.00"))
plan = plan or _g[0]
amount = amount or _g[1]

body = rb.build_body(plan, amount)
body["custCode"] = cust_code

print(f"[alt-cust] {rb_name} custCode={cust_code} plan={plan} amount={amount}")

from kit.api import send_request
from kit.errwin import extract_err

resp = send_request("POST", "newConnection", json=body)
try:
    data = resp.json()
except Exception:
    print("NON-JSON:", extract_err(resp.text))
    sys.exit(1)

res = data.get("result") or {}
rc = str(res.get("resultCode", ""))
print(f"resultCode={rc} custOrderNo={res.get('custOrderNo')} orderItemNo={res.get('orderItemNo')}")
if rc == "0":
    print("MSISDN:", res.get("msisdn"), "simICCID:", res.get("simICCID"))
    print(">>> SUCCESS custOrderNo =", res.get("custOrderNo"))
    # persist full response as evidence
    out = os.path.join(_ROOT, "_tools", f"alt_resp_{res.get('custOrderNo')}.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print("evidence:", out)
    sys.exit(0)

err = str(res.get("errorMsg") or "")
print(">>> FAIL:", extract_err(data))
if "qryFeeTotal" in err:
    import re
    m = re.search(r"qryFeeTotal is ([\d.]+)", err)
    if m:
        print(f">>> RERUN WITH amount={m.group(1)}")
sys.exit(1)
