# -*- coding: utf-8 -*-
"""R2b recon: pin down the channel->org mapping source + dealer-org stock."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
sys.path.insert(0, ".")

from kit.db import query, query_one  # noqa: E402

B = lambda: print()


def sec(t):
    B()
    print(f"== {t} ==")


sec("A. org 113359 everywhere")
for owner in ("CC", "CC2", "POT", "POT2", "CRM", "CRM2"):
    try:
        print(f"   {owner}.BFM_ORG 113359:",
              query(f"SELECT ORG_ID, ORG_CODE, ORG_NAME FROM {owner}.BFM_ORG "
                    f"WHERE ORG_ID = 113359"))
    except Exception as e:
        print(f"   {owner}.BFM_ORG err:", str(e)[:80])
print("   ACC_NBR ORG_ID=113359 all states:",
      query_one("SELECT COUNT(*) FROM CC.ACC_NBR WHERE ORG_ID = 113359"))

sec("B. POT/POT2.BFM_ORG_CHANNEL channel mapping")
for owner in ("POT", "POT2"):
    try:
        cols = query("SELECT column_name FROM all_tab_columns "
                     f"WHERE owner='{owner}' AND table_name='BFM_ORG_CHANNEL' "
                     "ORDER BY column_id")
        print(f"   {owner}.BFM_ORG_CHANNEL cols:", [c[0] for c in cols])
        rows = query(f"SELECT * FROM {owner}.BFM_ORG_CHANNEL "
                     f"WHERE ROWNUM <= 8")
        for r in rows:
            print("     ", r)
    except Exception as e:
        print(f"   {owner} err:", str(e)[:100])

sec("C. X_BFM_ORG_CHANNEL distinct channels")
rows = query("SELECT CHANNEL_ID, COUNT(*) FROM CC.X_BFM_ORG_CHANNEL "
             "GROUP BY CHANNEL_ID ORDER BY 1")
print("   ", rows)
# does channel 4 include org 41668 (YESS second-level) or 49099 (dealer)?
rows = query("SELECT COUNT(*) FROM CC.X_BFM_ORG_CHANNEL "
             "WHERE CHANNEL_ID='4' AND ORG_ID IN (41668, 49099, 41675)")
print("   ch4 rows for 41668/49099/41675:", rows)

sec("D. dealer org stock (any dealer org with A-state numbers)")
rows = query("SELECT COUNT(DISTINCT ORG_ID) FROM CRM.X_DEALER_PROFILE")
print("   distinct dealer orgs:", rows)
rows = query("SELECT DISTINCT CHANNEL_TYPE FROM CRM.X_DEALER_PROFILE")
print("   dealer CHANNEL_TYPEs:", rows)
rows = query(
    "SELECT d.ORG_ID, d.DEALER_CODE, d.BRANCH_CODE, COUNT(*) N "
    "FROM CRM.X_DEALER_PROFILE d "
    "WHERE EXISTS (SELECT 1 FROM CC.ACC_NBR a WHERE a.ORG_ID = d.ORG_ID "
    "AND a.ACC_NBR_STATE='A') "
    "GROUP BY d.ORG_ID, d.DEALER_CODE, d.BRANCH_CODE")
print("   dealer orgs with A-state stock:", rows[:10])

sec("E. MBSC/MOBILE/ENTERPRISE org search (any level)")
rows = query("SELECT ORG_ID, ORG_CODE, ORG_NAME, PARENT_ORG_ID, STATE "
             "FROM CC.BFM_ORG WHERE UPPER(ORG_CODE) LIKE '%MBSC%' "
             "OR UPPER(ORG_NAME) LIKE '%MOBILESELF%' OR ROWNUM <= 20")
print("   MBSC-ish:", rows)
rows = query("SELECT ORG_ID, ORG_CODE, ORG_NAME, PARENT_ORG_ID, STATE "
             "FROM CC.BFM_ORG WHERE UPPER(ORG_CODE) LIKE '%XPORTAL%' "
             "OR UPPER(ORG_NAME) LIKE '%XPRESS%'")
print("   XPORTAL-ish:", rows)

sec("F. stock samples under orgs 1/183/41675")
for org in (1, 183, 41675):
    rows = query("SELECT ACC_NBR, ACC_NBR_STATE, IS_BINDING_FLAG "
                 "FROM CC.ACC_NBR WHERE ORG_ID = :1 AND ACC_NBR_STATE='A' "
                 "AND ROWNUM <= 4", [org])
    print(f"   org {org}:", rows)

sec("G. exact branch lookup for A77820002MN")
rows = query("SELECT ORG_ID, DEALER_CODE, BRANCH_CODE, BRANCH_NAME "
             "FROM CRM.X_DEALER_PROFILE WHERE BRANCH_CODE = 'A77820002MN'")
print("   ", rows)

sec("H. pool 0187 A-state rows (business-like numbers)")
rows = query("SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE, IS_BINDING_FLAG "
             "FROM CC.ACC_NBR WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A' "
             "AND ACC_NBR LIKE '018%'")
print("   ", rows)
B()
print("DONE")
