# -*- coding: utf-8 -*-
"""Diagnostic wrapper: reuses runbook build_body + kit.api to print FULL error.
Usage: python _tools/diag_tc01.py <plan> <amount>
"""
import os
import sys
import json

_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

sys.path.insert(0, os.path.join(_ROOT, "_tools", "runbooks"))

if hasattr(sys.stdout, "buffer") and \
        getattr(sys.stdout, "encoding", "").lower() not in ("utf-8", "utf8"):
    import io
    _prev = sys.stdout
    sys.stdout = io.TextIOWrapper(_prev.buffer, encoding="utf-8",
                                  errors="replace", line_buffering=True)

import importlib.util

spec = importlib.util.spec_from_file_location(
    "rb", os.path.join(_ROOT, "_tools", "runbooks", sys.argv[3] if len(sys.argv) > 3 else "TC01_prepaid.py"))
rb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rb)

from kit.api import send_request

plan = sys.argv[1] if len(sys.argv) > 1 else "100044"
amount = sys.argv[2] if len(sys.argv) > 2 else "49.00"

body = rb.build_body(plan, amount)
resp = send_request("POST", "newConnection", json=body)
print("=" * 60)
print("FULL RESPONSE:")
try:
    print(json.dumps(resp.json(), indent=2, ensure_ascii=False))
except Exception:
    print(resp.text)
