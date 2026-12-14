# -*- coding: utf-8 -*-
"""R6: full object census for ACC_NBR + config param divergence CC vs CC2."""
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


sec("1. ALL objects named ACC_NBR (owner + type)")
rows = query("SELECT owner, object_type, object_id FROM all_objects "
             "WHERE object_name = 'ACC_NBR' ORDER BY owner")
for r in rows:
    print("   ", r)

sec("2. is CC2.ACC_NBR a view? where does it point")
rows = query("SELECT owner, view_name, TEXT_LENGTH FROM all_views "
             "WHERE view_name = 'ACC_NBR'")
print("   views:", rows)
for owner, _, _ in rows:
    txt = query_one(f"SELECT SUBSTR(TEXT,1,600) FROM all_views "
                    f"WHERE owner='{owner}' AND view_name='ACC_NBR'")
    print(f"   {owner} view text:", txt)

sec("3. CRM.ACC_NBR stock profile (if exists)")
try:
    print("   total:", query_one("SELECT COUNT(*) FROM CRM.ACC_NBR"))
    print("   by state:", query("SELECT ACC_NBR_STATE, COUNT(*) "
                                "FROM CRM.ACC_NBR GROUP BY ACC_NBR_STATE"))
    print("   org 63656:", query_one("SELECT COUNT(*) FROM CRM.ACC_NBR "
                                     "WHERE ORG_ID=63656"))
    print("   pool A:", query_one("SELECT COUNT(*) FROM CRM.ACC_NBR "
                                  "WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A'"))
except Exception as e:
    print("   CRM.ACC_NBR err:", str(e)[:120])

sec("4. CONFIG_ITEM_PARAM divergence: CC vs CC2")
for sch in ("CC", "CC2"):
    try:
        rows = query(f"SELECT PARAM_CODE, PARAM_VALUE, SP_ID FROM "
                     f"{sch}.CONFIG_ITEM_PARAM "
                     f"WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID'")
        print(f"   {sch}:", rows)
    except Exception as e:
        print(f"   {sch} err:", str(e)[:100])

sec("5. last-captured binds of the 3 candidate SQLs (fresh look)")
try:
    rows = query("SELECT SQL_ID, NAME, POSITION, VALUE_STRING, "
                 "LAST_CAPTURED FROM V$SQL_BIND_CAPTURE "
                 "WHERE SQL_ID IN ('16gtg8h6s5wm1','1m0f0qtpsz7xm',"
                 "'ckw084pz96t5m') ORDER BY LAST_CAPTURED DESC")
    for r in rows[:12]:
        print("   ", r)
except Exception as e:
    print("   err:", str(e)[:100])

sec("6. any T-state 011x numbers in CRM.ACC_NBR (recent live locks)?")
try:
    rows = query("SELECT ACC_NBR, ORG_ID FROM CRM.ACC_NBR "
                 "WHERE ACC_NBR_STATE='T' AND ACC_NBR LIKE '011%' "
                 "AND ROWNUM <= 8")
    print("   ", rows)
except Exception as e:
    print("   err:", str(e)[:100])
B()
print("DONE")
