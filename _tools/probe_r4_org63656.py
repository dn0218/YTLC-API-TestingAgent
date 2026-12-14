# -*- coding: utf-8 -*-
"""R4: nail down org 63656 identity + prove dealer-org dimension end-to-end."""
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
    resp = send_request("GET", "queryMsisdnList", params=q)
    try:
        body = resp.json()
    except ValueError:
        body = {"_raw": resp.text[:200]}
    res = body.get("result") or {}
    dtos = res.get("msisdnDtoList") or []
    print(f"[{tag}] {q} -> resultCode={res.get('resultCode')} "
          f"msg={res.get('resultMsg')} count={len(dtos)}")
    returned = []
    for i, d in enumerate(dtos):
        m = d.get("msisdn")
        org, st = query_one("SELECT ORG_ID, ACC_NBR_STATE FROM CC.ACC_NBR "
                            "WHERE ACC_NBR=:1", [m]) or (None, None)
        print(f"   #{i} {m} ORG_ID={org} state={st}")
        returned.append(m)
    return returned


sec("1. org 63656 identity (all schemas)")
for owner in ("CC", "CC2", "POT", "POT2"):
    try:
        print(f"   {owner}:", query(f"SELECT ORG_ID, ORG_CODE, ORG_NAME, "
                                    f"PARENT_ORG_ID, STATE FROM {owner}.BFM_ORG "
                                    f"WHERE ORG_ID = 63656"))
    except Exception as e:
        print(f"   {owner} err:", str(e)[:80])

sec("2. BFM_ORG rows by ORG_CODE 'A77820002MN' / 'A7782' (all owners)")
for owner in ("CC", "CC2"):
    try:
        rows = query(f"SELECT ORG_ID, ORG_CODE, ORG_NAME, PARENT_ORG_ID, "
                     f"STATE FROM {owner}.BFM_ORG "
                     f"WHERE ORG_CODE IN ('A77820002MN','A7782')")
        for r in rows:
            print(f"   {owner}:", r)
    except Exception as e:
        print(f"   {owner} err:", str(e)[:80])

sec("3. branch orgs under parent 49099")
rows = query("SELECT ORG_ID, ORG_CODE, ORG_NAME FROM CC.BFM_ORG "
             "WHERE PARENT_ORG_ID = 49099")
for r in rows:
    print("   ", r)

sec("4. recent binds of UNION ALL SQL 1m0f0qtpsz7xm")
try:
    rows = query("SELECT NAME, POSITION, VALUE_STRING, LAST_CAPTURED "
                 "FROM V$SQL_BIND_CAPTURE WHERE SQL_ID='1m0f0qtpsz7xm' "
                 "ORDER BY LAST_CAPTURED")
    for r in rows:
        print("   ", r)
except Exception as e:
    print("   bind capture err:", str(e)[:100])

sec("5. org 63656 stock check")
print("   ", query_one("SELECT COUNT(*) FROM CC.ACC_NBR WHERE ORG_ID=66590 "
                       "OR ORG_ID=63656"))

orig = get_query_by_channel_id()
sec("6. DECISIVE: allocate 3 -> org 63656, config=Y, fire ch4+dealer")
builder = DataBuilder()
alloc = builder.allocate_to_org(63656, 3)
print("   allocated ->", alloc)
set_query_by_channel_id("Y")
evict_config_node("Y")
got = call_qms("6a-Y-ch4+dealer", channelId="4",
               dealerBranchCode="A77820002MN", noOfMsisdn=5)
time.sleep(0.5)
release_both(got)
hit = sum(1 for m in got if m in alloc)
print(f"   >>> org-stock returned: {hit}/3 (dealer dimension "
      f"{'WORKS' if hit else 'NOT consumed'})")

sec("7. config=N + ch4+dealer (matrix B2)")
set_query_by_channel_id("N")
evict_config_node("N")
got = call_qms("7-N-ch4+dealer", channelId="4",
               dealerBranchCode="A77820002MN", noOfMsisdn=5)
time.sleep(0.5)
release_both(got)
hit = sum(1 for m in got if m in alloc)
print(f"   >>> org-stock returned under config=N: {hit}/3 "
      f"(ignored-channel confirmed: {hit == 0})")

sec("8. restore")
print("   restored:", builder.restore_all())
set_query_by_channel_id(orig or "Y")
evict_config_node(orig or "Y")
print("   config:", get_query_by_channel_id())
B()
print("DONE")
