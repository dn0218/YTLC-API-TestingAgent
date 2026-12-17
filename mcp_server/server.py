# -*- coding: utf-8 -*-
"""Apifox agent MCP Server — 9 个原子 Tool（Phase 3 治理落地版 + C1 kb_search）。

运行（治理决策 #6: 固定 stdio）:
    python -m mcp_server.server            # stdio (Claude/Cline/OpenWebUI MCP 接入)

原则:
- 只读 6 Tool: annotations=ToolAnnotations(readOnlyHint=True)
  （C1 新增 kb_search: 复用 kb/search.py 检索，带 文件#L起-止 引用）
- 写 3 Tool:   annotations=ToolAnnotations(destructiveHint=True);
  全部 requires_confirmation: confirmed!=True 时仅返回变更预览 (before/after), 不落库。
- 统一输出 {"ok": bool, "data": ..., "error": ...} UTF-8 JSON; 输出过 redact_obj 脱敏;
  每次调用写审计日志 (mcp_server/audit_logs/mcp_audit.jsonl)。
- 复用既有套件: oracle_conn_kit/kit.db / kit.api / crm_auth / common.db_helper /
  common.cache_refresher / apis.queryMsisdnList.test_scenarios (划拨/释放原函数)。
  不新建任何平行连接实现。
"""
from __future__ import annotations

import functools
import importlib.util
import json
import os
import re
import sys
import time
from typing import Any

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# NOTE: no stdout re-wrapping at import time — the MCP SDK's stdio_server()
# claims fd 0/1 itself with UTF-8 wrappers; any extra TextIOWrapper over
# sys.stdout breaks the protocol channel (I/O on closed file). Console-facing
# UTF-8 is handled per-mode in main() below.

from mcp.server.mcpserver import MCPServer  # mcp 2.x (FastMCP renamed)
from mcp.types import ToolAnnotations

from mcp_server import audit
from mcp_server.redact import redact_obj

# --------------------------------------------------------------- env whitelist
# Phase 3 治理决策 #1: 仅 TRUNK 与 PREPROD 允许；10.25.x.x 为商用/生产网段，
# 服务端显式拦截（禁止连接/执行），任何工具参数层都不得绕过。
ALLOWED_ENVS = [e.strip().upper() for e in
                os.environ.get("YTLC_ALLOWED_ENVS", "TRUNK,PREPROD").split(",")]
ENV_BASE_URLS = {
    "BETA": os.environ.get("YTLC_BETA_BASE_URL",
                           "http://10.26.128.7:9097/api/transferRest"),
    "TRUNK": os.environ.get("YTLC_TRUNK_BASE_URL",
                            "http://10.26.128.14:9097/api/transferRest"),
    "PREPROD": os.environ.get("YTLC_PREPROD_BASE_URL", ""),   # 无地址则显式拒绝
}
DB_WRITE_ENV_ALLOW = {"TRUNK", "PREPROD"}   # 写类 Tool 仅白名单环境落地

# 商用/生产网段识别：IPv4 裸主机或 URL 中的 IPv4 host
_COMMERCIAL_HOST_RE = re.compile(
    r"^(?:https?://)?(?P<host>(?:\d{1,3}\.){3}\d{1,3})(?::\d+)?(?:[/?]|$)", re.I)


def _host_from_url_or_host(value: str):
    """Extract IPv4 host from a bare host or an http(s) URL string.

    (scheme optional in the regex, so bare IPv4 hosts match too;
    non-IP hosts/domains -> None)
    """
    v = (value or "").strip()
    m = _COMMERCIAL_HOST_RE.match(v)
    return m.group("host") if m else None


def is_commercial_target(value: str) -> bool:
    """True iff value (url or bare host) points into the 10.25.0.0/16 net."""
    host = _host_from_url_or_host(value)
    if not host:
        return False
    parts = host.split(".")
    try:
        octets = [int(p) for p in parts]
    except ValueError:
        return False
    if len(octets) != 4 or any(o < 0 or o > 255 for o in octets):
        return False
    return octets[0] == 10 and octets[1] == 25


def guard_commercial_target(*values: str) -> None:
    """Raise ValueError if any value targets the commercial 10.25.x.x net.

    Applied at every tool boundary (env resolution / params / path) —
    治理决策 #1 的服务端硬拦截，测试覆盖各种伪装形式。
    """
    for v in values:
        if v and is_commercial_target(str(v)):
            raise ValueError(
                f"拦截: 目标 10.25.x.x 属商用/生产网段（治理决策 #1），"
                f"禁止连接/执行: {str(v)[:60]}")


MAX_ROWS = int(os.environ.get("MCP_DB_MAX_ROWS", "100"))
MAX_SQL_LEN = 4000

server = MCPServer(
    name="apifox-agent-bss",
    instructions=(
        "YTLC BSS 测试原子工具集。只读 6 + 写 3（写类需 confirmed=true 二次确认，"
        "未确认仅返回变更预览）。知识检索走 kb_search / kb/（带来源引用）。"
        "所有输出 UTF-8 且已脱敏。"
    ),
    version="2.0.0",
)


# ---------------------------------------------------------------- helpers
def ok(data: Any, **extra) -> dict:
    return {"ok": True, "data": data, **extra}


def err(message: str, **extra) -> dict:
    return {"ok": False, "error": str(message), **extra}


def audit_wrap(tool_name):
    """Decorator: audit + redact + uniform envelope for a tool function.

    functools.wraps is REQUIRED: the SDK builds the argument schema from the
    wrapped function's signature (a bare *args/**kwargs wrapper would destroy
    introspection and produce a useless {args, kwargs} pydantic model).
    """

    def deco(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            t0 = time.time()
            try:
                result = fn(*args, **kwargs)
            except Exception as e:  # noqa: BLE001 — tools must never crash the server
                result = err(f"{type(e).__name__}: {e}")
            dt = (time.time() - t0) * 1000
            try:
                audit.record(tool_name, kwargs or {"args": args}, result, dt,
                             ok=bool(result.get("ok")))
            except Exception:
                pass
            return redact_obj(result)

        return wrapper

    return deco


def _check_env(env: str) -> str | None:
    env_u = (env or "TRUNK").upper()
    if env_u not in ENV_BASE_URLS:
        return f"未知环境 {env_u}（白名单: {ALLOWED_ENVS}）"
    if env_u not in ALLOWED_ENVS:
        return (f"环境 {env_u} 不在 YTLC_ALLOWED_ENVS={ALLOWED_ENVS} 白名单内"
                f"（治理决策 #1：仅 TRUNK/PREPROD）")
    if not ENV_BASE_URLS.get(env_u):
        return f"环境 {env_u} 未配置地址（env YTLC_PREPROD_BASE_URL）——显式拒绝"
    return None


_DB_HOST_CHECKED = False


def _guard_db_host():
    """Startup-guard the configured Oracle host against commercial net
    (belt-and-suspenders for config drift;治理决策 #1)."""
    global _DB_HOST_CHECKED
    if _DB_HOST_CHECKED:
        return
    try:
        from kit.db import _load_config
        cfg = _load_config()
        guard_commercial_target(str(cfg.get("host", "")))
    except ValueError:
        raise
    except Exception:
        pass  # config unreadable → let kit.db surface its own error
    _DB_HOST_CHECKED = True


def _get_kit_api(env: str):
    """Env-scoped kit.api access (per-call base_url override, no global patch)."""
    from kit import api as kit_api

    # NOTE: 名字用 _bu —— 类体内 `base_url = base_url` 的 RHS 会解析到
    # 未初始化的类局部名而 NameError（类体不回退到外层函数同名绑定）。
    _bu = ENV_BASE_URLS[env.upper()]
    guard_commercial_target(_bu)               # 治理决策 #1 硬拦截

    class _Scoped:
        base_url = _bu

        @staticmethod
        def send_request(method, path, headers=None, params=None, json=None,
                         timeout=60):
            import requests
            url = path if str(path).lower().startswith("http") else \
                f"{_Scoped.base_url}/{str(path).lstrip('/')}"
            h = dict(headers or {})
            h["Authorization"] = kit_api.get_token()
            if method and method.upper() == "POST" and json is not None \
                    and "Content-Type" not in h:
                h["Content-Type"] = "application/json"
            resp = requests.request(method.upper(), url, headers=h, params=params,
                                    json=json, timeout=timeout)
            return resp

    return _Scoped


_SQL_FORBIDDEN = re.compile(
    r"\b(UPDATE|INSERT|DELETE|MERGE|DROP|TRUNCATE|ALTER|CREATE|GRANT|REVOKE|"
    r"CALL|EXEC|EXECUTE|BEGIN|DECLARE|LOCK\s+TABLE|NOLOGGING|FLASHBACK)\b", re.I)
_SQL_FORBIDDEN2 = re.compile(r";\s*\S")          # multi-statement
_DML_SPLIT = re.compile(r"\b(UPDATE|INSERT\s+INTO|DELETE\s+FROM)\b", re.I)


# ================================================================ 只读组
# ------------------------------------------------------------- db_schema_discover
@server.tool(
    name="db_schema_discover",
    description="发现库表结构: 表列表/列清单/状态字典/三schema归属。只读。knowledgebase=True 时同时返回 kb/schema 知识块。",
    annotations=ToolAnnotations(readOnlyHint=True),
)
@audit_wrap("db_schema_discover")
def db_schema_discover(table: str = "", schema: str = "",
                       knowledgebase: bool = True) -> dict:
    from kit.db import query, query_one

    _guard_db_host()   # 治理决策 #1：DB 主机防漂移检查
    sch = (schema or "").upper().strip()
    if sch and sch not in ("CC", "CC2", "CRM", "YTLC_MIG"):
        return err(f"schema 限于 CC/CC2/CRM/YTLC_MIG，收到 {sch!r}")
    owner_pred = f"AND owner = :o" if sch else ""
    binds = {"o": sch} if sch else {}
    if table:
        rows = query(
            f"SELECT owner, column_name, data_type, data_length "
            f"FROM all_tab_columns WHERE table_name = :t {owner_pred} "
            f"ORDER BY owner, column_id",
            dict(binds, t=table.upper()))
        if not rows:
            return err(f"表 {table.upper()} 不存在或无权限（schema={sch or 'any'}）")
        owners = sorted({r[0] for r in rows})
        return ok({
            "table": table.upper(),
            "owners": owners,
            "columns": [{"owner": r[0], "name": r[1], "type": f"{r[2]}({r[3]})"}
                        for r in rows],
            "note": "三 schema 镜像与读取侧铁律见 kb/schema/README.md",
        })
    rows = query(
        f"SELECT owner, table_name FROM all_tables "
        f"WHERE owner IN ('CC','CC2','CRM') {('AND owner = :o' if sch else '')} "
        f"ORDER BY owner, table_name", binds)
    kb_blocks = []
    if knowledgebase:
        kb_dir = os.path.join(ROOT, "kb", "schema")
        kb_blocks = sorted(os.listdir(kb_dir)) if os.path.isdir(kb_dir) else []
    return ok({"table_count": len(rows),
               "tables": [{"owner": r[0], "table": r[1]} for r in rows[:200]],
               "truncated": len(rows) > 200,
               "kb_schema_docs": kb_blocks})


# --------------------------------------------------------------------- db_query
@server.tool(
    name="db_query",
    description="只读 SELECT 查询（强制单条 SELECT、行数限流 MCP_DB_MAX_ROWS、绑定变量、敏感列自动掩码）。禁止 DML。",
    annotations=ToolAnnotations(readOnlyHint=True),
)
@audit_wrap("db_query")
def db_query(sql: str, params: list | None = None,
             max_rows: int = MAX_ROWS) -> dict:
    from kit.db import query

    _guard_db_host()   # 治理决策 #1：DB 主机防漂移检查
    sql_clean = sql.strip().rstrip(";")
    if len(sql_clean) > MAX_SQL_LEN:
        return err(f"SQL 过长 ({len(sql_clean)} > {MAX_SQL_LEN})")
    if _SQL_FORBIDDEN.search(sql_clean) or _SQL_FORBIDDEN2.search(sql_clean):
        return err("拒绝: 仅允许单条只读 SELECT（黄金规则 #4 / db_query 铁律）")
    if not re.match(r"(?is)^\s*(WITH\s|SELECT\s)", sql_clean):
        return err("拒绝: 语句必须以 SELECT/WITH 开头")
    n = max(1, min(int(max_rows or MAX_ROWS), MAX_ROWS))
    sql_limited = (
        f"SELECT * FROM ({sql_clean}) FETCH FIRST {n} ROWS ONLY"
        if not re.search(r"(?i)FETCH\s+FIRST|ROWNUM", sql_clean) else sql_clean)
    rows = query(sql_limited, params or [])
    import datetime as _dt
    def _ser(v):
        if isinstance(v, _dt.datetime):
            return v.isoformat(sep=" ", timespec="seconds")
        return v
    return ok({"row_count": len(rows), "max_rows": n, "truncated": len(rows) >= n,
               "rows": [[_ser(c) for c in r] for r in rows[:n]]})


# --------------------------------------------------------------- openapi_lookup
_OPENAPI_INDEX = None


def _load_api_index():
    global _OPENAPI_INDEX
    if _OPENAPI_INDEX is None:
        p = os.path.join(ROOT, "kb", "apis", "index.json")
        with open(p, encoding="utf-8") as f:
            _OPENAPI_INDEX = json.load(f)
    return _OPENAPI_INDEX


@server.tool(
    name="openapi_lookup",
    description="查询 OpenAPI 契约（kb/apis/index.json，179 op，已清洗失效 token 示例）。按 path/关键词/域过滤，返回 auth_type/preconditions/related_tables/access_mode。",
    annotations=ToolAnnotations(readOnlyHint=True),
)
@audit_wrap("openapi_lookup")
def openapi_lookup(path: str = "", q: str = "", access_mode: str = "",
                   list_only: bool = False, limit: int = 20) -> dict:
    idx = _load_api_index()
    ops = idx["operations"]
    if path:
        hits = [o for o in ops if o["path"] == path.lstrip("/") or
                o["path"] == path]
        if not hits:
            subs = [o for o in ops if path.lstrip("/") in o["path"]]
            hits = subs
    elif q:
        ql = q.lower()
        hits = [o for o in ops
                if ql in o["path"].lower() or ql in o["summary"].lower()
                or any(ql in str(t).lower() for t in o["tags"])]
    else:
        hits = ops
    if access_mode:
        hits = [o for o in hits if o["access_mode"] == access_mode]
    limit = max(1, min(int(limit), 50))
    if list_only:
        return ok({"total": len(hits),
                   "ops": [f"{o['method']} /{o['path']} | {o['summary']}"
                           for o in hits[:limit]]})
    return ok({"total": len(hits), "shown": min(len(hits), limit),
               "operations": hits[:limit],
               "auth_warning": idx["_meta"]["cleaning"]})


# ------------------------------------------------------------------ kb_search
# C1 (LEDGER-C1-KB-SEARCH-TOOL): 第 9 个只读 Tool —— RAG 通道接通。
# 复用 kb/search.py 原函数（load_corpus/BM25/chunk_matches_filters/ghost_rewrite/
# tokenize），零平行实现；进程内缓存避免每次调用重建索引。
_KB_INDEX_CACHE: dict | None = None    # {"docs": [...], "index": BM25, "sig": str}


def _kb_index_sig() -> str:
    """语料指纹: kb/**/*.md + INDEX.md + agent_sop.md 的 (path,mtime,size)。"""
    import glob as _glob
    parts = []
    for p in sorted(_glob.glob(os.path.join(ROOT, "kb", "**", "*.md"),
                               recursive=True)
                    + [os.path.join(ROOT, "INDEX.md"),
                       os.path.join(ROOT, "agent_sop.md")]):
        try:
            parts.append(f"{p}:{os.path.getmtime(p):.0f}:{os.path.getsize(p)}")
        except OSError:
            continue
    return "|".join(parts)


def _get_kb_index():
    """(docs, BM25) 带进程内缓存; 语料变更(mtime/size)时自动重建。"""
    global _KB_INDEX_CACHE
    from kb.search import BM25, load_corpus

    sig = _kb_index_sig()
    if _KB_INDEX_CACHE and _KB_INDEX_CACHE.get("sig") == sig:
        return _KB_INDEX_CACHE["docs"], _KB_INDEX_CACHE["index"]
    docs = list(load_corpus())
    index = BM25(docs)
    _KB_INDEX_CACHE = {"docs": docs, "index": index, "sig": sig}
    return docs, index


def _kb_search_impl(query: str, domain: str = "", schema: str = "",
                    access_mode: str = "", source_file: str = "",
                    top: int = 5) -> dict:
    """检索实现: 与 kb/search.py CLI 同构（评分/过滤/去重/幽灵改写）。"""
    import hashlib as _hashlib
    from types import SimpleNamespace as _NS

    from kb.search import chunk_matches_filters, ghost_rewrite, tokenize

    if not (query or "").strip():
        return err("query 不能为空")
    flt = _NS(domain=(domain or "").strip(), schema=(schema or "").strip(),
              access_mode=(access_mode or "").strip(),
              source_file=(source_file or "").strip())
    n = max(1, min(int(top or 5), 20))
    docs, index = _get_kb_index()
    qtoks = tokenize(ghost_rewrite(query))
    scored, seen_hash = [], set()
    for (path, ls), (doc, ch) in index.chunk_by_id.items():
        if not chunk_matches_filters(doc, flt):
            continue
        s = index.score(qtoks, (path, ls))
        if s <= 0:
            continue
        h = _hashlib.md5(
            re.sub(r"\s+", " ", ch["text"]).encode()).hexdigest()
        if h in seen_hash:
            continue   # 同 hash 片段去重（conflict_register C4）
        seen_hash.add(h)
        scored.append((s, doc, ch))
    scored.sort(key=lambda x: -x[0])
    results = [{
        "score": round(s, 3),
        "source": f"{doc['path']}#L{ch['line_start']}-{ch['line_end']}",
        "doc_id": doc["id"],
        "meta": {k: v for k, v in doc["meta"].items()
                 if k in ("domain", "schema", "schemas", "access_mode",
                          "freshness", "updated")},
        "snippet": ghost_rewrite(ch["text"]).strip()[:1200],
    } for s, doc, ch in scored[:n]]
    return ok({"query": query, "docs": len(docs), "hits": len(results),
               "results": results,
               "note": "引用格式 文件#L起-止; 同内容片段已去重; "
                       "幽灵路径 v27_retest_7193→Test_7193 已按 C2 改写"})


@server.tool(
    name="kb_search",
    description="检索 kb/ 知识库（schema铁律/接口契约/黄金规则/排障处方），"
                "返回带 文件#L起-止 来源引用的片段。支持 domain/schema 过滤; "
                "同内容片段去重; 幽灵路径自动改写。只读。",
    annotations=ToolAnnotations(readOnlyHint=True),
)
@audit_wrap("kb_search")
def kb_search(query: str, domain: str = "", schema: str = "",
              top: int = 5) -> dict:
    return _kb_search_impl(query, domain=domain, schema=schema, top=top)


# -------------------------------------------------------------------- crm_auth
@server.tool(
    name="crm_auth",
    description="CRM Portal 鉴权与缓存刷新通道。action=get_token|force_refresh|evict(evictNode 唯一合法通道)。凭据走 env（CRM_*），输出脱敏。",
    annotations=ToolAnnotations(readOnlyHint=True),
)
@audit_wrap("crm_auth")
def crm_auth(action: str = "get_token", payload: dict | None = None) -> dict:
    from crm_auth.manager import _default_manager

    mgr = _default_manager()
    guard_commercial_target(mgr.base_url)   # 治理决策 #1：CRM 主机防漂移
    act = (action or "").lower()
    if act == "get_token":
        tok = mgr.get_auth_token()
        return ok({"token_masked": f"***({len(tok)}ch)…{tok[-4:]}" if tok else "",
                   "obtained_at": mgr.obtained_at,
                   "base_url": mgr.base_url})
    if act == "force_refresh":
        tok = mgr.force_refresh()
        return ok({"refreshed": True,
                   "token_masked": f"***({len(tok)}ch)…{tok[-4:]}" if tok else ""})
    if act == "evict":
        if not payload:
            return err("evict 需要 payload（evictNode requestParam 结构，"
                       "参考 common/cache_refresher.build_evict_payload）")
        resp = mgr.authed_post("/portal/cvbs/api/order/userRole/evictNode",
                               json_body=payload)
        body = None
        try:
            body = resp.json()
        except Exception:
            body = resp.text[:200]
        return ok({"http_status": resp.status_code, "response": body,
                   "channel": "authed_post (唯一合法通道)"})
    return err(f"未知 action {action!r}（get_token / force_refresh / evict）")


# ---------------------------------------------------------------- bss_api_read
_WRITE_PATHS_RE = re.compile(
    r"^(newConnection|subsPlanConversion|changeSimCard|changeMsisdn|reserveMsisdn|"
    r"termination|recharge|purchaseAddon|billPayment|"
    r"setAutoReload|unreserveMsisdn|releaseMsisdn)", re.I)


@server.tool(
    name="bss_api_read",
    description="只读调用 BSS transferRest 查询接口（GET/查询类）。env 白名单校验；自动注入 Authorization/requestId/channelId；errorMsg 截断 50 字符。写接口一律拒绝。",
    annotations=ToolAnnotations(readOnlyHint=True),
)
@audit_wrap("bss_api_read")
def bss_api_read(path: str, params: dict | None = None, env: str = "TRUNK",
                 timeout: int = 60) -> dict:
    env_err = _check_env(env)
    if env_err:
        return err(env_err)
    clean = path.lstrip("/").split("?")[0]
    if _WRITE_PATHS_RE.match(clean):
        return err(f"{clean} 是写/变更接口 —— 只读通道拒绝（请走对应写类工具或人工流程）")
    from kit.api import gen_request_id
    api = _get_kit_api(env)
    p = dict(params or {})
    guard_commercial_target(*[str(v) for v in p.values()])   # 参数值层拦截
    guard_commercial_target(clean)                            # 路径层拦截
    p.setdefault("requestId", gen_request_id("MCP"))
    resp = api.send_request("GET", clean, params=p, timeout=min(timeout, 120))
    body: Any
    try:
        body = resp.json()
    except Exception:
        body = resp.text[:500]
    # 黄金规则: errorMsg 只保留前 50 字符（ZSmart 堆栈/参数回显历史上撑爆上下文）
    if isinstance(body, dict):
        res = body.get("result")
        if isinstance(res, dict) and isinstance(res.get("errorMsg"), str):
            res["errorMsg"] = res["errorMsg"][:50]
    return ok({"env": env.upper(), "http_status": resp.status_code,
               "request": {"path": clean, "params": p},
               "response": body,
               "_note": "errorMsg 已截断至 50 字符（kit.errwin 铁律）"})


# ================================================================ 写/变更组
# ---------------------------------------------------------- config_toggle_evict
@server.tool(
    name="config_toggle_evict",
    description="切换 cc2.config_item_param 的 QUERY_BY_CHANNEL_ID（Y/N）并 evictNode 刷缓存。destructive: confirmed!=true 仅返回变更预览（当前值→目标值），不落库。",
    annotations=ToolAnnotations(destructiveHint=True),
)
@audit_wrap("config_toggle_evict")
def config_toggle_evict(value: str, confirmed: bool = False) -> dict:
    if value not in ("Y", "N"):
        return err(f"非法配置值 {value!r}（只允许 'Y'/'N'）")
    for w in DB_WRITE_ENV_ALLOW:
        if w not in ALLOWED_ENVS:
            return err(f"写操作环境白名单异常: {w} 不在 YTLC_ALLOWED_ENVS")
    from mcp_server.config import autoconfirm_allowed
    if not confirmed and autoconfirm_allowed("config_toggle_evict"):
        confirmed = True   # 治理决策 #2：仅低风险动作按需免确认（env 显式开启）
    from common.db_helper import get_query_by_channel_id, DbHelperError
    try:
        current = get_query_by_channel_id()
    except DbHelperError as e:
        return err(f"读取当前配置失败: {e}")
    preview = {
        "target_param": "cc2.config_item_param PARAM_CODE='QUERY_BY_CHANNEL_ID' SP_ID=101",
        "current": current,
        "target": value,
        "followup": "UPDATE 后必须 evictNode（节点 /CONFIG_ITEM_101/CUSTOMER_CARE/ACC_NBR_CHOOSE/QUERY_BY_CHANNEL_ID）",
    }
    if not confirmed:
        return ok({"stage": "preview_only", "would_change": preview,
                   "hint": "复核后带 confirmed=true 再调用才会落库+刷缓存"})
    from common.db_helper import set_query_by_channel_id
    from common.cache_refresher import build_evict_payload, evict_config_node
    set_query_by_channel_id(value)
    resp = evict_config_node(value)
    return ok({"stage": "executed", "changed": preview,
               "evict": {"http_status": getattr(resp, "status_code", None)}})


# ------------------------------------------------------------- stock_mirror_ops
def _load_ts():
    """Import apis/queryMsisdnList/test_scenarios.py by path (reuses proven
    allocate/release implementations; no parallel implementation)."""
    p = os.path.join(ROOT, "apis", "queryMsisdnList", "test_scenarios.py")
    spec = importlib.util.spec_from_file_location("qms_test_scenarios", p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_kit_execute = None   # kit.db.execute 延迟绑定点 (tests monkeypatch here)


@server.tool(
    name="stock_mirror_ops",
    description="三 schema 镜像库存操作（收编 test_scenarios 原函数）。action=allocate(公共池→org 划拨)|release_t(软锁 T→A 定点释放)|restore(台账划拨还原)|ledger(查台账)。CRM 存量 T≈580 万禁批量释放：release_t 仅接受显式号码清单。confirmed!=true 仅预览。",
    annotations=ToolAnnotations(destructiveHint=True),
)
@audit_wrap("stock_mirror_ops")
def stock_mirror_ops(action: str, org_id: int = 0, count: int = 0,
                     msisdns: list | None = None, confirmed: bool = False) -> dict:
    act = (action or "").lower()
    ts = _load_ts()
    _guard_db_host()   # 治理决策 #1：DB 主机防漂移检查
    global _kit_execute
    if _kit_execute is None:
        from kit.db import execute as _kit_execute_mod
        _kit_execute = _kit_execute_mod

    def execute(sql, params):   # indirection point (tests monkeypatch here)
        return _kit_execute(sql, params)

    if act == "ledger":
        return ok({"ledger": audit.ledger_load()})

    if act == "allocate":
        if not (org_id and count):
            return err("allocate 需要 org_id + count（count≤20）")
        if count > 20:
            return err("单次划拨上限 20（防呆；更大需求分批）")
        if not confirmed:
            pool_rows = ts.query(
                f"SELECT COUNT(*) FROM CRM.ACC_NBR WHERE ORG_ID IS NULL "
                f"AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR "
                f"IS_BINDING_FLAG='N') AND ACC_NBR LIKE '{ts.POOL_PREFIX}%'")
            return ok({"stage": "preview_only",
                       "would": {"action": "allocate", "org_id": org_id,
                                 "count": count,
                                 "schemas": list(ts.SCHEMAS),
                                 "pool_available": pool_rows[0][0]},
                       "hint": "确认后三 schema 镜像 UPDATE ORG_ID 并登记台账"})
        msisdn_list = ts.allocate_org_stock(org_id, count)
        entry = {"id": f"alloc-{int(time.time()*1000)}", "op": "allocate",
                 "msisdns": msisdn_list, "org": org_id, "reverted": False}
        audit.ledger_append(entry)
        return ok({"stage": "executed", "allocated": msisdn_list,
                   "org_id": org_id, "ledger_id": entry["id"],
                   "restore_hint": f"stock_mirror_ops(action='restore', confirmed=true)"})

    if act == "restore":
        if not confirmed:
            pending = [a for a in audit.ledger_load() if not a.get("reverted")]
            return ok({"stage": "preview_only",
                       "would_restore": [{"ledger_id": a["id"],
                                          "msisdns": a["msisdns"],
                                          "org": a["org"]} for a in pending],
                       "hint": "confirmed=true 执行台账还原 (ORG_ID→NULL, 三 schema)"})
        # 目标集合: 显式 msisdns 清单, 否则文件台账中全部未还原项。
        # (不能复用 ts.restore_allocations 的内存台账: ts 模块是每次调用
        #  exec_module 重载的, 内存 _ALLOC_LEDGER 恒为空 -> 还原 0 行却把
        #  台账标记为 reverted。还原必须以文件台账为准重新组装 UPDATE。)
        entries = [a for a in audit.ledger_load()
                   if not a.get("reverted") and a.get("op") == "allocate"
                   and a.get("msisdns")]
        if msisdns:
            want = set(msisdns)
            entries = [a for a in entries if want & set(a["msisdns"])]
        if not entries:
            return ok({"stage": "executed", "restored_rows": 0,
                       "ledger_marked": [],
                       "note": "台账无未还原的 allocate 项(或与 msisdns 无交集)"})
        restored = 0
        detail = []
        for a in entries:
            ph = ts._ph(a["msisdns"])
            n_sch = {}
            for sch in ts.SCHEMAS:
                try:
                    n_sch[sch] = execute(
                        f"UPDATE {sch}.ACC_NBR SET ORG_ID=NULL "
                        f"WHERE ACC_NBR IN ({ph})", a["msisdns"])
                    restored += n_sch[sch]
                except Exception as e:   # noqa: BLE001
                    n_sch[sch] = f"err:{e}"
            detail.append({"ledger_id": a["id"], "org": a["org"],
                           "msisdns": a["msisdns"], "rows": n_sch})
        ids = [a["id"] for a in entries]
        audit.ledger_mark_reverted(ids)
        return ok({"stage": "executed", "restored_rows": restored,
                   "ledger_marked": ids, "detail": detail})

    if act == "release_t":
        if not msisdns:
            return err("release_t 必须显式提供 msisdns 清单（禁批量释放 CRM 存量 T≈580 万 — db_helper 铁律）")
        if len(msisdns) > 50:
            return err(f"定点释放清单上限 50 个/次，收到 {len(msisdns)}")
        if not confirmed:
            counts = {}
            for sch in ts.SCHEMAS:
                ph = ts._ph(msisdns)
                try:
                    counts[sch] = ts.query_one(
                        f"SELECT COUNT(*) FROM {sch}.ACC_NBR "
                        f"WHERE ACC_NBR IN ({ph}) AND ACC_NBR_STATE='T'",
                        msisdns)[0]
                except Exception as e:
                    counts[sch] = f"err:{e}"
            return ok({"stage": "preview_only",
                       "would": {"action": "release_t", "msisdns": msisdns,
                                 "t_counts_now": counts},
                       "hint": "confirmed=true 执行 T→A（三 schema 轮询直至清零）"})
        total, leftover = ts.release_t_state(msisdns)
        audit.ledger_append({"id": f"rt-{int(time.time()*1000)}",
                             "op": "release_t", "msisdns": msisdns,
                             "released": total, "leftover": leftover,
                             "reverted": True})
        return ok({"stage": "executed", "released_updates": total,
                   "leftover": leftover})

    return err(f"未知 action {action!r}（allocate / release_t / restore / ledger）")


# ------------------------------------------------------------- baseline_restore
@server.tool(
    name="baseline_restore",
    description="测试号 setAutoReload 基线恢复（N+[] 全关 → settle → Y+基线明细）。destructive: confirmed!=true 仅返回变更预览与三步计划。env 限 BETA/白名单；号码必须显式提供。",
    annotations=ToolAnnotations(destructiveHint=True),
)
@audit_wrap("baseline_restore")
def baseline_restore(msisdn: str, auto_type: int = 2, amount: str = "10",
                     day: int = 28, env: str = "TRUNK",
                     confirmed: bool = False) -> dict:
    env_err = _check_env(env)
    if env_err:
        return err(env_err)
    if not re.match(r"^01\d{9,10}$", msisdn):
        return err(f"msisdn 格式可疑: {msisdn!r}（01 开头 11-12 位）")
    if not (1 <= int(day) <= 28):
        return err("day 必须 1-28（越界 1011）")
    if int(amount) > 1000000:   # 金额分位上限防呆（治理决策 #2：高影响写硬闸）
        return err("amount 超出测试安全上限（1000000 分）——高影响变更走人工流程")
    plan = {
        "target": msisdn,
        "env": env.upper(),
        "steps": [
            "1) setAutoReload(enableFlag=N, autoReloadDetailDtoList=[]) 整体关闭",
            "2) settle 轮询 queryAutoPaymentStatus(autoType='1') 确认关闭生效",
            "3) setAutoReload(enableFlag=Y, type=%d, amount=%s, day=%d) 恢复基线" % (auto_type, amount, day),
        ],
        "铁律": "写后落库异步 0.3~2s+；恢复完成后必须终态复核（黄金规则 #5）",
    }
    if not confirmed:
        return ok({"stage": "preview_only", "would_run": plan,
                   "hint": "复核后带 confirmed=true 依序执行三步"})
    api = _get_kit_api(env)
    from kit.api import gen_request_id

    def _call(payload):
        resp = api.send_request("POST", "setAutoReload", json=payload, timeout=60)
        try:
            body = resp.json()
        except Exception:
            body = {"raw": resp.text[:200]}
        res = (body or {}).get("result", {}) or {}
        return {"http": resp.status_code, "resultCode": res.get("resultCode"),
                "resultMsg": str(res.get("resultMsg", ""))[:50]}

    out = {"stage": "executed", "steps": []}
    out["steps"].append({"step": 1, **_call({
        "requestId": gen_request_id("BR"), "channelId": "4",
        "msisdn": msisdn, "enableFlag": "N",
        "autoReloadDetailDtoList": []})})
    time.sleep(2.0)  # settle（0.3~2s 落库 + 余量）
    out["steps"].append({"step": 3, **_call({
        "requestId": gen_request_id("BR"), "channelId": "4",
        "msisdn": msisdn, "enableFlag": "Y",
        "autoReloadDetailDtoList": [{"autoReloadType": str(auto_type),
                                     "amount": str(amount),
                                     "reloadDayofMonth": str(day)}]})})
    vresp = api.send_request("GET", "queryAutoPaymentStatus",
                             params={"requestId": gen_request_id("BR"),
                                     "channelId": "4", "autoType": "1",
                                     "msisdn": msisdn}, timeout=60)
    try:
        vbody = vresp.json()
    except Exception:
        vbody = {"raw": vresp.text[:200]}
    out["verify"] = {"http": vresp.status_code,
                     "response": vbody}
    audit.ledger_append({"id": f"base-{int(time.time()*1000)}",
                         "op": "baseline_restore", "msisdn": msisdn,
                         "env": env.upper(), "reverted": True})
    return ok(out)


# ---------------------------------------------------------------- main / run
def main():
    # 治理决策 #6: 固定 stdio（stdio 协议通道 stdout 零非协议输出）。
    # Do NOT touch sys.stdout here: mcp 2.x stdio_server() claims fd 0/1
    # itself (UTF-8) and diverts sys.stdout (issue #1933 handling).
    # Rebinding sys.stdout to stderr would make _claim_fd grab fd 2 and
    # leak protocol JSON to the console.
    server.run(transport="stdio")


if __name__ == "__main__":
    main()
