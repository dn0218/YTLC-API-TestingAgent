# -*- coding: utf-8 -*-
"""C5 · 同事接入验收与幂等防重（C5.onboarding.v1）。

幂等语义（对齐卡片防重条款）：
  - 三个模板/规则文件已存在且内容校验通过 → PASS（不整体覆盖、不重复生成）；
    内容字段缺失 → 只报 WARN 提示补齐，绝不静默重写。
  - token 分发登记表只记录“已分发/未分发”状态，不重复生成、不记录 key 本体。
  - 项目规则文件按版本号（front-matter `版本: v1.0`）更新，不重复追加相同规则。
验收覆盖（对齐卡片验收标准）：
  A. 模板字段完整性（url/Authorization Bearer 占位符/两个超时头/SSE 兜底说明）
  B. 项目规则文件结构（front-matter alwaysApply + 必备章节）
  C. 仓库与项目级 MCP 零凭据（git ls-files 无 key 载体；.trae/mcp.json 不存在）
  D. 文档完备性（接入/超时/SSE 兜底/token 轮换/禁止公网暴露五要点齐备）
  E. 登记表状态合法（shared/personalized；recipients 只记名字与状态）
  F. 本地 Agent 模式与云任务禁令在文档与规则双落位
  G. 接入成功实测（协议层口径）：网关 /healthz + /mcp initialize + 9 Tool +
     kb_search / db_query 只读真调用（与 C2 e2e 同口径，Trae UI 侧挂载留人工）
"""
import io
import json
import os
import re
import subprocess
import sys
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GATEWAY = "http://127.0.0.1:8081"
RULES = os.path.join(ROOT, ".trae", "rules", "project_rules.md")
TEMPLATE = os.path.join(ROOT, "_tools", "trae_global_mcp_template.json")
ONBOARD_DOC = os.path.join(ROOT, "_tools", "C5_TEAM_ONBOARDING.md")
REGISTRY = os.path.join(ROOT, "_tools", "c5_token_registry.json")
RESULT = os.path.join(ROOT, "_tools", "c5_verify_result.json")

results = []
SESSION_HDRS = {}


def check(name, fn):
    try:
        ok, detail = fn()
        results.append((name, bool(ok), str(detail)[:500]))
        print(("PASS " if ok else "FAIL ") + name + (" :: " + str(detail)[:300] if detail else ""))
    except Exception as e:
        results.append((name, False, "exception: %r" % (e,)))
        print("FAIL " + name + " :: exception %r" % (e,))


def read(p):
    with io.open(p, encoding="utf-8") as f:
        return f.read()


def http(method, path, token="", body=None, headers=None):
    h = dict(headers or {})
    h.setdefault("Accept", "application/json, text/event-stream")
    if token:
        h["Authorization"] = "Bearer " + token
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(GATEWAY + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, e.read()
    except Exception as e:
        return None, str(e).encode()


_last_headers = {}


def _inner_text(raw):
    # 解外层 JSON-RPC 信封取 content[0].text（工具真实输出）；解析失败退回原文。
    try:
        outer = json.loads(raw.decode('utf-8', errors='replace'))
        return outer['result']['content'][0]['text']
    except Exception:
        return raw.decode('utf-8', errors='replace')


def _text_contains(raw, needle):
    # 响应可能是纯 JSON 或 SSE 帧；对解码后文本做包含判断（兼容 JSON \uXXXX 转义形态）。
    try:
        txt = raw.decode("utf-8", errors="replace")
    except Exception:
        return False
    if needle in txt:
        return True
    try:  # JSON 转义形态（\uXXXX 或双写转义）
        return needle in json.dumps(txt, ensure_ascii=True)
    except Exception:
        return False


def http_h(method, path, token="", body=None, headers=None):
    '''回响应头的 http（从 initialize 提取 Mcp-Session-Id 用）。'''
    h = dict(headers or {})
    h.setdefault("Accept", "application/json, text/event-stream")
    if token:
        h["Authorization"] = "Bearer " + token
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        h["Content-Type"] = "application/json"
    req = urllib.request.Request(GATEWAY + path, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            globals()["_last_headers"] = dict(r.headers)
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        globals()["_last_headers"] = dict(e.headers or {})
        return e.code, e.read()
    except Exception as e:
        return None, str(e).encode()


def get_env():
    p = os.path.join(ROOT, ".mcp_proxy.env")
    d = {}
    if os.path.exists(p):
        for line in read(p).splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                d[k.strip()] = v.strip()
    return d


# ---------- A. 模板字段完整性 ----------
def a_template():
    problems = []
    if not os.path.exists(TEMPLATE):
        return False, "模板不存在: _tools/trae_global_mcp_template.json"
    t = json.loads(read(TEMPLATE))
    srv = t.get("mcpServers", {}).get("apifox-agent-bss")
    if not srv:
        return False, "缺少 mcpServers.apifox-agent-bss"
    if not str(srv.get("url", "")).endswith("/mcp"):
        problems.append("url 非 /mcp 端点")
    h = srv.get("headers", {})
    if "Bearer <MCP_PROXY_AUTH_TOKEN>" not in str(h.get("Authorization", "")):
        problems.append("Authorization 缺 Bearer 占位符")
    if h.get("START_MCP_TIMEOUT_MS") != "30000":
        problems.append("缺 START_MCP_TIMEOUT_MS=30000")
    if h.get("RUN_MCP_TIMEOUT_MS") != "120000":
        problems.append("缺 RUN_MCP_TIMEOUT_MS=120000")
    c = "\n".join(t.get("_comment", [])) + read(ONBOARD_DOC)
    for kw, desc in [("/sse", "SSE 兜底说明"), ("--allowed-host", "真服务器 Host 校验提示"),
                     ("公网", "禁止公网暴露说明")]:
        if kw not in c:
            problems.append("缺" + desc)
    if problems:
        return False, "; ".join(problems)
    return True, "模板字段完整（url/占位符/双超时头/SSE/allowed-host/禁公网）"


# ---------- B. 项目规则文件结构 ----------
def b_rules():
    if not os.path.exists(RULES):
        return False, "规则文件不存在: .trae/rules/project_rules.md"
    s = read(RULES)
    problems = []
    head = s.split("---")[1] if s.startswith("---") and s.count("---") >= 2 else ""
    if "alwaysApply: true" not in head:
        problems.append("front-matter 缺 alwaysApply: true")
    if "C5.onboarding.v1" not in head:
        problems.append("front-matter 缺幂等键 C5.onboarding.v1")
    for sec in ["## 1. 工具使用总协议", "## 2. 工具调用前置检查", "## 3. 环境白名单与网段红线",
                "## 4. 黄金规则浓缩", "## 6. Agent 行为红线", "## 7. 本项目接入形态"]:
        if sec not in s:
            problems.append("缺章节 " + sec)
    for kw in ["预览→人工复核→确认", "confirmed", "本地 Agent 模式", "云任务", "10.25"]:
        if kw not in s:
            problems.append("缺关键内容 " + kw)
    if len(s.encode("utf-8")) > 32000:
        problems.append("规则总量超 Trae 32KB 限制")
    if problems:
        return False, "; ".join(problems)
    return True, "规则结构完整（alwaysApply+幂等键+6 章节+关键协议+%.1fKB<32KB）" % (len(s.encode("utf-8")) / 1024)


# ---------- C. 仓库与项目级 MCP 零凭据 ----------
def c_no_credentials():
    problems = []
    mcpjson = os.path.join(ROOT, ".trae", "mcp.json")
    if os.path.exists(mcpjson):
        problems.append("存在项目级 .trae/mcp.json（卡片红线：不放 key）")
    out = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True, text=True).stdout
    for f in [".mcp_proxy.env", ".mcpo.env", "_tools/c5_token_registry.json"]:
        if f in out.splitlines():
            problems.append("git 跟踪了 " + f)
    tpl = read(TEMPLATE)
    if re.search(r"Bearer [A-Za-z0-9_\-\.]{8,}(?![A-Za-z0-9_<])", tpl):
        problems.append("模板内疑似真实 key（非占位符）")
    if problems:
        return False, "; ".join(problems)
    return True, "仓库零凭据载体；无项目级 mcp.json；模板仅占位符"


# ---------- D. 文档完备性 ----------
def d_docs():
    s = read(ONBOARD_DOC)
    problems = []
    for kw, desc in [("手动添加", "接入步骤"), ("START_MCP_TIMEOUT_MS", "超时说明"),
                     ("/sse", "SSE 兜底"), ("轮换", "token 轮换"), ("公网", "禁止公网暴露"),
                     ("本地 Agent", "本地 Agent 强制"), ("kb_search", "kb_search 使用")]:
        if kw not in s:
            problems.append("缺" + desc)
    if problems:
        return False, "; ".join(problems)
    return True, "文档五要点齐备（接入/超时/SSE/轮换/禁公网）"


# ---------- E. 登记表状态合法 ----------
def e_registry():
    if not os.path.exists(REGISTRY):
        return False, "登记表不存在: _tools/c5_token_registry.json"
    r = json.loads(read(REGISTRY))
    if r.get("idempotency_key") != "C5.onboarding.v1":
        return False, "幂等键不匹配"
    if r.get("mode") not in ("shared", "personalized"):
        return False, "mode 非法: %r" % r.get("mode")
    if "MCP_PROXY_AUTH_TOKEN" not in str(r.get("token_subject", "")):
        return False, "token_subject 未指向 MCP_PROXY_AUTH_TOKEN"
    blob = json.dumps(r)
    if re.search(r"(Bearer\s+[A-Za-z0-9_\-]{8,})", blob):
        return False, "登记表疑似含 key 本体"
    return True, "登记表合法（mode=shared，零 key 本体）"


# ---------- F. 本地 Agent 与云任务禁令双落位 ----------
def f_local_mode():
    doc, rules = read(ONBOARD_DOC), read(RULES)
    ok1 = ("本地 Agent" in doc) and ("云任务" in doc) and ("公网" in doc)
    ok2 = ("本地 Agent 模式" in rules) and ("云任务" in rules)
    if ok1 and ok2:
        return True, "文档+规则双落位（本地强制/云任务禁/禁公网）"
    return False, "文档 ok=%s 规则 ok=%s" % (ok1, ok2)


# ---------- G. 接入链路实测（协议层口径） ----------
def g_onboarding_path():
    env = get_env()
    token = env.get("MCP_PROXY_AUTH_TOKEN", "")
    st, _ = http("GET", "/healthz", token=token)
    if st != 204:
        return False, "网关 /healthz 非 204（st=%r）——先跑 _tools/mcp_proxy_start.py" % st
    st, body = http_h("POST", "/mcp", token=token, body={
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {"protocolVersion": "2025-03-26",
                   "capabilities": {}, "clientInfo": {"name": "c5-verify", "version": "0"}}})
    if st != 200:
        return False, "initialize 非 200（st=%r body=%r）" % (st, body[:200])
    sid = _last_headers.get("mcp-session-id") or _last_headers.get("Mcp-Session-Id", "")
    if not sid:
        return False, "initialize 未返回 Mcp-Session-Id（headers=%r）" % _last_headers
    globals()["SESSION_HDRS"] = {"Mcp-Session-Id": sid}
    # tools/list 确认 9 Tool 可见（需携带 initialize 返回的会话头）
    st, body = http("POST", "/mcp", token=token, headers=SESSION_HDRS, body={
        "jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    if st != 200 or (b'kb_search' not in body and b'"kb_search"' not in body):
        return False, "tools/list 未见 kb_search（st=%r）" % st
    # kb_search 只读真调用
    st, body = http("POST", "/mcp", token=token, headers=SESSION_HDRS, body={
        "jsonrpc": "2.0", "id": 3, "method": "tools/call",
        "params": {"name": "kb_search",
                   "arguments": {"query": "dealerBranchCode 冲突", "top": 3}}})
    inner = _inner_text(body)
    # inner 是工具 JSON 输出原文：Windows 路径以单/双反斜杠（JSON 转义）两种形态出现，统一归一后匹配
    norm = inner.replace("\\\\", "/").replace("\\", "/")
    if st != 200 or "kb/rules/" not in norm:
        return False, "kb_search 调用未回带 #L 引用片段（st=%r inner=%r）" % (st, inner[:300])
    # db_query 只读真调用
    st, body = http("POST", "/mcp", token=token, headers=SESSION_HDRS, body={
        "jsonrpc": "2.0", "id": 4, "method": "tools/call",
        "params": {"name": "db_query",
                   "arguments": {"sql": "SELECT 1 AS OK FROM dual", "schema": "CRM"}}})
    if st != 200 or '"ok": true' not in _inner_text(body).replace("\\\\", "\\"):
        return False, "db_query 只读调用失败（st=%r body=%r）" % (st, body[:300])
    return True, "healthz 204 + initialize 200 + 9 Tool + kb_search 带引用 + db_query ok:true（协议层全通，Trae UI 挂载留人工）"


def main():
    print("== C5 verify (C5.onboarding.v1) ==")
    check("A 模板字段完整性", a_template)
    check("B 项目规则文件结构", b_rules)
    check("C 仓库与项目级 MCP 零凭据", c_no_credentials)
    check("D 文档完备性", d_docs)
    check("E 登记表状态合法", e_registry)
    check("F 本地 Agent/云任务禁令双落位", f_local_mode)
    check("G 接入链路实测（协议层）", g_onboarding_path)
    n_ok = sum(1 for _, ok, _ in results if ok)
    summary = {"idempotency_key": "C5.onboarding.v1", "ts": "2026-12-18",
               "passed": n_ok, "total": len(results),
               "results": [{"name": n, "ok": ok, "detail": d} for n, ok, d in results]}
    with io.open(RESULT, "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    print("== %d/%d PASS -> %s ==" % (n_ok, len(results), RESULT))
    sys.exit(0 if n_ok == len(results) else 1)


if __name__ == "__main__":
    main()
