# -*- coding: utf-8 -*-
"""从 history.json 提取全部用例的分配与释放记录, 核对 018 号段残留来源。"""
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
H = json.load(open(r"apis\queryMsisdnList\history.json", encoding="utf-8"))
print(f"history 条目数: {len(H)}")
for h in H:
    rid = h.get("case_id")
    alloc = (h.get("request") or {}).get("allocation") or {}
    resp = (h.get("response") or {})
    ms = resp.get("msisdns") or []
    cleanup = h.get("cleanup") or {}
    print(f"- {rid}: alloc_org={alloc.get('org_id')} "
          f"alloc_n={len(alloc.get('msisdns') or [])} "
          f"returned={len(ms)} released={cleanup.get('released')} "
          f"leftover={cleanup.get('t_leftover')}")
    for m in (alloc.get("msisdns") or []):
        if str(m).startswith("018"):
            print(f"    [018 alloc] {m}")
    for m in ms:
        if str(m).startswith("018"):
            print(f"    [018 returned] {m}")
