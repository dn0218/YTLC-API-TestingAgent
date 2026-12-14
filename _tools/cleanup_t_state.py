# -*- coding: utf-8 -*-
"""Targeted cleanup: release ONLY msisdns recorded in queryMsisdnList history
(the R2 matrix rerun) - never bulk-touch the environment's T-state sea."""
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
sys.path.insert(0, ".")

from kit.db import query, execute  # noqa: E402

with open(r"apis\queryMsisdnList\history.json", encoding="utf-8") as f:
    entries = json.load(f)

# this rerun = entries whose case_id starts with SCN- and notes mention matrix
targets = set()
for e in entries:
    if str(e.get("case_id", "")).startswith("SCN-"):
        for m in (e.get("response", {}).get("msisdns") or []):
            if m:
                targets.add(m)
print("targeted msisdns:", sorted(targets))

for m in sorted(targets):
    row = []
    for sch in ("CC", "CC2", "CRM"):
        try:
            st = query(f"SELECT ACC_NBR_STATE FROM {sch}.ACC_NBR "
                       f"WHERE ACC_NBR=:1", [m])
            stv = st[0][0] if st else "-"
            if stv == "T":
                execute(f"UPDATE {sch}.ACC_NBR SET ACC_NBR_STATE='A' "
                        f"WHERE ACC_NBR=:1 AND ACC_NBR_STATE='T'", [m])
            row.append(f"{sch}={stv}")
        except Exception as e:
            row.append(f"{sch}=ERR")
    print(f"   {m}: {' '.join(row)}")

# org_id residue check (any allocation leftovers among targets' schema rows)
for sch in ("CC", "CC2", "CRM"):
    try:
        n = query(f"SELECT COUNT(*) FROM {sch}.ACC_NBR WHERE ORG_ID IN "
                  f"(41668, 63656) AND ACC_NBR LIKE '011%'")[0][0]
        print(f"{sch} residue org 41668/63656 (011x):", n)
    except Exception as e:
        print(sch, "residue err:", str(e)[:80])
print("DONE")
