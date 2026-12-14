# -*- coding: utf-8 -*-
"""R4 FINAL retest of the 2 unmet expectations, dev-report-aligned.

Dev self-test ([任务单7036] V9m.2.28) expectation matrix decoded from docx:
  Y-S1: channel org priority + pool top-up          (our env: FAIL -> UNMET-1)
  Y-S2: dealer + channel + pool
  N-S1: pool only                                    (our env: PASS)
  N-S2: dealer priority + pool top-up, channel OFF   (our env: matches! -> UNMET-2 reframed)
  N-S3: dealer only, pool=N
So the config switch gates ONLY the channel leg per dev report.

This probe:
 1. mirror-allocates stock into ALL FIVE ACC_NBR copies (CC/CC2/CRM/CRM2/CC_BAK)
 2. UNMET-1: Y + ch4-only  -> full V$SQL diff (every CRM-parsed statement),
    expect 41668 x3 prefix if the channel leg exists at all
 3. UNMET-2: N + ch4+dealer -> expect dealer x3 + pool, NO 41668 (per dev report)
 4. UNMET-2b: N + ch4-only -> expect pool-only
 5. S3 insufficient recheck (fresh stock 3, n=5, pool=N)
 6. teardown all mirrors + config restore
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

SCHEMAS = ("CC", "CC2", "CRM", "CRM2", "CC_BAK")
SQL_IDS = ("16gtg8h6s5wm1", "1m0f0qtpsz7xm", "ckw084pz96t5m")
SQL_LABEL = {"16gtg8h6s5wm1": "POOL_ONLY", "1m0f0qtpsz7xm": "UNION",
             "ckw084pz96t5m": "ORG_ONLY"}
B = lambda: print()


def sec(t):
    B()
    print(f"== {t} ==")


def sql_snap_all():
    rows = query("SELECT SQL_ID, EXECUTIONS FROM V$SQL WHERE "
                 "PARSING_SCHEMA_NAME IN ('CRM','CRM2')")
    return {r[0]: (r[1] or 0) for r in rows}


def fired(before, after):
    known = [(SQL_LABEL[s], after.get(s, 0) - before.get(s, 0))
             for s in SQL_IDS if after.get(s, 0) - before.get(s, 0) > 0]
    other = [(k, after[k] - before[k]) for k in after
             if k not in SQL_IDS and after[k] - before.get(k, 0) > 0
             and after[k] - before[k] > 0]
    out = [f"{n}+{d}" for n, d in known] + \
          [f"OTHER:{k}+{d}" for k, d in other[:4]]
    return ",".join(out) or "NONE"


def release_t(ms, rounds=5, gap=1.0):
    if not ms:
        return
    ph = ",".join(f":{i+1}" for i in range(len(ms)))
    for _ in range(rounds):
        left = 0
        for sch in SCHEMAS:
            try:
                left += query_one(
                    f"SELECT COUNT(*) FROM {sch}.ACC_NBR WHERE ACC_NBR IN "
                    f"({ph}) AND ACC_NBR_STATE='T'", ms)[0]
            except Exception:
                pass
        if left == 0:
            return
        for sch in SCHEMAS:
            try:
                execute(f"UPDATE {sch}.ACC_NBR SET ACC_NBR_STATE='A' "
                        f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'", ms)
            except Exception:
                pass
        time.sleep(gap)


def alloc(org, count):
    rows = query("SELECT ACC_NBR FROM CRM.ACC_NBR WHERE ORG_ID IS NULL AND "
                 "ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
                 f"IS_BINDING_FLAG='N') AND ACC_NBR LIKE '011%' "
                 f"AND ROWNUM <= {count}")
    ms = [r[0] for r in rows]
    ph = ",".join(f":{i+1}" for i in range(len(ms)))
    print(f"[alloc] org {org} <- {ms}")
    for sch in SCHEMAS:
        try:
            n = execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=:1 "
                        f"WHERE ACC_NBR IN ({ph})", [org] + ms)
            print(f"   {sch}: {n}")
        except Exception as e:
            print(f"   {sch}: ERR {str(e)[:60]}")
    for _ in range(10):
        n = query_one(f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID=:1 "
                      f"AND ACC_NBR_STATE='A' AND ACC_NBR IN ({ph})",
                      [org] + ms)[0]
        if n >= count:
            break
        time.sleep(0.5)
    return ms


def free(ms):
    ph = ",".join(f":{i+1}" for i in range(len(ms)))
    for sch in SCHEMAS:
        try:
            execute(f"UPDATE {sch}.ACC_NBR SET ORG_ID=NULL "
                    f"WHERE ACC_NBR IN ({ph})", ms)
        except Exception:
            pass


def setcfg(v):
    if get_query_by_channel_id() != v:
        set_query_by_channel_id(v)
    evict_config_node(v)
    evict_config_node(v)            # double evict (cache-tree paranoia)
    print(f"[cfg] = {get_query_by_channel_id()!r} (evict x2)")


def call(tag, **params):
    n = params.pop("noOfMsisdn")
    q = {"requestId": gen_request_id("QM"), "noOfMsisdn": str(n),
         "commonPoolFlag": params.pop("commonPoolFlag", "Y")}
    q.update(params)
    before = sql_snap_all()
    resp = send_request("GET", "queryMsisdnList", params=q)
    after = sql_snap_all()
    res = (resp.json() or {}).get("result") or {}
    ms = [d.get("msisdn") for d in (res.get("msisdnDtoList") or [])]
    ph = ",".join(f":{i+1}" for i in range(len(ms))) if ms else None
    seq = []
    if ms:
        rows = query(f"SELECT ACC_NBR, ORG_ID FROM CRM.ACC_NBR "
                     f"WHERE ACC_NBR IN ({ph})", ms)
        omap = {r[0]: r[1] for r in rows}
        seq = [omap.get(m, "MISSING") for m in ms]
    print(f"[{tag}] ch={q.get('channelId')} dealer="
          f"{q.get('dealerBranchCode')} pool={q.get('commonPoolFlag')} n={n}")
    print(f"   rc={res.get('resultCode')} count={len(ms)} "
          f"sql={fired(before, after)}")
    for i, o in enumerate(seq):
        print(f"   #{i} {ms[i]} ORG={o}")
    release_t(ms)
    return ms, seq, res.get("resultCode")


verdicts = []
orig = get_query_by_channel_id()
print(f"[baseline] config={orig!r}")

sec("0. five-copy ACC_NBR availability")
for sch in SCHEMAS:
    try:
        n = query_one(f"SELECT COUNT(*) FROM {sch}.ACC_NBR WHERE ROWNUM<=1")[0]
        print(f"   {sch}: OK")
    except Exception as e:
        print(f"   {sch}: UNAVAILABLE ({str(e)[:50]})")

sec("1. allocate")
A = alloc(41668, 3)     # channel org (ch4=YESS)
Aset = set(A)

sec("2. UNMET-1: Y + ch4-only (30s settle after config)")
setcfg("Y")
time.sleep(30)
ms, seq, rc = call("Y-S1", channelId="4", noOfMsisdn=5, commonPoolFlag="Y")
hit = sum(1 for m in ms if m in Aset)
ok = hit == 3 and seq[:3] == [41668] * 3
verdicts.append(("UNMET-1 Y+仅渠道: 期望[41668]x3前缀+池x2",
                 "PASS(修复生效!)" if ok else
                 f"FAIL(渠道库存消费={hit}/3, SQL见上)"))

sec("3. UNMET-2: N + ch4+dealer (dev报告口径: dealer优先+池, 渠道不参与)")
D = alloc(63656, 3)
Dset = set(D)
setcfg("N")
time.sleep(5)
ms, seq, rc = call("N-S2", channelId="4", dealerBranchCode="A77820002MN",
                   noOfMsisdn=8, commonPoolFlag="Y")
hA = sum(1 for m in ms if m in Aset)
hD = sum(1 for m in ms if m in Dset)
ok = rc == "0" and hD == 3 and hA == 0
verdicts.append(("UNMET-2 N+渠道+网点(开发口径): 期望 dealer x3 优先+池 x5, "
                 f"渠道 0 (实测 ch={hA}, dealer={hD})",
                 "PASS(符合开发口径)" if ok else "FAIL"))

sec("4. UNMET-2b: N + ch4-only (期望纯池)")
ms, seq, rc = call("N-S1", channelId="4", noOfMsisdn=5, commonPoolFlag="Y")
hA = sum(1 for m in ms if m in Aset)
ok = hA == 0 and all(o is None for o in seq)
verdicts.append(("UNMET-2b N+仅渠道: 期望纯池 (实测渠道消费="
                 f"{hA}/3)", "PASS" if ok else "FAIL"))

sec("5. Y + ch4+dealer (dev报告Y-S2口径: dealer+渠道+池)")
setcfg("Y")
time.sleep(5)
ms, seq, rc = call("Y-S2", channelId="4", dealerBranchCode="A77820002MN",
                   noOfMsisdn=8, commonPoolFlag="Y")
hA = sum(1 for m in ms if m in Aset)
hD = sum(1 for m in ms if m in Dset)
verdicts.append((f"Y-S2 复核: 渠道={hA}/3, dealer={hD}/3 (开发口径期望两者均=3)",
                 "PASS" if (hA == 3 and hD == 3) else
                 f"FAIL(渠道腿{'仍缺失' if hA == 0 else '部分'}; dealer OK)"))

sec("6. S3 insufficient recheck: fresh stock 3, n=5, pool=N")
free(D)
D2 = alloc(63656, 3)
D2set = set(D2)
ms, seq, rc = call("Y-S3-n5", channelId="4", dealerBranchCode="A77820002MN",
                   noOfMsisdn=5, commonPoolFlag="N")
hD = sum(1 for m in ms if m in D2set)
verdicts.append((f"S3 不足复确认: count={len(ms)}, dealer={hD}/3 "
                 f"(开发口径'查询不到返回空' vs 实测部分返回)",
                 "部分返回(歧义维持)" if (len(ms) == 3 and hD == 3) else
                 f"其他({len(ms)},{hD})"))

sec("7. teardown")
free(A)
free(D2)
setcfg(orig or "Y")
release_t(A + D2)

B()
print("==== FINAL VERDICTS (dev-report-aligned) ====")
for name, v in verdicts:
    print(f"[{v}] {name}")
print("DONE")
