# -*- coding: utf-8 -*-
"""Fix-attempt: channelId variants + DB-side presence check for the two failing msisdns."""
import sys, os
_ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)
from kit.api import send_request, gen_request_id
from kit.errwin import extract_err
from kit.db import query

print("== A. channel variations on querySubsPlanForConversion ==")
for ch in ("2", "34", "4"):
    q = {"requestId": gen_request_id(), "channelId": ch, "msisdn": "011309484370"}
    d = send_request("GET", "querySubsPlanForConversion", params=q).json()
    r = d.get("result") or {}
    if str(r.get("resultCode")) == "0":
        print(f"ch={ch}: OK count={len(r.get('subsPlanDtoList') or [])}")
    else:
        print(f"ch={ch}: ERR rc={r.get('resultCode')} | {extract_err(d, 50)}")

print("== B. DB presence check (is subscriber data gone?) ==")
try:
    rows = query(
        "SELECT acc_nbr_id, acc_nbr, acc_nbr_state FROM acc_nbr WHERE acc_nbr IN (:1, :2)",
        ["011309484370", "011748498010"])
    for row in rows or []:
        print("acc_nbr:", row)
    if not rows:
        print("acc_nbr: NO ROWS for both msisdns")
except Exception as e:
    print("DB EXC:", type(e).__name__, str(e)[:80])
