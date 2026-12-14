# -*- coding: utf-8 -*-
"""Stage-4 verification: import every runbook module and report."""
import io
import importlib
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:\Users\User\Downloads\Apifox agent\_tools\runbooks")

MODS = ["TC01_prepaid", "TC02_postpaid", "TC03_conversion", "TC04_billpayment",
        "TC05_changesim", "TC06_recharge", "TC07_addon",
        "TC0809_conversion_etc", "TC1011_msisdn_term"]

lines = []
fails = 0
for m in MODS:
    try:
        mod = importlib.import_module(m)
        assert callable(getattr(mod, "main", None)), "missing main()"
        # sanity: module really uses kit (refactor check) and not raw requests
        src = open(mod.__file__, encoding="utf-8").read()
        assert "import kit" in src or "from kit" in src, "no kit import"
        assert "import requests" not in src, "raw requests import leaked"
        assert "oracle_conn" not in src, "raw oracle_conn leaked"
        lines.append(f"{m:26s} OK  (uses kit, no raw deps, main={mod.main.__name__})")
    except Exception as e:
        fails += 1
        lines.append(f"{m:26s} FAIL: {type(e).__name__}: {e}")

lines.append("---")
lines.append("ALL 9 RUNBOOKS IMPORT OK" if fails == 0 else f"{fails} FAILURES")
report = "\n".join(lines)
with open(r"C:\Users\User\Downloads\Apifox agent\_tools\runbooks\_import_check.txt",
          "w", encoding="utf-8") as f:
    f.write(report + "\n")
