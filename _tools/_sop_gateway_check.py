# -*- coding: utf-8 -*-
"""SOP pre-check: verify 8081 gateway handshake + tools/list. Read-only.

Key comes from .mcp_proxy.env (MCP_PROXY_AUTH_TOKEN); never hardcode it.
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
BASE = "http://localhost:8081/mcp"


def post(payload, session=None, want_session=False):
    req = urllib.request.Request(BASE, data=json.dumps(payload).encode(), method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("Accept", "application/json, text/event-stream")
    req.add_header("Authorization", "Bearer " + TOKEN)
    if session:
        req.add_header("Mcp-Session-Id", session)
    resp = urllib.request.urlopen(req, timeout=15)
    sid = resp.headers.get("Mcp-Session-Id")
    body = resp.read().decode("utf-8", "replace")
    if want_session:
        return sid, body
    return body


sid, _ = post(
    {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "sop-check", "version": "0"},
        },
    },
    want_session=True,
)
print("session:", sid)
post({"jsonrpc": "2.0", "method": "notifications/initialized"}, session=sid)
body = post({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, session=sid)
d = None
for line in body.splitlines():
    if line.startswith("data:"):
        d = json.loads(line[5:])
        break
if d is None:
    d = json.loads(body)
tools = d["result"]["tools"]
print("tools:", len(tools))
for t in tools:
    print(" -", t["name"])
