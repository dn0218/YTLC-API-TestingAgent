# -*- coding: utf-8 -*-
"""查 history 中 SCN-A2 等用例返回的具体号码, 定位 01858/01830 段残留来源。"""
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
H = json.load(open(r"apis\queryMsisdnList\history.json", encoding="utf-8"))
hits = {}
for h in H:
    rid = h.get("case_id")
    resp = (h.get("response") or {})
    ms = resp.get("msisdns") or []
    alloc = (h.get("request") or {}).get("allocation") or {}
    for m in alloc.get("msisdns") or []:
        if str(m).startswith(("018", "011")):
            hits.setdefault(str(m), []).append(f"{rid}:alloc")
    for m in ms:
        if str(m).startswith(("018", "011")):
            hits.setdefault(str(m), []).append(f"{rid}:returned")
cur = ["01858678280", "01858734800", "01858689280", "01858766030",
       "01830213770", "01858735150", "01830411270", "01858757640"]
for m in cur[:8]:
    print(m, "->", hits.get(m, "NOT-IN-HISTORY"))
# 统计 018 段在历史中被接口返回过的号码
returned_018 = [m for m, tags in hits.items() if m.startswith("018")
                and any("returned" in t for t in tags)]
print(f"\n历史中被返回过的 018 号码总数: {len(returned_018)}")
print("样例:", returned_018[:10])
