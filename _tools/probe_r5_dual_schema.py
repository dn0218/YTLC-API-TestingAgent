# -*- coding: utf-8 -*-
"""R5: prove WHERE the service reads ACC_NBR from (CC vs CC2) and whether the
dealer-org dimension works once stock exists in BOTH schemas."""
import io
import sys
import time

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
sys.path.insert(0, ".")

from kit.db import query, query_one, execute  # noqa: E402
from kit.api import send_request, gen_request_id  # noqa: E402
from common.db_helper import (  # noqa: E402
    get_query_by_channel_id, set_query_by_channel_id)
from common.cache_refresher import evict_config_node  # noqa: E402

B = lambda: print()
SQL_IDS = ("16gtg8h6s5wm1", "1m0f0qtpsz7xm", "ckw084pz96t5m")


def sec(t):
    B()
    print(f"== {t} ==")


def sql_snapshot():
    rows = query("SELECT SQL_ID, EXECUTIONS FROM V$SQL "
                 "WHERE SQL_ID IN (:1,:2,:3)", list(SQL_IDS))
    return {r[0]: (r[1] or 0) for r in rows}


def sql_delta(before, after):
    return {s: f"+{after.get(s, 0) - before.get(s, 0)}"
            for s in SQL_IDS if after.get(s, 0) - before.get(s, 0)} \
        or {"no-delta": "none fired"}


def release_both(msisdns):
    if not msisdns:
        return
    ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
    n1 = execute(f"UPDATE CC.ACC_NBR SET ACC_NBR_STATE='A' "
                 f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'", msisdns)
    try:
        n2 = execute(f"UPDATE CC2.ACC_NBR SET ACC_NBR_STATE='A' "
                     f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'", msisdns)
    except Exception:
        n2 = "?"
    print(f"   [release] CC={n1} CC2={n2}")


def call_qms(tag, **params):
    q = {"requestId": gen_request_id("QM"),
         "noOfMsisdn": str(params.pop("noOfMsisdn")),
         "commonPoolFlag": params.pop("commonPoolFlag", "Y")}
    q.update(params)
    before = sql_snapshot()
    resp = send_request("GET", "queryMsisdnList", params=q)
    after = sql_snapshot()
    try:
        body = resp.json()
    except ValueError:
        body = {"_raw": resp.text[:200]}
    res = body.get("result") or {}
    dtos = res.get("msisdnDtoList") or []
    print(f"[{tag}] {q} -> rc={res.get('resultCode')} count={len(dtos)} "
          f"sqlDelta={sql_delta(before, after)}")
    returned = []
    for i, d in enumerate(dtos):
        m = d.get("msisdn")
        cc = query_one("SELECT ORG_ID, ACC_NBR_STATE FROM CC.ACC_NBR "
                       "WHERE ACC_NBR=:1", [m])
        try:
            cc2 = query_one("SELECT ORG_ID FROM CC2.ACC_NBR WHERE ACC_NBR=:1",
                            [m])
        except Exception:
            cc2 = "?"
        print(f"   #{i} {m} CC={cc} CC2_org={cc2}")
        returned.append(m)
    return returned


sec("1. synonyms pointing at ACC_NBR / BFM_ORG / CONFIG_ITEM_PARAM")
rows = query("SELECT owner, synonym_name, table_owner, table_name, "
             "db_link FROM all_synonyms WHERE synonym_name IN "
             "('ACC_NBR','BFM_ORG','CONFIG_ITEM_PARAM','X_BFM_ORG_CHANNEL')")
for r in rows:
    print("   ", r)

sec("2. mirror-allocate 3 numbers -> org 63656 in CC **and** CC2")
rows = query("SELECT ACC_NBR FROM CC.ACC_NBR WHERE ORG_ID IS NULL "
             "AND ACC_NBR_STATE='A' AND IS_BINDING_FLAG='N' "
             "AND ACC_NBR LIKE '011%' AND ROWNUM <= 3")
ms = [r[0] for r in rows]
print("   picked:", ms)
ph = ",".join(f":{i+1}" for i in range(len(ms)))
n_cc = execute(f"UPDATE CC.ACC_NBR SET ORG_ID=63656 "
               f"WHERE ACC_NBR IN ({ph})", ms)
n_cc2 = execute(f"UPDATE CC2.ACC_NBR SET ORG_ID=63656 "
                f"WHERE ACC_NBR IN ({ph})", ms)
print(f"   CC updated={n_cc}  CC2 updated={n_cc2}")

sec("3. config=Y + evict -> ch4 + dealer (dealer-org priority expected)")
set_query_by_channel_id("Y")
evict_config_node("Y")
got = call_qms("3-Y-ch4dealer", channelId="4",
               dealerBranchCode="A77820002MN", noOfMsisdn=5)
time.sleep(0.5)
release_both(got)
hit = sum(1 for m in got if m in ms)
print(f"   >>> 63656-stock returned: {hit}/3")

sec("4. config=N + evict -> ch4 + dealer (matrix B2: which SQL?)")
set_query_by_channel_id("N")
evict_config_node("N")
got = call_qms("4-N-ch4dealer", channelId="4",
               dealerBranchCode="A77820002MN", noOfMsisdn=5)
time.sleep(0.5)
release_both(got)
hit = sum(1 for m in got if m in ms)
print(f"   >>> 63656-stock returned under N: {hit}/3 (expect 0)")

sec("5. config=Y + evict -> channel-only ch4 (matrix A1: channel org 41668?)")
set_query_by_channel_id("Y")
evict_config_node("Y")
got = call_qms("5-Y-ch4only", channelId="4", noOfMsisdn=5)
time.sleep(0.5)
release_both(got)

sec("6. restore mirror allocations + config")
n1 = execute(f"UPDATE CC.ACC_NBR SET ORG_ID=NULL WHERE ACC_NBR IN ({ph})", ms)
n2 = execute(f"UPDATE CC2.ACC_NBR SET ORG_ID=NULL WHERE ACC_NBR IN ({ph})", ms)
print(f"   restored CC={n1} CC2={n2}")
set_query_by_channel_id("Y")
evict_config_node("Y")
print("   config:", get_query_by_channel_id())
B()
print("DONE")
