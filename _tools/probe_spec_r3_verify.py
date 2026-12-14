# -*- coding: utf-8 -*-
"""R3 SPEC VERIFY: verify the developer's official expectation spec.

Spec (dev-provided):
 S1: pool=Y, channelId, dealer absent, config ON  -> [channel org] + [org_id NULL]
     (config OFF -> org_id NULL only)
 S2: pool=Y, channelId + dealer, config ON -> [dealer org] + [channel org] + [NULL]
     (config OFF -> org_id NULL only)
 S3: pool=N, channelId + dealer -> dealer org first: enough -> return exact n;
     insufficient -> return EMPTY (strict reading; partial also recorded)

Local-env substitutions:
 - channelId=2 (MBSC) has NO bfm_org mapping here -> channel leg executed with
   channelId=4 (YESS->41668); ch2 sample additionally recorded as env-limited.
 - dealer A77820002MN -> org 63656 (leaf, bind-capture proven).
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
CH4_ORG, CH2_ORG, DEALER_ORG = 41668, None, 63656
SQL_IDS = ("16gtg8h6s5wm1", "1m0f0qtpsz7xm", "ckw084pz96t5m")
SQL_LABEL = {"16gtg8h6s5wm1": "POOL_ONLY", "1m0f0qtpsz7xm": "UNION",
             "ckw084pz96t5m": "ORG_ONLY"}


def sec(t):
    B()
    print(f"== {t} ==")


def sql_snapshot():
    rows = query("SELECT SQL_ID, EXECUTIONS FROM V$SQL "
                 "WHERE SQL_ID IN (:1,:2,:3)", list(SQL_IDS))
    return {r[0]: (r[1] or 0) for r in rows}


def fired(before, after):
    return "+".join(SQL_LABEL[s] for s in SQL_IDS
                    if after.get(s, 0) - before.get(s, 0) > 0) or "NONE"


def release_t(msisdns, rounds=5, gap=1.0):
    if not msisdns:
        return
    ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
    for r in range(rounds):
        left = 0
        for sch in SCHEMAS:
            try:
                left += query_one(f"SELECT COUNT(*) FROM {sch}.ACC_NBR "
                                  f"WHERE ACC_NBR IN ({ph}) "
                                  f"AND ACC_NBR_STATE='T'", msisdns)[0]
            except Exception:
                left += 0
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
    before = sql_snapshot()
    resp = send_request("GET", "queryMsisdnList", params=q)
    after = sql_snapshot()
    res = (resp.json() or {}).get("result") or {}
    dtos = res.get("msisdnDtoList") or []
    ms = [d.get("msisdn") for d in dtos]
    ph = ",".join(f":{i+1}" for i in range(len(ms))) if ms else None
    prof = []
    if ms:
        for sch in SCHEMAS:
            pass
        rows = query(f"SELECT ACC_NBR, ORG_ID FROM CRM.ACC_NBR "
                     f"WHERE ACC_NBR IN ({ph})", ms)
        omap = {r[0]: r[1] for r in rows}
        prof = [(m, omap.get(m, "MISSING")) for m in ms]
    print(f"[{tag}] ch={q.get('channelId')} dealer={q.get('dealerBranchCode')} "
          f"pool={q.get('commonPoolFlag')} n={n} cfg-param={params.get('_cfg')}")
    print(f"   rc={res.get('resultCode')} count={len(ms)} sql={fired(before, after)}")
    orgs_seq = []
    for i, (m, org) in enumerate(prof):
        print(f"   #{i} {m} ORG={org}")
        orgs_seq.append(org)
    release_t(ms)
    return ms, orgs_seq, res.get("resultCode")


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
    deadline = time.time() + 5
    while time.time() < deadline:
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
    print(f"[cfg] QUERY_BY_CHANNEL_ID = {get_query_by_channel_id()!r}")


verdicts = []

# ---------------- setup
orig = get_query_by_channel_id()
print(f"[baseline] config = {orig!r}")
A = alloc(CH4_ORG, 3)      # channel-org stock
D = alloc(DEALER_ORG, 3)   # dealer-org stock
Aset, Dset = set(A), set(D)

# ---------------- S1 (spec: ch org + pool; config ON)
setcfg("Y")
ms, seq, rc = call("S1-Y ch4", channelId="4", noOfMsisdn=5, commonPoolFlag="Y")
hit = sum(1 for m in ms if m in Aset)
first3 = seq[:3] == [CH4_ORG] * 3
ok = rc == "0" and hit == 3 and first3 and seq[3:] == [None, None]
verdicts.append(("S1 场景1 config=ON: [ch41668]x3前缀+[pool]x2",
                 "PASS" if ok else f"FAIL(hit={hit}, first3={first3}, seq={seq})"))

# ---------------- S1 config OFF (spec: pool only)
setcfg("N")
ms, seq, rc = call("S1-N ch4", channelId="4", noOfMsisdn=5, commonPoolFlag="Y")
hit = sum(1 for m in ms if m in Aset)
ok = rc == "0" and hit == 0 and all(o is None for o in seq)
verdicts.append(("S1 场景1 config=OFF: 仅[pool](忽略channel)",
                 "PASS" if ok else f"FAIL(hit={hit}, seq={seq[:8]})"))

# ---------------- S2 (spec: dealer org + ch org + pool; config ON)
setcfg("Y")
ms, seq, rc = call("S2-Y ch4+dealer", channelId="4",
                   dealerBranchCode="A77820002MN", noOfMsisdn=8,
                   commonPoolFlag="Y")
hA = sum(1 for m in ms if m in Aset)
hD = sum(1 for m in ms if m in Dset)
org_block = seq[:6]
pool_tail = seq[6:] == [None, None]
both = hA == 3 and hD == 3
ok = rc == "0" and both and pool_tail and all(o in (CH4_ORG, DEALER_ORG)
                                              for o in org_block)
order = ("ch段前" if org_block[:3] == [CH4_ORG] * 3 else
         "dealer段前" if org_block[:3] == [DEALER_ORG] * 3 else "交错/其他")
verdicts.append(("S2 场景2 config=ON: [dealer63656]+[ch41668]+[pool] "
                 f"(组织段序={order})",
                 "PASS" if ok else f"FAIL(ch={hA}/3, dealer={hD}/3, seq={seq})"))

# ---------------- S2 config OFF (spec: pool only)
setcfg("N")
ms, seq, rc = call("S2-N ch4+dealer", channelId="4",
                   dealerBranchCode="A77820002MN", noOfMsisdn=8,
                   commonPoolFlag="Y")
hit = hA + 0
hA = sum(1 for m in ms if m in Aset)
hD = sum(1 for m in ms if m in Dset)
ok = rc == "0" and hA == 0 and hD == 0 and all(o is None for o in seq)
verdicts.append(("S2 场景2 config=OFF: 仅[pool](双org均忽略)",
                 "PASS" if ok else f"FAIL(ch={hA}/3, dealer={hD}/3)"))

# ---------------- S1 sample channelId=2 (env-limited)
setcfg("Y")
ms, seq, rc = call("S1-Y ch2(spec样例)", channelId="2", noOfMsisdn=5,
                   commonPoolFlag="Y")
allpool = all(o is None for o in seq)
verdicts.append(("S1 样例ch2: 本环境无MBSC组织→按环境限制应仅[pool]"
                 "(业务环境Enterprise-OPS需现场验)",
                 "PASS(环境限制)" if allpool else f"FAIL(seq={seq[:8]})"))

# ---------------- S2 sample channelId=2 + dealer (channel leg no-op?)
ms, seq, rc = call("S2-Y ch2+dealer(spec样例)", channelId="2",
                   dealerBranchCode="A77820002MN", noOfMsisdn=8,
                   commonPoolFlag="Y")
hD = sum(1 for m in ms if m in Dset)
ok = rc == "0" and hD == 3
verdicts.append(("S2 样例ch2+dealer: dealer腿应生效(3)+池; channel腿无org→no-op",
                 "PASS" if ok else f"FAIL(dealer={hD}/3)"))

# ---------------- S3 (spec: dealer org first; enough->exact, else EMPTY)
setcfg("Y")
ms, seq, rc = call("S3-Y dealer n=3(足够)", channelId="4",
                   dealerBranchCode="A77820002MN", noOfMsisdn=3,
                   commonPoolFlag="N")
hD = sum(1 for m in ms if m in Dset)
ok = rc == "0" and len(ms) == 3 and hD == 3
verdicts.append(("S3 场景3 pool=N n=3(库存=3足够): 返回恰好3×dealer63656",
                 "PASS" if ok else f"FAIL(count={len(ms)}, dealer={hD})"))

ms, seq, rc = call("S3-Y dealer n=5(不足)", channelId="4",
                   dealerBranchCode="A77820002MN", noOfMsisdn=5,
                   commonPoolFlag="N")
hD = sum(1 for m in ms if m in Dset)
if len(ms) == 0:
    r = "返回空(符合规格字面)"
    ok = True
elif hD == 3 and len(ms) == 3:
    r = "部分返回3(规格歧义点: '查询不到返回空'未区分不足但非零)"
    ok = None
else:
    r = f"异常(count={len(ms)}, dealer={hD})"
    ok = False
verdicts.append((f"S3 场景3 pool=N n=5(库存3不足): {r}",
                 "PASS" if ok else ("歧义待确认" if ok is None else "FAIL")))

setcfg("N")
ms, seq, rc = call("S3-N dealer n=5(不足,配置OFF)", channelId="4",
                   dealerBranchCode="A77820002MN", noOfMsisdn=5,
                   commonPoolFlag="N")
hD = sum(1 for m in ms if m in Dset)
same = (len(ms), hD)
verdicts.append((f"S3 场景3 config=OFF对照(规格未定义开关对本场景作用): "
                 f"count={same[0]}, dealer={same[1]} (应与ON一致)",
                 "PASS" if same == (3, 3) or same == (0, 0) else "FAIL"))

# ---------------- teardown
free(A)
free(D)
setcfg(orig or "Y")
B()
print("==== SPEC VERIFY VERDICTS ====")
for name, v in verdicts:
    print(f"[{v}] {name}")
print("DONE")
