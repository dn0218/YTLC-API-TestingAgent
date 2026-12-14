# -*- coding: utf-8 -*-
"""Residue check after the matrix rerun."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
sys.path.insert(0, ".")

from kit.db import query_one  # noqa: E402
from common.db_helper import get_query_by_channel_id  # noqa: E402

print("config =", get_query_by_channel_id())
for sch in ("CC", "CC2", "CRM"):
    n = query_one(f"SELECT COUNT(*) FROM {sch}.ACC_NBR "
                  f"WHERE ORG_ID IN (41668,63656) AND ACC_NBR LIKE '011%'")[0]
    print(sch, "org residue (41668/63656, 011x):", n)
ms = ("011101418190", "011170010190", "011170010300")
ph = ",".join(f":{i+1}" for i in range(len(ms)))
for sch in ("CC", "CC2", "CRM"):
    n = query_one(f"SELECT COUNT(*) FROM {sch}.ACC_NBR "
                  f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'", list(ms))[0]
    print(sch, "T residue (3 alloc numbers):", n)
print("DONE")
