# -*- coding: utf-8 -*-
"""端到端联调脚本: 通过 mcpo HTTP 调用全部 9 个 Tool（可见性/只读/拦截/写预览）。
C1 后: 8→9 Tool（新增只读 kb_search）。"""
import argparse
import json
import sys
import urllib.request
import urllib.error

sys.stdout.reconfigure(encoding="utf-8")

BASE = "http://127.0.0.1:8010/apifox-agent-bss"
API_KEY = None
OUT = "_tools/mcpo_e2e_result.json"


def call(path, body=None, method=None, api_key=None):
    url = f"{BASE}{path}"
    data = None
    if body is not None:
        data = json.dumps(body).encode()
    req = urllib.request.Request(url, data=data, method=method or
                                 ("POST" if body is not None else "GET"))
    key = api_key if api_key is not None else API_KEY
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=90) as r:
            raw = r.read().decode("utf-8", errors="replace")
            try:
                return r.status, json.loads(raw)
            except ValueError:
                return r.status, {"non_json": raw[:120]}
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read().decode("utf-8"))
        except Exception:
            return e.code, {"raw": str(e)}
    except Exception as e:
        return 0, {"error": f"{type(e).__name__}: {e}"}


def call_nokey(path, body=None):
    return call(path, body, api_key="")


def main():
    global API_KEY
    ap = argparse.ArgumentParser()
    ap.add_argument("--api-key", default=None)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    API_KEY = a.api_key

    results = {}
    checks = []

    def check(name, cond, detail=""):
        checks.append({"check": name, "pass": bool(cond), "detail": str(detail)[:200]})
        print(("PASS " if cond else "FAIL ") + name +
              (f" | {str(detail)[:120]}" if detail else ""))

    # ---------- 0. health / auth ----------
    # 文档页默认公开（FastAPI 默认; --strict-auth 才扩展到 docs）;
    # 保护面在 Tool 端点: nokey->401, badkey->403
    st, _ = call("/docs")
    check("mcpo-alive (sub-app /docs HTTP 200)", st == 200, st)
    st2, r2 = call_nokey("/db_query", {"sql": "SELECT 1 FROM DUAL"})
    check("tool no-key -> 401", st2 == 401, (st2, r2))
    st3, r3 = call("/db_query", {"sql": "SELECT 1 FROM DUAL"}, api_key="wrong")
    check("tool bad-key -> 403", st3 == 403, (st3, r3))

    st, openapi = call("/openapi.json")
    tool_paths = sorted((openapi.get("paths", {}) or {}).keys()) if st == 200 else []
    check("openapi.json exported", st == 200, f"{len(tool_paths)} paths")
    results["openapi_paths"] = tool_paths

    # ---------- 1. Tool 可见性: 9 个 (C1: +kb_search) ----------
    expected = {"db_schema_discover", "db_query", "openapi_lookup", "crm_auth",
                "bss_api_read", "kb_search", "config_toggle_evict",
                "stock_mirror_ops", "baseline_restore"}
    found = set()
    for p in tool_paths:
        seg = p.strip("/").split("/")
        if len(seg) == 1:
            found.add(seg[0])
    check("9 tools visible", found == expected,
          f"found={sorted(found)} expected={sorted(expected)}")
    results["tools_visible"] = sorted(found)

    # ---------- 2. 只读 5 个 ----------
    # db_schema_discover (tables only, light)
    st, r = call("/db_schema_discover", {"tables": "CRM.ACC_NBR"})
    check("db_schema_discover ok", st == 200 and r.get("ok") is True,
          json.dumps(r)[:150] if st != 200 or not r.get("ok") else "ok")

    # db_query
    st, r = call("/db_query", {"sql": "SELECT COUNT(*) AS N FROM CRM.ACC_NBR"})
    check("db_query ok", st == 200 and r.get("ok") is True,
          json.dumps(r)[:150] if not r.get("ok") else "ok")
    results["db_query"] = r

    # openapi_lookup
    st, r = call("/openapi_lookup", {"q": "msisdn", "list_only": True, "limit": 5})
    check("openapi_lookup ok", st == 200 and r.get("ok") is True,
          json.dumps(r)[:150] if not r.get("ok") else "ok")

    # crm_auth get_token (real login)
    # crm_auth 治理口径双合规: 有凭据→ok=true 且 token 掩码回显;
    # 无凭据→ok=false 显式失败但不崩溃、无凭据泄漏。两分支都算 PASS。
    st, r = call("/crm_auth", {"action": "get_token"})
    blob = json.dumps(r).lower()
    governed = st == 200 and (
        (r.get("ok") is True and "token_masked" in json.dumps(r.get("data", {})))
        or (r.get("ok") is False and "password" not in blob))
    check("crm_auth governed (masked token or explicit error)", governed,
          json.dumps(r)[:150])
    results["crm_auth"] = r

    # bss_api_read TRUNK
    st, r = call("/bss_api_read", {"path": "queryMsisdnList",
                                   "params": {"msisdn": "41668"},
                                   "env": "TRUNK"})
    check("bss_api_read TRUNK ok", st == 200 and r.get("ok") is True,
          json.dumps(r)[:150] if not r.get("ok") else "ok")
    results["bss_api_read"] = r

    # kb_search (C1: RAG 通道; 引用格式 文件#L起-止)
    st, r = call("/kb_search", {"query": "dealerBranchCode 冲突 废止",
                                 "domain": "rules", "top": 3})
    kbs_ok = st == 200 and r.get("ok") is True and \
        "#L" in json.dumps(r.get("data", {}).get("results", ""))
    check("kb_search ok (file#L citation)", kbs_ok, json.dumps(r)[:150])
    results["kb_search"] = r

    # ---------- 3. 10.25.x.x 拦截 ----------
    # 3a: params 值带商用 host
    st, r = call("/bss_api_read", {"path": "queryMsisdnList",
                                   "params": {"redirect": "http://10.25.1.5/x"},
                                   "env": "TRUNK"})
    blocked = st == 200 and r.get("ok") is False and "10.25" in str(r.get("error", ""))
    check("bss_api_read params 10.25 blocked", blocked, json.dumps(r)[:150])

    # 3b: path 带 10.25
    st, r = call("/bss_api_read", {"path": "http://10.25.9.9:9097/api/transferRest/foo",
                                   "env": "TRUNK"})
    blocked = st == 200 and r.get("ok") is False and "10.25" in str(r.get("error", ""))
    check("bss_api_read path 10.25 blocked", blocked, json.dumps(r)[:150])

    # 3c: BETA env 已移出白名单
    st, r = call("/bss_api_read", {"path": "queryMsisdnList",
                                   "params": {"msisdn": "41668"}, "env": "BETA"})
    blocked = st == 200 and r.get("ok") is False and ("白名单" in str(r.get("error", ""))
                                                      or "BETA" in str(r.get("error", "")))
    check("env BETA rejected (whitelist)", blocked, json.dumps(r)[:150])

    # 3d: PREPROD 未配置地址 → 显式拒绝
    st, r = call("/bss_api_read", {"path": "queryMsisdnList",
                                   "params": {"msisdn": "41668"}, "env": "PREPROD"})
    blocked = st == 200 and r.get("ok") is False
    check("env PREPROD (no URL) explicit reject", blocked, json.dumps(r)[:150])

    # ---------- 4. 写 Tool 预览拦截 ----------
    st, r = call("/config_toggle_evict", {"value": "N"})
    prev = st == 200 and r.get("ok") is True and "preview" in json.dumps(r).lower()
    check("config_toggle_evict unconfirmed -> preview only", prev,
          json.dumps(r)[:200])

    st, r = call("/stock_mirror_ops", {"action": "allocate", "org_id": 63656,
                                       "count": 1})
    prev = st == 200 and (r.get("ok") is False or
                          "preview" in json.dumps(r).lower() or
                          "confirm" in json.dumps(r).lower())
    check("stock_mirror_ops unconfirmed -> preview only", prev, json.dumps(r)[:200])
    results["stock_mirror_preview"] = r

    st, r = call("/baseline_restore", {"msisdn": "011480007902",
                                       "confirmed": False})
    body = json.dumps(r).lower()
    prev = st == 200 and (r.get("ok") is False or "preview" in body or
                          "confirm" in body)
    check("baseline_restore unconfirmed -> preview only", prev, json.dumps(r)[:250])
    results["baseline_preview"] = r

    # ---------- 5. 汇总 ----------
    npass = sum(1 for c in checks if c["pass"])
    summary = {"total": len(checks), "pass": npass, "fail": len(checks) - npass,
               "checks": checks}
    results["summary"] = summary
    json.dump(results, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"\n== {npass}/{len(checks)} PASS ==  results -> {a.out}")
    return 0 if npass == len(checks) else 1


if __name__ == "__main__":
    sys.exit(main())
