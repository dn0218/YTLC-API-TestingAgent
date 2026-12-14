# -*- coding: utf-8 -*-
"""R7 FINAL: allocate org stock, WAIT until it lands in CRM.ACC_NBR (the table
the service actually reads), then fire the matrix calls."""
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
SQL_IDS = ("16gtg8h6s5wm1", "1m0f0qtpsz7xm")


def sec(t):
    B()
    print(f"== {t} ==")


def sql_snapshot():
    rows = query("SELECT SQL_ID, EXECUTIONS FROM V$SQL "
                 "WHERE SQL_ID IN (:1,:2)", list(SQL_IDS))
    return {r[0]: (r[1] or 0) for r in rows}


def sql_delta(before, after):
    return {s: f"+{after.get(s, 0) - before.get(s, 0)}"
            for s in SQL_IDS if after.get(s, 0) - before.get(s, 0)} \
        or {"no-delta": "none fired"}


def release_all3(msisdns):
    """T->A in CC / CC2 / CRM (guarded)."""
    ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
    out = []
    for sch in ("CC", "CC2", "CRM"):
        try:
            n = execute(f"UPDATE {sch}.ACC_NBR SET ACC_NBR_STATE='A' "
                        f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'",
                        msisdns)
            out.append(f"{sch}={n}")
        except Exception as e:
            out.append(f"{sch}=ERR:{str(e)[:30]}")
    print("   [release] " + " ".join(out))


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
        r3 = {}
        for sch in ("CC", "CC2", "CRM"):
            try:
                r3[sch] = query_one(f"SELECT ORG_ID FROM {sch}.ACC_NBR "
                                    f"WHERE ACC_NBR=:1", [m])
            except Exception:
                r3[sch] = "ERR"
        print(f"   #{i} {m} org: CC={r3['CC']} CC2={r3['CC2']} CRM={r3['CRM']}")
        returned.append(m)
    return returned


sec("0. replication evidence (MLOG tables for ACC_NBR)")
rows = query("SELECT owner, table_name FROM all_tables "
             "WHERE table_name LIKE 'MLOG$%ACC_NBR%'")
print("   ", rows)

sec("1. pick 3 numbers FROM CRM.ACC_NBR pool (exist where service reads)")
rows = query("SELECT ACC_NBR FROM CRM.ACC_NBR WHERE ORG_ID IS NULL "
             "AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
             "IS_BINDING_FLAG='N') AND ACC_NBR LIKE '011%' AND ROWNUM <= 3")
ms = [r[0] for r in rows]
print("   picked:", ms)
ph = ",".join(f":{i+1}" for i in range(len(ms)))
for sch in ("CC", "CC2", "CRM"):
    try:
        r = query_one(f"SELECT COUNT(*) FROM {sch}.ACC_NBR "
                      f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='A'",
                      ms)
        print(f"   pre-check {sch}: A-state rows={r}")
    except Exception as e:
        print(f"   pre-check {sch} err:", str(e)[:60])

sec("2. mirror-allocate ORG_ID=63656 in CC + CC2 + CRM")
for sch in ("CC", "CC2", "CRM"):
    try:
        n = execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=63656 "
                    f"WHERE ACC_NBR IN ({ph})", ms)
        print(f"   {sch}: updated={n}")
    except Exception as e:
        print(f"   {sch} err:", str(e)[:80])

sec("3. poll until CRM.ACC_NBR shows 3x ORG_ID=63656 state=A")
ok = False
for attempt in range(20):
    n = query_one("SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID=63656 "
                  "AND ACC_NBR_STATE='A' AND ACC_NBR IN (" + ph + ")", ms)
    if n and n[0] >= 3:
        print(f"   attempt {attempt}: CRM visible ({n[0]}/3)")
        ok = True
        break
    time.sleep(0.5)
if not ok:
    print("   WARN: CRM never showed the org stock after 10s")

sec("4. matrix A2: config=Y, ch4 + dealer, n=5 (expect 3x63656 + 2 pool)")
set_query_by_channel_id("Y")
evict_config_node("Y")
got = call_qms("A2", channelId="4", dealerBranchCode="A77820002MN",
               noOfMsisdn=5)
time.sleep(0.5)
release_all3(got)
hit = sum(1 for m in got if m in ms)
print(f"   >>> dealer-org stock returned: {hit}/3 "
      f"({'DIMENSION WORKS' if hit == 3 else 'check above'})")

sec("5. matrix A1 analog: config=Y, ch4 only, n=5 (channel org 41668 empty)")
got = call_qms("A1", channelId="4", noOfMsisdn=5)
time.sleep(0.5)
release_all3(got)

sec("6. matrix B2: config=N, ch4 + dealer, n=5 (expect pool-only)")
set_query_by_channel_id("N")
evict_config_node("N")
got = call_qms("B2", channelId="4", dealerBranchCode="A77820002MN",
               noOfMsisdn=5)
time.sleep(0.5)
release_all3(got)
hit = sum(1 for m in got if m in ms)
print(f"   >>> dealer-org stock returned under N: {hit}/3 (expect 0)")

sec("7. restore: ORG_ID=NULL in all 3 schemas + config Y")
for sch in ("CC", "CC2", "CRM"):
    try:
        n = execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=NULL "
                    f"WHERE ACC_NBR IN ({ph})", ms)
        print(f"   {sch}: restored={n}")
    except Exception as e:
        print(f"   {sch} err:", str(e)[:80])
set_query_by_channel_id("Y")
evict_config_node("Y")
print("   config:", get_query_by_channel_id())
B()
print("DONE")
