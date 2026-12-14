# -*- coding: utf-8 -*-
"""R8: channel-org dimension test - org 41668 (YESS, channelId=4) stock under
config Y vs N. Completes the A1/B1 legs of the business matrix."""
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
SCHEMAS = ("CC", "CC2", "CRM")


def sec(t):
    B()
    print(f"== {t} ==")


def release_all3(msisdns, rounds=3, gap=2.0):
    total = {}
    for r in range(rounds):
        round_res = {}
        for sch in SCHEMAS:
            ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
            try:
                n = execute(f"UPDATE {sch}.ACC_NBR SET ACC_NBR_STATE='A' "
                            f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'",
                            msisdns)
                round_res[sch] = n
            except Exception as e:
                round_res[sch] = f"ERR:{str(e)[:30]}"
        print(f"   [release r{r+1}] " +
              " ".join(f"{k}={v}" for k, v in round_res.items()))
        for k, v in round_res.items():
            if isinstance(v, int) and v:
                total[k] = total.get(k, 0) + v
        if all(isinstance(v, int) and v == 0 for v in round_res.values()) \
                and r > 0:
            break
        time.sleep(gap)
    return total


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
    print(f"[{tag}] {q} -> rc={res.get('resultCode')} count={len(dtos)}")
    returned = []
    for i, d in enumerate(dtos):
        m = d.get("msisdn")
        org = query_one("SELECT ORG_ID FROM CRM.ACC_NBR WHERE ACC_NBR=:1",
                        [m])
        print(f"   #{i} {m} CRM_ORG={org}")
        returned.append(m)
    return returned


sec("1. pick 3 CRM-pool numbers -> allocate org 41668 in 3 schemas")
rows = query("SELECT ACC_NBR FROM CRM.ACC_NBR WHERE ORG_ID IS NULL "
             "AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
             "IS_BINDING_FLAG='N') AND ACC_NBR LIKE '011%' AND ROWNUM <= 3")
ms = [r[0] for r in rows]
print("   picked:", ms)
ph = ",".join(f":{i+1}" for i in range(len(ms)))
for sch in SCHEMAS:
    try:
        n = execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=41668 "
                    f"WHERE ACC_NBR IN ({ph})", ms)
        print(f"   {sch}: updated={n}")
    except Exception as e:
        print(f"   {sch} err:", str(e)[:80])

sec("2. A1: config=Y, ch4 only, n=5 (channel dimension ON?)")
set_query_by_channel_id("Y")
evict_config_node("Y")
got = call_qms("A1-Y-ch4", channelId="4", noOfMsisdn=5)
time.sleep(0.5)
release_all3(got)
hit = sum(1 for m in got if m in ms)
print(f"   >>> 41668-stock returned: {hit}/3")

sec("3. B1: config=N, ch4 only, n=5 (channel dimension OFF?)")
set_query_by_channel_id("N")
evict_config_node("N")
got = call_qms("B1-N-ch4", channelId="4", noOfMsisdn=5)
time.sleep(0.5)
release_all3(got)
hit = sum(1 for m in got if m in ms)
print(f"   >>> 41668-stock returned under N: {hit}/3 (expect 0)")

sec("4. A2mix: config=Y, ch4 + dealer, n=8 (both orgs?)")
set_query_by_channel_id("Y")
evict_config_node("Y")
got = call_qms("A2mix-Y", channelId="4", dealerBranchCode="A77820002MN",
               noOfMsisdn=8)
time.sleep(0.5)
release_all3(got)
h41668 = sum(1 for m in got if m in ms)
print(f"   >>> 41668-stock returned in mixed call: {h41668}/3")

sec("5. restore")
for sch in SCHEMAS:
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
