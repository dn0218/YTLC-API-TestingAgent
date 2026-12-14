# -*- coding: utf-8 -*-
"""R2 matrix recon: fresh ground truth for the business-corrected 6-scenario matrix.

Questions to answer before writing test_scenarios.py:
 1. CC.BFM_ORG second-level orgs under Root(1) + ORG_CODE values (business's mapping mechanism)
 2. CONTACT_CHANNEL codes for channelId 1/2/4/34
 3. orgs whose ORG_CODE matches channel codes (channelId -> org via org_code)
 4. X_BFM_ORG_CHANNEL channel=2 org set + ACC_NBR stock per org/state
 5. Enterprise-OPS (66590) ACC_NBR stock by state
 6. business-cited numbers (0187006932 / 0187003739 / 0183312572) real rows
 7. common pool stock (A / A+unbound), by prefix
 8. identity of stock-bearing orgs (1 / 183 / 41675) + 49099 / 113359
 9. dealer-branch source table + does any branch org hold stock?
10. live repro of the business payload {channelId:2, noOfMsisdn:3, poolFlag:Y}
11. current QUERY_BY_CHANNEL_ID value (restore baseline reference)
"""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
sys.path.insert(0, ".")

from kit.db import query, query_one  # noqa: E402
from kit.api import send_request, gen_request_id  # noqa: E402

B = lambda: print()


def sec(title):
    B()
    print(f"== {title} ==")


sec("1. CC.BFM_ORG second level under Root (PARENT_ORG_ID=1)")
rows = query("SELECT ORG_ID, ORG_CODE, ORG_NAME, STATE FROM CC.BFM_ORG "
             "WHERE PARENT_ORG_ID = 1 ORDER BY ORG_ID")
for r in rows[:50]:
    print("   ", r)
print("   total second-level:", len(rows))

sec("2. CONTACT_CHANNEL rows for channelId 1/2/3/4/24/34")
rows = query("SELECT CONTACT_CHANNEL_ID, CONTACT_CHANNEL_CODE, "
             "CONTACT_CHANNEL_NAME FROM CC.CONTACT_CHANNEL "
             "WHERE CONTACT_CHANNEL_ID IN (1,2,3,4,24,34) ORDER BY 1")
for r in rows:
    print("   ", r)

sec("3. orgs whose ORG_CODE matches channel codes")
rows = query("SELECT ORG_ID, ORG_CODE, ORG_NAME, PARENT_ORG_ID, STATE "
             "FROM CC.BFM_ORG WHERE ORG_CODE IN "
             "('MBSC','YESS','USSP','BP','POS','Enterprise-OPS')")
for r in rows:
    print("   ", r)

sec("4. X_BFM_ORG_CHANNEL channel=2")
rows = query_one("SELECT COUNT(*) FROM CC.X_BFM_ORG_CHANNEL "
                 "WHERE CHANNEL_ID='2' AND SP_ID=101")
print("   mapping rows:", rows)
rows = query("SELECT ORG_ID FROM CC.X_BFM_ORG_CHANNEL "
             "WHERE CHANNEL_ID='2' AND SP_ID=101 AND ROWNUM<=400")
orgs = [r[0] for r in rows]
print("   org count(sampled):", len(orgs), "sample:", orgs[:25])
if orgs:
    ph = ",".join(str(o) for o in orgs)
    rows = query(f"SELECT ORG_ID, ACC_NBR_STATE, COUNT(*) FROM CC.ACC_NBR "
                 f"WHERE ORG_ID IN ({ph}) "
                 f"GROUP BY ORG_ID, ACC_NBR_STATE ORDER BY 3 DESC")
    print("   stock by org/state:", rows[:30])
    has66590 = 66590 in orgs
    print("   66590 in channel-2 org set:", has66590)

sec("5. Enterprise-OPS 66590: ACC_NBR stock by state")
rows = query("SELECT ACC_NBR_STATE, IS_BINDING_FLAG, COUNT(*) "
             "FROM CC.ACC_NBR WHERE ORG_ID = 66590 "
             "GROUP BY ACC_NBR_STATE, IS_BINDING_FLAG")
print("   ", rows)

sec("6. business-cited numbers")
for n in ("0187006932", "0187003739", "0183312572"):
    rows = query("SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE, IS_BINDING_FLAG "
                 "FROM CC.ACC_NBR WHERE ACC_NBR = :1 OR ACC_NBR LIKE :2",
                 [n, n + "%"])
    print(f"   {n} ->", rows[:6])
rows = query("SELECT SUBSTR(ACC_NBR,1,4), ACC_NBR_STATE, COUNT(*) "
             "FROM CC.ACC_NBR WHERE ACC_NBR LIKE '018%' "
             "GROUP BY SUBSTR(ACC_NBR,1,4), ACC_NBR_STATE ORDER BY 1,2")
print("   018x by prefix/state:", rows)

sec("7. common pool stock")
print("   pool A (any binding):",
      query_one("SELECT COUNT(*) FROM CC.ACC_NBR WHERE ORG_ID IS NULL "
                "AND ACC_NBR_STATE='A'"))
print("   pool A unbound:",
      query_one("SELECT COUNT(*) FROM CC.ACC_NBR WHERE ORG_ID IS NULL "
                "AND ACC_NBR_STATE='A' AND IS_BINDING_FLAG='N'"))
rows = query("SELECT SUBSTR(ACC_NBR,1,4), COUNT(*) FROM CC.ACC_NBR "
             "WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A' "
             "GROUP BY SUBSTR(ACC_NBR,1,4) ORDER BY 2 DESC")
print("   pool by prefix:", rows)

sec("8. identity of interesting orgs")
rows = query("SELECT ORG_ID, ORG_CODE, ORG_NAME, PARENT_ORG_ID, STATE "
             "FROM CC.BFM_ORG WHERE ORG_ID IN (1,183,41675,49099,113359,66590) "
             "ORDER BY ORG_ID")
for r in rows:
    print("   ", r)

sec("9. dealer-branch table + branches with stock")
cols = query("SELECT column_name FROM all_tab_columns "
             "WHERE owner='CRM' AND table_name='X_DEALER_PROFILE' "
             "ORDER BY column_id")
print("   X_DEALER_PROFILE cols:", [c[0] for c in cols])
rows = query("SELECT COUNT(*) FROM CRM.X_DEALER_PROFILE")
print("   rows:", rows)
rows = query("SELECT * FROM CRM.X_DEALER_PROFILE WHERE ROWNUM <= 10")
for r in rows:
    print("   ", tuple(str(x)[:40] for x in r))
# is 66590/49099 referenced as dealer org?
rows = query("SELECT * FROM CRM.X_DEALER_PROFILE WHERE ORG_ID IN "
             "(66590,49099,1,183,41675)")
print("   dealer rows for known orgs:", rows)

sec("10. live repro: business payload channelId=2 n=3 pool=Y")
q = {"requestId": gen_request_id("QM"), "noOfMsisdn": "3",
     "commonPoolFlag": "Y", "channelId": "2"}
resp = send_request("GET", "queryMsisdnList", params=q)
try:
    body = resp.json()
except ValueError:
    body = {"_raw": resp.text[:300]}
res = body.get("result") or body
dtos = res.get("msisdnDtoList") or []
print("   resultCode:", res.get("resultCode"), "count:", len(dtos))
returned = []
for d in dtos:
    m = d.get("msisdn")
    row = query_one("SELECT ORG_ID, ACC_NBR_STATE FROM CC.ACC_NBR "
                    "WHERE ACC_NBR = :1", [m])
    print(f"   {m} -> {row}")
    returned.append(m)
if returned:
    from common.data_builder import DataBuilder
    print("   [restore] T->A:", DataBuilder.release_msisdns(returned))

sec("11. current QUERY_BY_CHANNEL_ID")
rows = query("SELECT PARAM_VALUE, SP_ID FROM cc2.config_item_param "
             "WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID'")
print("   ", rows)
B()
print("DONE")
