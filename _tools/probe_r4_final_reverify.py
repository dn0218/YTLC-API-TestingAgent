# -*- coding: utf-8 -*-
"""R4 FINAL RETEST: the 2 unsatisfied expectations, against the dev's own
self-test report ([7036] V9m.2.28) as acceptance reference.

Focus:
 F1 (DEF-1) channel-org leg under config=Y: ch4-only / ch4+dealer
 F2 (DEF-2) config=N semantics: dev report claims N = channel leg OFF +
            dealer leg ON + pool filler (S2) / pool-only (S1)
 Canary: ch2-only under Y should yield 00643 per dev report (unmatched
         second-level org) - tells whether TRUNK runs the new build.
Method: broad V$SQL diff (detects ANY newly deployed ACC_NBR SQL, not just
the 3 known ids) + bind capture dump on org-leg fires.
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
CH_ORG, DEALER_ORG = 41668, 63656
KNOWN = {"16gtg8h6s5wm1": "POOL_ONLY", "1m0f0qtpsz7xm": "UNION(known)",
         "ckw084pz96t5m": "ORG_ONLY"}


def sec(t):
    B()
    print(f"== {t} ==")


def broad_snapshot():
    rows = query("SELECT SQL_ID, EXECUTIONS FROM V$SQL "
                 "WHERE UPPER(SQL_TEXT) LIKE 'SELECT ACC_NBR%' "
                 "AND UPPER(SQL_TEXT) LIKE '%ORG_ID%'")
    return {r[0]: (r[1] or 0) for r in rows}


def diff_fired(before, after):
    out = {}
    for sid, d in after.items():
        delta = d - before.get(sid, 0)
        if delta > 0:
            label = KNOWN.get(sid, "NEW-OR-OTHER")
            out[sid] = f"{label} +{delta}"
    return out or {"NONE": "no ACC_NBR select fired"}


def dump_binds(sid):
    try:
        rows = query("SELECT NAME, POSITION, VALUE_STRING, LAST_CAPTURED "
                     "FROM V$SQL_BIND_CAPTURE WHERE SQL_ID = :1 "
                     "ORDER BY LAST_CAPTURED DESC", [sid])
        return [(r[0], r[2]) for r in rows[:6]]
    except Exception as e:
        return [("err", str(e)[:60])]


def release_t(msisdns, rounds=5, gap=1.0):
    if not msisdns:
        return
    ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
    for _ in range(rounds):
        left = 0
        for sch in SCHEMAS:
            try:
                left += query_one(f"SELECT COUNT(*) FROM {sch}.ACC_NBR "
                                  f"WHERE ACC_NBR IN ({ph}) "
                                  f"AND ACC_NBR_STATE='T'", msisdns)[0]
            except Exception:
                pass
        if left == 0:
            return
        for sch in SCHEMAS:
            try:
                execute(f"UPDATE {sch}.ACC_NBR SET ACC_NBR_STATE='A' "
                        f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'",
                        msisdns)
            except Exception:
                pass
        time.sleep(gap)


def call(tag, **params):
    n = params.pop("noOfMsisdn")
    q = {"requestId": gen_request_id("QM"), "noOfMsisdn": str(n),
         "commonPoolFlag": params.pop("commonPoolFlag", "Y")}
    q.update(params)
    before = broad_snapshot()
    resp = send_request("GET", "queryMsisdnList", params=q)
    after = broad_snapshot()
    res = (resp.json() or {}).get("result") or {}
    dtos = res.get("msisdnDtoList") or []
    ms = [d.get("msisdn") for d in dtos]
    fired = diff_fired(before, after)
    print(f"[{tag}] ch={q.get('channelId')} dealer="
          f"{q.get('dealerBranchCode')} pool={q.get('commonPoolFlag')} n={n}")
    print(f"   rc={res.get('resultCode')} msg={res.get('resultMsg')} "
          f"count={len(ms)} fired={fired}")
    seq = []
    if ms:
        ph = ",".join(f":{i+1}" for i in range(len(ms)))
        rows = query(f"SELECT ACC_NBR, ORG_ID FROM CRM.ACC_NBR "
                     f"WHERE ACC_NBR IN ({ph})", ms)
        omap = {r[0]: r[1] for r in rows}
        for i, m in enumerate(ms):
            org = omap.get(m, "MISSING")
            seq.append(org)
            print(f"   #{i} {m} ORG={org}")
        # bind dump for any org-leg SQL that fired
        for sid in fired:
            if "UNION" in fired[sid] or "ORG_ONLY" in fired[sid] \
                    or "NEW" in fired[sid]:
                print(f"   binds[{sid}]:", dump_binds(sid))
    release_t(ms)
    return ms, seq, str(res.get("resultCode"))


def alloc(org, count):
    rows = query("SELECT ACC_NBR FROM CRM.ACC_NBR WHERE ORG_ID IS NULL "
                 "AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
                 f"IS_BINDING_FLAG='N') AND ACC_NBR LIKE '011%' "
                 f"AND ROWNUM <= {count}")
    ms = [r[0] for r in rows]
    ph = ",".join(f":{i+1}" for i in range(len(ms)))
    for sch in SCHEMAS:
        execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=:1 WHERE ACC_NBR IN ({ph})",
                [org] + ms)
    for _ in range(10):
        n = query_one(f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID=:1 "
                      f"AND ACC_NBR_STATE='A' AND ACC_NBR IN ({ph})",
                      [org] + ms)[0]
        if n >= count:
            break
        time.sleep(0.5)
    print(f"[alloc] org {org} <- {ms}")
    return ms


def free(ms):
    ph = ",".join(f":{i+1}" for i in range(len(ms)))
    for sch in SCHEMAS:
        execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=NULL WHERE ACC_NBR IN ({ph})",
                ms)


def setcfg(v):
    if get_query_by_channel_id() != v:
        set_query_by_channel_id(v)
    evict_config_node(v)
    print(f"[cfg] = {get_query_by_channel_id()!r}")


V = []  # verdicts
orig = get_query_by_channel_id()
print(f"[baseline] config = {orig!r}")
A = alloc(CH_ORG, 3)
D = alloc(DEALER_ORG, 3)
Aset, Dset = set(A), set(D)

sec("F1 / DEF-1: config=Y channel leg")
setcfg("Y")
ms, seq, rc = call("F1a Y ch4-only n=5", channelId="4", noOfMsisdn=5,
                   commonPoolFlag="Y")
hitA, first3 = sum(1 for m in ms if m in Aset), seq[:3] == [CH_ORG] * 3
ok = rc == "0" and hitA == 3 and first3 and seq[3:] == [None] * 2
V.append(("F1a Y+仅渠道: 期望[41668]x3前缀+[池]x2 (渠道腿生效)",
          "PASS" if ok else f"FAIL(ch hit={hitA}/3, first3={first3})"))

ms, seq, rc = call("F1b Y ch4+dealer n=8", channelId="4",
                   dealerBranchCode="A77820002MN", noOfMsisdn=8,
                   commonPoolFlag="Y")
hA = sum(1 for m in ms if m in Aset)
hD = sum(1 for m in ms if m in Dset)
org_cnt = sum(1 for o in seq if o in (CH_ORG, DEALER_ORG))
ok = rc == "0" and hA == 3 and hD == 3 and seq[6:] == [None] * 2
V.append(("F1b Y+渠道+网点: 期望两org共6个在前+池x2 "
          f"(ch={hA}/3, dealer={hD}/3)",
          "PASS" if ok else f"FAIL(ch={hA}/3, dealer={hD}/3)"))

ms, seq, rc = call("F1c Y ch2-only (00643金丝雀) n=3", channelId="2",
                   noOfMsisdn=3, commonPoolFlag="Y")
dev_expect = rc == "00643"
allpool = all(o is None for o in seq)
V.append(("F1c 开发报告口径: 无二层组织映射的渠道应报00643; "
          f"实测 rc={rc} ({'命中00643' if dev_expect else '未报错, 纯池' if allpool else '其他'})"
          " —— 该项为 TRUNK 版本金丝雀",
          "PASS(与开发报告一致)" if dev_expect else
          "DIFFER(与开发报告不一致: TRUNK未见00643)"))

sec("F2 / DEF-2: config=N semantics")
setcfg("N")
ms, seq, rc = call("F2a N ch4-only n=5", channelId="4", noOfMsisdn=5,
                   commonPoolFlag="Y")
hitA = sum(1 for m in ms if m in Aset)
poolonly = all(o is None for o in seq)
ok = rc == "0" and hitA == 0 and poolonly
V.append(("F2a N+仅渠道: 两口径一致期望仅[池] (渠道腿关)",
          "PASS" if ok else f"FAIL(ch={hitA}/3)"))

ms, seq, rc = call("F2b N ch4+dealer n=8", channelId="4",
                   dealerBranchCode="A77820002MN", noOfMsisdn=8,
                   commonPoolFlag="Y")
hA = sum(1 for m in ms if m in Aset)
hD = sum(1 for m in ms if m in Dset)
if hA == 0 and hD == 3:
    verdict = ("PASS(符合开发报告口径: N=渠道腿关/网点腿保留+池补足; "
               "⚠与任务规格消息'N=全部只查池'冲突, 需产品裁定)")
    ok = True
elif hA == 0 and hD == 0 and all(o is None for o in seq):
    verdict = ("PASS(符合任务规格消息口径: N=全部只查池)")
    ok = True
else:
    verdict = f"FAIL(两口径均不符: ch={hA}/3, dealer={hD}/3)"
    ok = False
V.append((f"F2b N+渠道+网点: ch={hA}/3 dealer={hD}/3", verdict))

ms, seq, rc = call("F2c N ch2-only n=3 (无映射渠道)", channelId="2",
                   noOfMsisdn=3, commonPoolFlag="Y")
poolonly = all(o is None for o in seq)
V.append(("F2c N+无映射渠道: 应纯池不报错",
          "PASS" if rc == "0" and poolonly else f"FAIL(rc={rc})"))

sec("Stability: re-run F1a under Y")
setcfg("Y")
ms, seq, rc = call("F1a' Y ch4-only n=5 (复跑)", channelId="4", noOfMsisdn=5,
                   commonPoolFlag="Y")
hitA = sum(1 for m in ms if m in Aset)
V.append((f"F1a' 复跑一致性: ch hit={hitA}/3",
          "PASS" if hitA == 3 else f"FAIL({hitA}/3)"))

free(A)
free(D)
setcfg(orig or "Y")
B()
print("==== FINAL VERDICTS ====")
for name, v in V:
    print(f"[{v}] {name}")
print("DONE")
