# -*- coding: utf-8 -*-
"""定位并释放最后 1 个 T 残留号码。"""
import json
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\Enabling\Apifox agent")
sys.path.insert(0, r"C:\Users\User\Desktop\Enabling\Apifox agent\_tools")
from _tools import mcp_client as mc  # noqa: E402

hist = json.load(open(
    r"C:\Users\User\Desktop\Enabling\Apifox agent\apis\queryMsisdnList"
    r"\history.json", encoding="utf-8"))
msisdns = sorted({m for e in hist if e.get("round") == "R5-MCP"
                  for m in (e.get("response", {}).get("msisdns") or [])})
ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
rows, _ = mc.db_query(
    f"SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE FROM CRM.ACC_NBR "
    f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'", msisdns,
    tag="T残留定位")
print("T 残留:", rows)
bad = [r[0] for r in rows]
if bad:
    ok, d, _ = mc.stock_ops("release_t", msisdns=bad, confirmed=True,
                            tag="终局补释放")
    print("release_t:", json.dumps(d, ensure_ascii=False)[:200])
    row, _ = mc.db_query_one(
        f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ACC_NBR IN ({ph}) "
        f"AND ACC_NBR_STATE='T'", msisdns, tag="补释放后复核")
    print("补释放后 T 残留:", row[0])
