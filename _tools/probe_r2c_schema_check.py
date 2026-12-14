# -*- coding: utf-8 -*-
"""R2c recon: WHICH schema does the live queryMsisdnList actually use?

Decisive questions:
 1. CC2.ACC_NBR exists? org 113359 stock by state? business samples there?
 2. numbers returned by live repro this round (T-locked in CC) - state in CC2?
 3. channel-2 mapping in CC2 family (X_BFM_ORG_CHANNEL / BFM_ORG_CHANNEL)
 4. CC2.BFM_ORG second level + Enterprise-OPS row
 5. V$SQL full text of 16gtg8h6s5wm1 / 1m0f0qtpsz7xm / ckw084pz96t5m
"""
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


sec("1. CC2.ACC_NBR scale + org 113359/66590 stock by state")
rows = query("SELECT owner, num_rows FROM all_tables WHERE table_name='ACC_NBR' "
             "AND owner IN ('CC','CC2')")
print("   tables:", rows)
try:
    rows = query("SELECT ORG_ID, ACC_NBR_STATE, COUNT(*) FROM CC2.ACC_NBR "
                 "WHERE ORG_ID IN (113359, 66590) "
                 "GROUP BY ORG_ID, ACC_NBR_STATE")
    print("   CC2 stock for 113359/66590:", rows)
except Exception as e:
    print("   CC2 err:", str(e)[:120])
try:
    rows = query("SELECT ACC_NBR_STATE, COUNT(*) FROM CC2.ACC_NBR "
                 "WHERE ORG_ID IS NULL GROUP BY ACC_NBR_STATE")
    print("   CC2 pool by state:", rows)
except Exception as e:
    print("   CC2 pool err:", str(e)[:120])

sec("2. business sample numbers in CC2.ACC_NBR")
for n in ("0187006932", "0187003739", "0183312572"):
    rows = query("SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE FROM CC2.ACC_NBR "
                 "WHERE ACC_NBR = :1 OR ACC_NBR LIKE :2", [n, n + "%"])
    print(f"   {n} ->", rows[:5])

sec("3. this-round returned numbers: CC vs CC2")
for m in ("011573032270", "011307819420", "011480003123"):
    cc = query_one("SELECT ORG_ID, ACC_NBR_STATE FROM CC.ACC_NBR "
                   "WHERE ACC_NBR=:1", [m])
    try:
        cc2 = query_one("SELECT ORG_ID, ACC_NBR_STATE FROM CC2.ACC_NBR "
                        "WHERE ACC_NBR=:1", [m])
    except Exception as e:
        cc2 = f"err {str(e)[:60]}"
    print(f"   {m}  CC={cc}  CC2={cc2}")

sec("4. channel-2 mapping in CC2 family")
for t in ("CC2.X_BFM_ORG_CHANNEL", "CC2.BFM_ORG_CHANNEL",
          "POT2.BFM_ORG_CHANNEL"):
    try:
        rows = query(f"SELECT CHANNEL_ID, COUNT(*) FROM {t} "
                     f"GROUP BY CHANNEL_ID ORDER BY 1")
        print(f"   {t} channels:", rows)
        rows = query(f"SELECT ORG_ID FROM {t} WHERE CHANNEL_ID='2' "
                     f"AND ROWNUM <= 20")
        print(f"   {t} ch2 orgs:", rows)
    except Exception as e:
        print(f"   {t} err:", str(e)[:100])

sec("5. CC2.BFM_ORG second level")
rows = query("SELECT ORG_ID, ORG_CODE, ORG_NAME, STATE FROM CC2.BFM_ORG "
             "WHERE PARENT_ORG_ID = 1 ORDER BY ORG_ID")
for r in rows[:50]:
    print("   ", r)
print("   total:", len(rows))

sec("6. V$SQL full texts")
for sid in ("16gtg8h6s5wm1", "1m0f0qtpsz7xm", "ckw084pz96t5m"):
    try:
        rows = query("SELECT SUBSTR(SQL_FULLTEXT,1,1500) FROM V$SQL "
                     "WHERE SQL_ID = :1", [sid])
        print(f"--- {sid} ---")
        for r in rows:
            print(r[0])
    except Exception as e:
        print(f"   {sid} err:", str(e)[:100])
B()
print("DONE")
