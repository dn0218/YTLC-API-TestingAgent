# -*- coding: utf-8 -*-
"""终局补释放 (定格重跑后的 T 残留清扫)。"""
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
# 分批 (release_t 上限 50)
for i in range(0, len(msisdns), 50):
    batch = msisdns[i:i + 50]
    ph = ",".join(f":{j+1}" for j in range(len(batch)))
    rows, _ = mc.db_query(
        f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ACC_NBR IN ({ph}) "
        f"AND ACC_NBR_STATE='T'", batch, tag=f"终局T核查@{i}")
    n = rows[0][0]
    if n:
        ok, d, _ = mc.stock_ops("release_t", msisdns=batch, confirmed=True,
                                tag=f"终局T补释放@{i}")
        print(f"batch {i}: T={n} -> released {d.get('released_updates')}")
    else:
        print(f"batch {i}: T=0")
# 复核
total_t = 0
for i in range(0, len(msisdns), 50):
    batch = msisdns[i:i + 50]
    ph = ",".join(f":{j+1}" for j in range(len(batch)))
    rows, _ = mc.db_query(
        f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ACC_NBR IN ({ph}) "
        f"AND ACC_NBR_STATE='T'", batch, tag=f"终局T复核@{i}")
    total_t += rows[0][0]
print("final T residue:", total_t)
