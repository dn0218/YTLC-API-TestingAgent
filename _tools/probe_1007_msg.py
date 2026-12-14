# -*- coding: utf-8 -*-
"""Probe the 1007 error on channelId=2 + dealerBranchCode combo."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
sys.path.insert(0, ".")

from kit.api import send_request, gen_request_id  # noqa: E402

for ch, dealer in (("2", "A77820002MN"), ("2", None), ("4", "A77820002MN"),
                   ("1", "A77820002MN"), ("24", "A77820002MN"),
                   ("999", "A77820002MN"), ("2", "A01050001CC")):
    q = {"requestId": gen_request_id("QM"), "noOfMsisdn": "3",
         "commonPoolFlag": "Y", "channelId": ch}
    if dealer:
        q["dealerBranchCode"] = dealer
    resp = send_request("GET", "queryMsisdnList", params=q)
    try:
        body = resp.json()
    except ValueError:
        body = {"_raw": resp.text[:200]}
    res = body.get("result") or {}
    n = len(res.get("msisdnDtoList") or [])
    print(f"ch={ch!r:5} dealer={str(dealer):14} -> rc={res.get('resultCode')} "
          f"msg={res.get('resultMsg')} count={n}")
print("DONE")
