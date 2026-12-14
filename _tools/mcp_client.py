# -*- coding: utf-8 -*-
"""
mcp_client — 本次《queryMsisdnList 拨乱反正重测》专用的 MCP 调用统一客户端。

通道: mcpo HTTP 网关 (127.0.0.1:8010/apifox-agent-bss)
      -> stdio 子进程 python -X utf8 -m mcp_server.server (cwd=项目根)

职责:
1. 所有调用走 MCP Server 的 Tool 端点 (REST 化封装), 不绕过、不造假;
2. 每次调用记录: 序号/时间/工具名/入参摘要/响应摘要/耗时/护栏命中, 落盘
   _tools/mcp_calls_log.jsonl (供报告《MCP Server 调用审计与生效证明》引用);
3. 服务端侧的审计铁证来自 mcp_server/audit_logs/mcp_audit.jsonl (server.py
   audit_wrap 自动写入), 与本地日志双轨互证 —— 证明"确实走的是 MCP Server"。

凭据: 仅从 .secrets_quarantine/env_extract.json 读 MCPO_API_KEY /
YTLC_TOKEN 到内存, 不打印、不落新盘。
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECRETS = json.load(open(
    os.path.join(ROOT, ".secrets_quarantine", "env_extract.json"),
    encoding="utf-8"))

BASE = "http://127.0.0.1:8010/apifox-agent-bss"
API_KEY = os.environ.get("MCPO_API_KEY", "")
CALL_LOG = os.path.join(ROOT, "_tools", "mcp_calls_log.jsonl")

_seq = 0
_calls = []


def _summary(obj, limit=220):
    """响应摘要: 压缩 JSON, 长列表只留长度。"""
    try:
        s = json.dumps(obj, ensure_ascii=False)
    except Exception:
        s = str(obj)
    if len(s) > limit:
        s = s[:limit] + f"…({len(s)}ch)"
    return s


def _truncate_rows(data):
    """db_query 返回的 rows 太长时压掉 rows 本体, 只留行数。"""
    if isinstance(data, dict) and "rows" in data:
        d = dict(data)
        d["rows"] = f"<{len(data['rows'])} rows omitted>"
        return d
    return data


def call(tool, args=None, timeout=120, tag=""):
    """调用一个 MCP Tool (POST /{tool}), 记录审计行, 返回 (ok, data/error, 元信息)。"""
    global _seq
    _seq += 1
    url = f"{BASE}/{tool}"
    body = json.dumps(args or {}).encode()
    req = urllib.request.Request(url, data=body, method="POST")
    req.add_header("Authorization", f"Bearer {API_KEY}")
    req.add_header("Content-Type", "application/json")
    t0 = time.time()
    status, resp = 0, None
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            status = r.status
            resp = json.loads(r.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        status = e.code
        try:
            resp = json.loads(e.read().decode("utf-8"))
        except Exception:
            resp = {"ok": False, "error": f"HTTP {e.code}"}
    except Exception as e:
        resp = {"ok": False, "error": f"{type(e).__name__}: {e}"}
    dt_ms = (time.time() - t0) * 1000
    ok = bool(resp.get("ok"))
    data = resp.get("data", resp.get("error"))
    err = resp.get("error")
    entry = {
        "seq": _seq,
        "ts": time.strftime("%Y-%m-%d %H:%M:%S"),
        "tool": tool,
        "tag": tag,
        "args": _summary(args or {}, 300),
        "http_status": status,
        "ok": ok,
        "duration_ms": round(dt_ms, 1),
        "result_brief": _summary(_truncate_rows(data) if ok else err, 260),
        "guard_hit": (not ok),
    }
    _calls.append(entry)
    with open(CALL_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    flag = "OK " if ok else "ERR"
    print(f"[MCP#{_seq:02d}] {flag} {tool} ({dt_ms:.0f}ms) {tag}"
          f" -> {entry['result_brief'][:160]}")
    return ok, data, entry


# ------------------------------------------------------------- 便捷封装
def db_query(sql, params=None, tag="", max_rows=100):
    ok, d, m = call("db_query",
                    {"sql": sql, "params": params, "max_rows": max_rows},
                    tag=tag or "db_query")
    if not ok:
        raise RuntimeError(f"MCP db_query 失败: {d}")
    return d["rows"], m


def db_query_one(sql, params=None, tag=""):
    rows, m = db_query(sql, params, tag=tag, max_rows=5)
    return (rows[0] if rows else None), m


def openapi_lookup(path="", q="", tag="", **kw):
    ok, d, m = call("openapi_lookup",
                    dict(path=path, q=q, **kw), tag=tag or "openapi_lookup")
    if not ok:
        raise RuntimeError(f"MCP openapi_lookup 失败: {d}")
    return d, m


def schema_discover(table="", schema="", tag="", knowledgebase=True):
    ok, d, m = call("db_schema_discover",
                    {"table": table, "schema": schema,
                     "knowledgebase": knowledgebase},
                    tag=tag or "db_schema_discover")
    if not ok:
        raise RuntimeError(f"MCP db_schema_discover 失败: {d}")
    return d, m


def crm_auth(action="get_token", tag=""):
    ok, d, m = call("crm_auth", {"action": action}, tag=tag or f"crm_auth:{action}")
    return ok, d, m


def config_toggle(value, confirmed=False, tag=""):
    ok, d, m = call("config_toggle_evict",
                    {"value": value, "confirmed": confirmed},
                    tag=tag or f"config_toggle:{value}")
    return ok, d, m


def config_get(tag=""):
    """读配置基线: 走 MCP db_query (只读), 不私连 DB。"""
    row, m = db_query_one(
        "SELECT PARAM_VALUE FROM cc2.config_item_param "
        "WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID' AND SP_ID=101",
        tag=tag or "config_get")
    return (row[0] if row else None), m


def stock_ops(action, tag="", **kw):
    ok, d, m = call("stock_mirror_ops", dict(action=action, **kw),
                    tag=tag or f"stock:{action}")
    return ok, d, m


def bss_read(path, params, env="TRUNK", tag=""):
    ok, d, m = call("bss_api_read",
                    {"path": path, "params": params, "env": env},
                    tag=tag or f"bss:{path}", timeout=90)
    return ok, d, m


def evict(node_value, tag=""):
    """evictNode 刷缓存: MCP 唯一合法通道是 crm_auth(action='evict')。"""
    from common.cache_refresher import build_evict_payload
    ok, d, m = call("crm_auth",
                    {"action": "evict",
                     "payload": build_evict_payload(node_value)},
                    tag=tag or f"evict:{node_value}", timeout=60)
    return ok, d, m


def calls():
    return list(_calls)


def dump_summary(path=None):
    p = path or os.path.join(
        ROOT, "_tools", "mcp_calls_summary.json")
    json.dump({"total": len(_calls), "calls": _calls},
              open(p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(f"== MCP 调用共 {len(_calls)} 次, 明细 -> {p}")
    return p
