# -*- coding: utf-8 -*-
"""Step3 收尾: 环境清理零残留复核 (全部经 MCP 只读通道)。"""
import json
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\Enabling\Apifox agent")
sys.path.insert(0, r"C:\Users\User\Desktop\Enabling\Apifox agent\_tools")
from _tools import mcp_client as mc  # noqa: E402

R = {}

# 1) 配置已还原基线
row, _ = mc.db_query_one(
    "SELECT PARAM_VALUE FROM cc2.config_item_param "
    "WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID' AND SP_ID=101",
    tag="清理复核:配置")
R["config"] = row[0]
print("QUERY_BY_CHANNEL_ID =", row[0])

# 2) 台账零未还原
ok, d, _ = mc.stock_ops("ledger", tag="清理复核:台账")
ledger = d.get("ledger", [])
pending = [e for e in ledger if not e.get("reverted")]
R["ledger_pending"] = pending
print("台账未还原项:", pending or "无")

# 3) 划拨组织残留 (41668/63656 的 011 段测试划拨号应为 0; 自然 018x 保留)
row, _ = mc.db_query_one(
    "SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID IN (41668, 63656) "
    "AND ACC_NBR LIKE '011170%' AND ACC_NBR_STATE='A'",
    tag="清理复核:011段划拨残留")
R["alloc_residue_011"] = row[0]
print("011 段测试划拨残留 (41668/63656):", row[0])

# 4) 本轮返回过的号码 T 状态残留 (从 history R5-MCP 提取)
hist = json.load(open(
    r"C:\Users\User\Desktop\Enabling\Apifox agent\apis\queryMsisdnList"
    r"\history.json", encoding="utf-8"))
msisdns = sorted({m for e in hist if e.get("round") == "R5-MCP"
                  for m in (e.get("response", {}).get("msisdns") or [])})
print(f"本轮返回号码数: {len(msisdns)}")
if msisdns:
    ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
    row, _ = mc.db_query_one(
        f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ACC_NBR IN ({ph}) "
        f"AND ACC_NBR_STATE='T'", msisdns, tag="清理复核:T残留")
    R["t_residue"] = row[0]
    print("本轮号码 T 状态残留:", row[0])

# 5) 三 schema 一致性抽查
for sch in ("CC", "CC2", "CRM"):
    row, _ = mc.db_query_one(
        f"SELECT COUNT(*) FROM {sch}.ACC_NBR WHERE ORG_ID IN (41668, 63656) "
        f"AND ACC_NBR LIKE '011170%'", tag=f"清理复核:{sch}组织残留")
    R[f"org_residue_{sch}"] = row[0]
    print(f"{sch} 41668/63656 011段组织归属行:", row[0])

json.dump(R, open(r"C:\Users\User\Desktop\Enabling\Apifox agent\_tools"
                  r"\step3_cleanup.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
print("== 清理复核结果 -> _tools/step3_cleanup.json")
print("ZERO_RESIDUE" if (not R.get("ledger_pending")
                         and R.get("alloc_residue_011") == 0
                         and R.get("t_residue", 0) == 0) else "RESIDUE_FOUND")
