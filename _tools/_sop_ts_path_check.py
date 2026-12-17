# -*- coding: utf-8 -*-
"""SOP pre-check B: full MCP handshake + real tools/call through the
tailscale serve path (colleague-equivalent network view). Read-only.

Key comes from .mcp_proxy.env (MCP_PROXY_AUTH_TOKEN); never hardcode it.
TS_HOST env var overrides the tailscale hostname (default: this repo's node).
"""
import json
import os
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _token():
    for line in open(os.path.join(ROOT, ".mcp_proxy.env"), encoding="utf-8"):
        if line.startswith("MCP_PROXY_AUTH_TOKEN="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("FATAL: MCP_PROXY_AUTH_TOKEN not found in .mcp_proxy.env")


TOKEN = _token()
TS_HOST = os.environ.get("TS_HOST", "laptop-eabtpqhm.tailfc12b3.ts.net")
BASE = f"http://{TS_HOST}:8081/mcp"


def post(payload, session=None, want_session=False):
    req = urllib.request.Request(BASE, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    req.add_header("Authorization", "Bearer " + TOKEN)
    if session:
        req.add_header("Mcp-Session-Id", session)
    resp = urllib.request.urlopen(req, timeout=30)
    sid = resp.headers.get("Mcp-Session-Id")
    body = resp.read().decode("utf-8", "replace")
    if want_session:
        return sid, body
    return body


def parse(body):
    for line in body.splitlines():
        if line.startswith("data:"):
            return json.loads(line[5:])
    return json.loads(body)


sid, _ = post(
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "ts-path-check", "version": "0"},
        },
    },
    want_session=True,
)
print("1. initialize ok, session:", sid[:12] + "...")

post({"jsonrpc": "2.0", "method": "notifications/initialized"}, session=sid)
print("2. initialized notification ok")

tools = parse(post({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, session=sid))["result"]["tools"]
print(f"3. tools/list ok: {len(tools)} tools")

result = parse(post(
    {"jsonrpc": "2.0", "id": 3, "method": "tools/call",
     "params": {"name": "kb_search",
                "arguments": {"query": "dealerBranchCode 冲突", "top": 3}}},
    session=sid,
))
text = result["result"]["content"][0]["text"]
print("4. tools/call kb_search ok, first 300 chars:")
print("   " + text[:300].replace("\n", "\n   "))
print("ALL-OK via tailscale serve path")
