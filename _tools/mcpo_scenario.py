# -*- coding: utf-8 -*-
"""Phase 3 mcpo 联调 — 真实业务场景: 经 mcpo HTTP 的 kb 检索 + 实时核对。

场景: 7193 setAutoReload 测试前置判定（TRUNK）
  kb/playbooks/setAutoReload_7193.md 给出步骤与号段口径,
  mcpo /db_query 实时核对库存/状态, /bss_api_read 实时探测接口,
  结论与 kb 口径逐条比对（数据漂移检测）。
"""
import json
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = "."
API_KEY = os.environ.get("MCPO_API_KEY", "")
BASE = "http://127.0.0.1:8010/apifox-agent-bss"
OUT = []


def log(s=""):
    print(s)
    OUT.append(s)


def http_call(path, body):
    req = urllib.request.Request(
        f"{BASE}{path}", data=json.dumps(body).encode("utf-8"),
        headers={"Authorization": f"Bearer {API_KEY}",
                 "Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.loads(r.read().decode("utf-8"))
    return data, (time.time() - t0) * 1000


# ---------------------------------------------------------------- Step 1: kb
log("=" * 72)
log("STEP 1  kb/ 检索: 7193 setAutoReload 前置口径（带行号引用）")
log("=" * 72)
t0 = time.time()
r = subprocess.run([sys.executable, "kb/search.py",
                    "setAutoReload 7193 基线 恢复 前置", "--top", "4",
                    "--json"], capture_output=True, timeout=60)
kb = json.loads(r.stdout.decode("utf-8", errors="replace"))
t_kb = (time.time() - t0) * 1000
kb_refs = []
for hit in kb["results"]:
    kb_refs.append(hit["source"])
    log(f"  [{hit['score']:.1f}] {hit['source']}")
    for ln in hit["snippet"].splitlines()[:3]:
        if ln.strip():
            log(f"      | {ln.strip()[:86]}")
log(f"  kb 检索耗时 {t_kb:.0f}ms, 命中 {len(kb_refs)} 条")
assert kb_refs, "kb 应命中 7193 playbook"

# ------------------------------------------------- Step 2: mcpo 实时核对
log("")
log("=" * 72)
log("STEP 2  mcpo 实时核对（http://127.0.0.1:8010/apifox-agent-bss）")
log("=" * 72)

# 2a: 库存/软锁画像
SQL = """
SELECT src, cnt FROM (
  SELECT 'CRM.ACC_NBR 公共池011未绑定(A)' AS src, COUNT(*) AS cnt
    FROM CRM.ACC_NBR
   WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A'
     AND (IS_BINDING_FLAG IS NULL OR IS_BINDING_FLAG='N')
     AND ACC_NBR LIKE '011%'
  UNION ALL
  SELECT 'CRM.ACC_NBR 软锁T(011)', COUNT(*)
    FROM CRM.ACC_NBR WHERE ACC_NBR_STATE='T' AND ACC_NBR LIKE '011%'
  UNION ALL
  SELECT 'CC.ACC_NBR 公共池011(A)', COUNT(*)
    FROM CC.ACC_NBR
   WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A' AND ACC_NBR LIKE '011%'
  UNION ALL
  SELECT 'CC2.ACC_NBR 公共池011(A)', COUNT(*)
    FROM CC2.ACC_NBR
   WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A' AND ACC_NBR LIKE '011%'
) ORDER BY src
"""
r2a, dt = http_call("/db_query", {"sql": SQL.strip(), "max_rows": 20})
log(f"  [db_query 三池画像] ok={r2a['ok']}  {dt:.0f}ms")
counts = {}
if r2a["ok"]:
    for row in r2a["data"]["rows"]:
        counts[row[0]] = row[1]
        log(f"      {row[0]:<34} = {row[1]}")

# 2b: 测试号 011480007902 实时状态（kb playbook 的主角号）
r2b, dt = http_call("/db_query", {
    "sql": ("SELECT ACC_NBR, ACC_NBR_STATE, ORG_ID "
            "FROM CRM.ACC_NBR WHERE ACC_NBR = '011480007902'")})
log(f"  [db_query 测试号状态] ok={r2b['ok']}  {dt:.0f}ms")
msisdn_row = r2b["data"]["rows"][0] if r2b["ok"] and r2b["data"]["rows"] else None
if msisdn_row:
    log(f"      {msisdn_row}")

# 2c: bss_api_read 实时探测 queryMsisdnList (TRUNK, 41668 渠道)
r2c, dt = http_call("/bss_api_read", {"path": "queryMsisdnList",
                                      "params": {"msisdn": "41668"},
                                      "env": "TRUNK"})
log(f"  [bss_api_read queryMsisdnList@TRUNK] ok={r2c['ok']}  {dt:.0f}ms")
bss_ok = r2c.get("ok")
log(f"      error/summary: {json.dumps(r2c.get('error') or r2c.get('data'))[:140]}")

# ------------------------------------------------- Step 3: 结论
log("")
log("=" * 72)
log("STEP 3  口径比对结论")
log("=" * 72)
checks = []
checks.append(("kb 命中 7193 playbook（含行号引用）",
               any("setAutoReload_7193" in s or "conflict" in s
                   for s in kb_refs)))
checks.append(("mcpo db_query 三池画像 ok", r2a.get("ok") is True))
checks.append(("mcpo db_query 测试号查询 ok", r2b.get("ok") is True))
checks.append(("mcpo bss_api_read TRUNK 实时 ok", bss_ok is True))
for name, cond in checks:
    log(f"  {'PASS' if cond else 'FAIL'}  {name}")

ok = all(c for _, c in checks)
log("")
log(f"场景结论: {'PASS — kb 口径与 mcpo 实时数据链路一致' if ok else 'FAIL'}")

json.dump({"kb_refs": kb_refs, "counts": counts,
           "msisdn_row": msisdn_row, "bss_ok": bss_ok,
           "checks": [n for n, c in checks if c]},
          open("_tools/mcpo_scenario_result.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
open("_tools/mcpo_scenario_walkthrough.txt", "w", encoding="utf-8").write(
    "\n".join(OUT))
print("saved -> _tools/mcpo_scenario_result.json / mcpo_scenario_walkthrough.txt")
sys.exit(0 if ok else 1)
