# -*- coding: utf-8 -*-
"""Step1: 通过 MCP Server 摸底真实测试数据与配置/接口定义。

全部动作为只读 (openapi_lookup / db_schema_discover / db_query),
每次调用经 _tools/mcp_client.py 记入 _tools/mcp_calls_log.jsonl。
"""
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\Enabling\Apifox agent")
from _tools import mcp_client as mc  # noqa: E402

R = {}

# ---- 1. openapi_lookup: queryMsisdnList 契约 ------------------------------
d, _ = mc.openapi_lookup(path="queryMsisdnList", tag="契约:queryMsisdnList")
ops = d.get("operations", [])
R["api_contract"] = {
    "total": d.get("total"),
    "method": ops[0]["method"] if ops else None,
    "auth_type": ops[0].get("auth_type") if ops else None,
    "preconditions": ops[0].get("preconditions") if ops else None,
    "related_tables": ops[0].get("related_tables") if ops else None,
    "access_mode": ops[0].get("access_mode") if ops else None,
    "summary": ops[0].get("summary") if ops else None,
}
print("  契约:", R["api_contract"])

# ---- 2. db_schema_discover: 核心表结构 -------------------------------------
for t in ("ACC_NBR", "BFM_ORG", "CONTACT_CHANNEL", "CONFIG_ITEM_PARAM"):
    d, _ = mc.schema_discover(table=t, tag=f"表结构:{t}")
    R[f"schema_{t}"] = {
        "owners": d.get("owners"),
        "col_count": len(d.get("columns", [])),
        "columns": [c["name"] for c in d.get("columns", [])[:24]],
    }

# ---- 3. 配置基线 QUERY_BY_CHANNEL_ID --------------------------------------
val, _ = mc.config_get(tag="配置基线:QUERY_BY_CHANNEL_ID")
R["config_baseline"] = val
print("  配置基线:", val)

# ---- 4. 渠道映射: channelId -> CONTACT_CHANNEL -> BFM_ORG ------------------
rows, _ = mc.db_query(
    "SELECT cch.CONTACT_CHANNEL_ID, cch.CONTACT_CHANNEL_CODE, bo.ORG_ID, "
    "bo.ORG_NAME, bo.ORG_CODE, bo.PARENT_ORG_ID "
    "FROM CC.CONTACT_CHANNEL cch LEFT JOIN CC.BFM_ORG bo "
    "ON bo.ORG_CODE = cch.CONTACT_CHANNEL_CODE "
    "ORDER BY cch.CONTACT_CHANNEL_ID",
    tag="渠道映射:CONTACT_CHANNEL×BFM_ORG", max_rows=40)
R["channel_map"] = [list(r) for r in rows]
print("  渠道映射 rows:", len(rows))

# CC2/CRM 侧映射核对 (服务实际读哪个 schema 的映射)
rows2, _ = mc.db_query(
    "SELECT cch.CONTACT_CHANNEL_ID, cch.CONTACT_CHANNEL_CODE, bo.ORG_ID, "
    "bo.ORG_NAME, bo.ORG_CODE "
    "FROM CC2.CONTACT_CHANNEL cch LEFT JOIN CC2.BFM_ORG bo "
    "ON bo.ORG_CODE = cch.CONTACT_CHANNEL_CODE "
    "WHERE cch.CONTACT_CHANNEL_CODE IN ('2','4','24')",
    tag="渠道映射核对:CC2", max_rows=20)
rows3, _ = mc.db_query(
    "SELECT cch.CONTACT_CHANNEL_ID, cch.CONTACT_CHANNEL_CODE, bo.ORG_ID, "
    "bo.ORG_NAME, bo.ORG_CODE "
    "FROM CRM.CONTACT_CHANNEL cch LEFT JOIN CRM.BFM_ORG bo "
    "ON bo.ORG_CODE = cch.CONTACT_CHANNEL_CODE "
    "WHERE cch.CONTACT_CHANNEL_CODE IN ('2','4','24')",
    tag="渠道映射核对:CRM", max_rows=20)
R["channel_map_cc2"] = [list(r) for r in rows2]
R["channel_map_crm"] = [list(r) for r in rows3]

# ---- 5. channelId=2 / Enterprise-OPS 画像 (现场基准) -----------------------
rows, _ = mc.db_query(
    "SELECT ORG_ID, ORG_NAME, ORG_CODE, PARENT_ORG_ID FROM CC.BFM_ORG "
    "WHERE ORG_NAME='Enterprise-OPS' OR ORG_ID IN (113359)",
    tag="组织画像:Enterprise-OPS", max_rows=10)
R["org_enterprise_ops"] = [list(r) for r in rows]

for sch in ("CC", "CC2", "CRM"):
    rows, _ = mc.db_query(
        f"SELECT ORG_ID, COUNT(*) FROM {sch}.ACC_NBR "
        f"WHERE ORG_ID IN (SELECT ORG_ID FROM {sch}.BFM_ORG "
        f"WHERE ORG_NAME='Enterprise-OPS') AND ACC_NBR_STATE='A' "
        f"GROUP BY ORG_ID",
        tag=f"库存:Enterprise-OPS@{sch}", max_rows=10)
    R[f"eops_stock_{sch}"] = [list(r) for r in rows]
    print(f"  Enterprise-OPS@{sch}:", R[f"eops_stock_{sch}"])

# 基准样例号码 0187006932 / 0187003739 画像
rows, _ = mc.db_query(
    "SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE, IS_BINDING_FLAG FROM CC.ACC_NBR "
    "WHERE ACC_NBR IN ('0187006932','0187003739','0183312572')",
    tag="基准样例号码画像", max_rows=10)
R["sample_msisdns"] = [list(r) for r in rows]
print("  样例号码:", R["sample_msisdns"])

# ---- 6. dealer 网点库存探查: A77820002MN -> org 63656 ----------------------
rows, _ = mc.db_query(
    "SELECT ORG_ID, ORG_NAME, ORG_CODE, PARENT_ORG_ID FROM CC.BFM_ORG "
    "WHERE ORG_ID=63656 OR ORG_CODE='A77820002MN'",
    tag="网点:63656/A77820002MN", max_rows=10)
R["dealer_org"] = [list(r) for r in rows]
print("  dealer_org:", R["dealer_org"])

for sch in ("CC", "CC2", "CRM"):
    row, _ = mc.db_query_one(
        f"SELECT COUNT(*) FROM {sch}.ACC_NBR WHERE ORG_ID=63656 "
        f"AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
        f"IS_BINDING_FLAG='N')",
        tag=f"网点A库存@{sch}")
    R[f"dealer_stock_{sch}"] = row[0]
    print(f"  dealer(63656) A状态库存 @{sch}: {row[0]}")

# 备选网点扫描: 第二层渠道 org 下还有哪些有库存的子网点 (给 A2/B 场景备胎)
rows, _ = mc.db_query(
    "SELECT b.ORG_ID, b.ORG_NAME, b.ORG_CODE, b.PARENT_ORG_ID, "
    "       (SELECT COUNT(*) FROM CC.ACC_NBR a WHERE a.ORG_ID=b.ORG_ID "
    "        AND a.ACC_NBR_STATE='A' AND (a.IS_BINDING_FLAG IS NULL "
    "        OR a.IS_BINDING_FLAG='N')) AS STOCK_A "
    "FROM CC.BFM_ORG b WHERE b.PARENT_ORG_ID IN (41668,41670) "
    "AND b.ORG_ID IN (SELECT ORG_ID FROM CC.ACC_NBR "
    "WHERE ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
    "IS_BINDING_FLAG='N') AND ROWNUM<=99999)",
    tag="备胎网点扫描:渠道子层", max_rows=15)
R["alt_dealers"] = [list(r) for r in rows]
print("  备胎网点:", R["alt_dealers"])

# ---- 7. 公共池体量 ---------------------------------------------------------
for sch, cond in (("CC", ""), ("CC2", ""), ("CRM", "")):
    row, _ = mc.db_query_one(
        f"SELECT COUNT(*) FROM {sch}.ACC_NBR WHERE ORG_ID IS NULL "
        f"AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
        f"IS_BINDING_FLAG='N'){cond}",
        tag=f"公共池体量@{sch}")
    R[f"pool_{sch}"] = row[0]
    print(f"  公共池 @{sch}: {row[0]}")

# 号段分布 (划拨/出号段核实, 供 X 场景)
rows, _ = mc.db_query(
    "SELECT SUBSTR(ACC_NBR,1,3) SEG, COUNT(*) FROM CRM.ACC_NBR "
    "WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A' AND "
    "(IS_BINDING_FLAG IS NULL OR IS_BINDING_FLAG='N') "
    "GROUP BY SUBSTR(ACC_NBR,1,3) ORDER BY 2 DESC",
    tag="公共池号段分布:CRM", max_rows=15)
R["pool_segments"] = [list(r) for r in rows]
print("  号段分布:", R["pool_segments"])

import json
json.dump(R, open(r"C:\Users\User\Desktop\Enabling\Apifox agent"
                  r"\_tools\step1_recon.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
mc.dump_summary()
print("== Step1 摸底完成, 结果 -> _tools/step1_recon.json")
