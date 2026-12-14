# -*- coding: utf-8 -*-
"""R3 DECISIVE experiment: does the org dimension work when stock sits in the
org_code-resolved org (41668 YESS / 49099 dealer)?

Steps:
 1. resolve channel->org via CONTACT_CHANNEL.code -> BFM_ORG.org_code
 2. allocate 3 pool numbers -> 41668, 3 -> 49099
 3. config -> 'Y' + evictNode
 4. fire calls (ch4 only / ch4+dealer / no-channel+dealer / ch2 business payload)
 5. per call: V$SQL execution deltas + returned numbers' ORG_ID + order
 6. release returned (CC + guarded CC2), restore allocations, restore config
"""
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
from common.data_builder import DataBuilder  # noqa: E402

B = lambda: print()


def sec(t):
    B()
    print(f"== {t} ==")


SQL_IDS = ("16gtg8h6s5wm1", "1m0f0qtpsz7xm", "ckw084pz96t5m")


def sql_snapshot():
    rows = query("SELECT SQL_ID, EXECUTIONS, PARSING_SCHEMA_NAME FROM V$SQL "
                 "WHERE SQL_ID IN (:1,:2,:3)", list(SQL_IDS))
    return {r[0]: (r[1] or 0, r[2]) for r in rows}


def sql_delta(before, after):
    out = {}
    for sid in SQL_IDS:
        d = after.get(sid, (0, ""))[0] - before.get(sid, (0, ""))[0]
        if d:
            out[sid] = f"+{d} ({after.get(sid, (0, ''))[1]})"
    return out or {"no-delta": "none of 3 known SQLs fired"}


def release_both(msisdns):
    if not msisdns:
        return
    ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
    n1 = execute(f"UPDATE CC.ACC_NBR SET ACC_NBR_STATE='A' "
                 f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'", msisdns)
    n2 = 0
    try:
        n2 = execute(f"UPDATE CC2.ACC_NBR SET ACC_NBR_STATE='A' "
                     f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'", msisdns)
    except Exception as e:
        print(f"   [CC2 release unavailable: {str(e)[:60]}]")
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
    rc = res.get("resultCode", body.get("res_code"))
    print(f"[{tag}] params={q}")
    print(f"[{tag}] HTTP={resp.status_code} resultCode={rc} "
          f"count={len(dtos)} sqlDelta={sql_delta(before, after)}")
    returned = []
    for i, d in enumerate(dtos):
        m = d.get("msisdn")
        org, st = query_one("SELECT ORG_ID, ACC_NBR_STATE FROM CC.ACC_NBR "
                            "WHERE ACC_NBR=:1", [m]) or (None, None)
        print(f"   #{i} {m} ORG_ID={org} state={st}")
        returned.append(m)
    return returned


# ---------------- main
orig_config = get_query_by_channel_id()
print(f"[baseline] QUERY_BY_CHANNEL_ID = {orig_config!r}")

sec("1. resolve channel->org (contact_channel_code -> BFM_ORG.org_code)")
rows = query("SELECT c.CONTACT_CHANNEL_ID, c.CONTACT_CHANNEL_CODE, "
             "o.ORG_ID, o.ORG_CODE, o.ORG_NAME FROM CC.CONTACT_CHANNEL c "
             "JOIN CC.BFM_ORG o ON o.ORG_CODE = c.CONTACT_CHANNEL_CODE "
             "WHERE c.CONTACT_CHANNEL_ID IN (1,2,3,4,5,24,34) "
             "AND o.PARENT_ORG_ID = 1")
for r in rows:
    print("   ", r)

builder = DataBuilder()
sec("2. allocate stock: 3 -> org 41668 (YESS), 3 -> org 49099 (dealer)")
alloc_41668 = builder.allocate_to_org(41668, 3)
alloc_49099 = builder.allocate_to_org(49099, 3)
print("   41668:", alloc_41668)
print("   49099:", alloc_49099)

sec("3. config -> Y + evictNode")
if get_query_by_channel_id() != "Y":
    set_query_by_channel_id("Y")
evict_config_node("Y")
print("   config:", get_query_by_channel_id())

sec("4a. config=Y, channelId=4 only, n=5, pool=Y (expect 41668 x3 + pool x2)")
got = call_qms("4A", channelId="4", noOfMsisdn=5, commonPoolFlag="Y")
time.sleep(0.5)
release_both(got)

sec("4b. config=Y, channelId=4 + dealer=A77820002MN, n=8, pool=Y")
got = call_qms("4B", channelId="4", dealerBranchCode="A77820002MN",
               noOfMsisdn=8, commonPoolFlag="Y")
time.sleep(0.5)
release_both(got)

sec("4c. config=Y, NO channelId + dealer, n=3, pool=Y")
got = call_qms("4C", dealerBranchCode="A77820002MN", noOfMsisdn=3,
               commonPoolFlag="Y")
time.sleep(0.5)
release_both(got)

sec("4d. business payload: channelId=2, n=3, pool=Y (MBSC org absent here)")
got = call_qms("4D", channelId="2", noOfMsisdn=3, commonPoolFlag="Y")
time.sleep(0.5)
release_both(got)

sec("4e. config=N, channelId=4 only, n=5, pool=Y (expect pool-only)")
set_query_by_channel_id("N")
evict_config_node("N")
got = call_qms("4E", channelId="4", noOfMsisdn=5, commonPoolFlag="Y")
release_both(got)

sec("5. restore: allocations + config")
print("   restored ORG_ID rows:", builder.restore_all())
set_query_by_channel_id(orig_config or "Y")
evict_config_node(orig_config or "Y")
print("   config back to:", get_query_by_channel_id())
B()
print("DONE")
