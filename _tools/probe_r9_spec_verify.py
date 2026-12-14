# -*- coding: utf-8 -*-
"""R9: verify the developer spec (scenario 1/2/3 + config switch semantics).

Spec under test (from dev, 2026-12-09):
 S1: config ON  + pool=Y + channel only  -> [channel org] UNION [pool]
 S2: config ON  + pool=Y + channel+dealer-> [channel org] U [dealer org] U [pool]
 Sw: config OFF (scenarios 1&2)          -> pool-only ("直接查询org_id为空的号码")
 S3: pool=N + channel+dealer             -> [dealer org] only;
                                            enough(<n) -> return; else EMPTY (all-or-nothing)

Environment mapping (TRUNK): ch4=YESS->org 41668 (ch2=MBSC has no org here,
mechanism-equivalent sample), dealer A77820002MN->org 63656.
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

B = lambda: print()
SCHEMAS = ("CC", "CC2", "CRM")
CH_ORG = 41668
DL_ORG = 63656
KNOWN = {"16gtg8h6s5wm1": "POOL_ONLY", "1m0f0qtpsz7xm": "UNION_ORG_POOL",
         "ckw084pz96t5m": "ORG_ONLY"}


def sec(t):
    B()
    print(f"== {t} ==")


def sql_census():
    rows = query("SELECT SQL_ID, EXECUTIONS FROM V$SQL "
                 "WHERE PARSING_SCHEMA_NAME='CRM' "
                 "AND SQL_TEXT LIKE 'SELECT ACC_NBR%'")
    return {r[0]: (r[1] or 0) for r in rows}


def release_all3(msisdns, rounds=4, gap=1.0):
    if not msisdns:
        return
    ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
    for r in range(rounds):
        res = {}
        for sch in SCHEMAS:
            try:
                res[sch] = execute(
                    f"UPDATE {sch}.ACC_NBR SET ACC_NBR_STATE='A' "
                    f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'", msisdns)
            except Exception as e:
                res[sch] = f"ERR"
        if all(isinstance(v, int) and v == 0 for v in res.values()) and r > 0:
            break
        time.sleep(gap)


def call(tag, expect, **params):
    q = {"requestId": gen_request_id("QM"),
         "noOfMsisdn": str(params.pop("noOfMsisdn")),
         "commonPoolFlag": params.pop("commonPoolFlag", "Y")}
    q.update(params)
    b = sql_census()
    resp = send_request("GET", "queryMsisdnList", params=q)
    a = sql_census()
    fired = {sid: a[sid] - b.get(sid, 0) for sid in a
             if a[sid] - b.get(sid, 0) > 0}
    new_ids = [sid for sid in a if sid not in b]
    for nid in new_ids:
        txt = query_one("SELECT SUBSTR(SQL_TEXT,1,180) FROM V$SQL "
                        "WHERE SQL_ID=:1", [nid])
        print(f"   [NEW SQL {nid}] {txt}")
    label = {f"{KNOWN.get(s, 'UNKNOWN')}({s})": d for s, d in fired.items()} \
        or {"NONE": 0}
    try:
        body = resp.json()
    except ValueError:
        body = {"_raw": resp.text[:200]}
    res = body.get("result") or {}
    dtos = res.get("msisdnDtoList") or []
    ms = [d.get("msisdn") for d in dtos]
    orgs = []
    for m in ms:
        o = query_one("SELECT ORG_ID FROM CRM.ACC_NBR WHERE ACC_NBR=:1", [m])
        orgs.append(o[0] if o else "MISSING")
    n_ch = orgs.count(CH_ORG)
    n_dl = orgs.count(DL_ORG)
    n_pl = sum(1 for o in orgs if o is None)
    print(f"[{tag}] expect: {expect}")
    print(f"[{tag}] actual: rc={res.get('resultCode')} count={len(ms)} "
          f"ch_org={n_ch} dealer_org={n_dl} pool={n_pl} sql={label}")
    order = ["CH" if o == CH_ORG else "DL" if o == DL_ORG else "PL"
             for o in orgs]
    print(f"[{tag}] order: {''.join(order)}")
    time.sleep(0.5)
    release_all3(ms)
    return {"rc": str(res.get("resultCode")), "count": len(ms),
            "ch": n_ch, "dl": n_dl, "pool": n_pl}


orig = get_query_by_channel_id()
print(f"[baseline] QUERY_BY_CHANNEL_ID={orig!r}")

sec("setup: mirror-allocate 3 -> 41668 (channel), 3 -> 63656 (dealer)")
rows = query("SELECT ACC_NBR FROM CRM.ACC_NBR WHERE ORG_ID IS NULL "
             "AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
             "IS_BINDING_FLAG='N') AND ACC_NBR LIKE '011%' AND ROWNUM <= 6")
ms = [r[0] for r in rows]
print("   picked:", ms)
ph = ",".join(f":{i+1}" for i in range(len(ms)))
ch_ms, dl_ms = ms[:3], ms[3:]
ch_ph = ",".join(f":{i+1}" for i in range(len(ch_ms)))
dl_ph = ",".join(f":{i+1}" for i in range(len(dl_ms)))
for sch in SCHEMAS:
    n1 = execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=:1 "
                 f"WHERE ACC_NBR IN ({ch_ph})", [CH_ORG] + ch_ms)
    n2 = execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=:1 "
                 f"WHERE ACC_NBR IN ({dl_ph})", [DL_ORG] + dl_ms)
    print(f"   {sch}: ch_updated={n1} dl_updated={n2}")
vis = query_one(f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID IN (:1,:2) "
                f"AND ACC_NBR_STATE='A' AND ACC_NBR IN ({ph})",
                [CH_ORG, DL_ORG] + ms)
print(f"   CRM visible org stock: {vis}")

R = {}
sec("C1 [S1 config=Y: ch4 only] expect ch3+pool2")
set_query_by_channel_id("Y")
evict_config_node("Y")
R["C1"] = call("C1", "[41668]x3 + [pool]x2, org-first",
               channelId="4", noOfMsisdn=5, commonPoolFlag="Y")

sec("C2 [S2 config=Y: ch4+dealer] expect ch3+dl3+pool2")
R["C2"] = call("C2", "[41668]x3 + [63656]x3 + [pool]x2",
               channelId="4", dealerBranchCode="A77820002MN",
               noOfMsisdn=8, commonPoolFlag="Y")

sec("C3 [S1 config=N: ch4 only] expect pool-only x5")
set_query_by_channel_id("N")
evict_config_node("N")
R["C3"] = call("C3", "[pool]x5 only (channelId leg disabled)",
               channelId="4", noOfMsisdn=5, commonPoolFlag="Y")

sec("C4 [S2 config=N: ch4+dealer] expect pool-only x5 (literal spec)")
R["C4"] = call("C4", "[pool]x5 only (both org legs disabled)",
               channelId="4", dealerBranchCode="A77820002MN",
               noOfMsisdn=5, commonPoolFlag="Y")

sec("C5 [S3 insufficient: pool=N n=5, dealer stock=3] expect EMPTY")
set_query_by_channel_id("Y")
evict_config_node("Y")
R["C5"] = call("C5", "empty list (not enough -> all-or-nothing)",
               channelId="4", dealerBranchCode="A77820002MN",
               noOfMsisdn=5, commonPoolFlag="N")

sec("C6 [S3 sufficient: pool=N n=3, dealer stock=3] expect exactly dl3")
R["C6"] = call("C6", "[63656]x3 exactly",
               channelId="4", dealerBranchCode="A77820002MN",
               noOfMsisdn=3, commonPoolFlag="N")

sec("restore")
for sch in SCHEMAS:
    n = execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=NULL "
                f"WHERE ACC_NBR IN ({ph})", ms)
    print(f"   {sch}: restored={n}")
set_query_by_channel_id(orig or "Y")
evict_config_node(orig or "Y")
print("   config:", get_query_by_channel_id())

B()
print("===== VERDICT vs SPEC =====")
checks = [
    ("C1/S1-Y 渠道腿+池", R["C1"]["ch"] == 3 and R["C1"]["pool"] == 2),
    ("C2/S2-Y 渠道+网点+池三腿", R["C2"]["ch"] == 3 and R["C2"]["dl"] == 3
     and R["C2"]["pool"] == 2),
    ("C3/S1-N 仅池", R["C3"]["ch"] == 0 and R["C3"]["pool"] == 5),
    ("C4/S2-N 仅池(字面口径)", R["C4"]["ch"] == 0 and R["C4"]["dl"] == 0
     and R["C4"]["pool"] == 5),
    ("C5/S3-N 不足返回空", R["C5"]["count"] == 0),
    ("C6/S3-N 足够返回3", R["C6"]["count"] == 3 and R["C6"]["dl"] == 3
     and R["C6"]["pool"] == 0),
]
for name, ok in checks:
    print(f"   [{'PASS' if ok else 'FAIL'}] {name}")
B()
print("DONE")
