# -*- coding: utf-8 -*-
"""审计/台账落盘核查: mcpo 调用链是否真实写入 audit_logs + 脱敏 + 保留策略。"""
import json
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AD = os.path.join(ROOT, "mcp_server", "audit_logs")

print("== files ==")
for f in sorted(os.listdir(AD)):
    full = os.path.join(AD, f)
    print(f, os.path.getsize(full), "bytes")

# 读 mcp_audit.jsonl 尾部
p = os.path.join(AD, "mcp_audit.jsonl")
lines = open(p, encoding="utf-8").read().splitlines()
print(f"\n== mcp_audit.jsonl: {len(lines)} records ==")
print("last 12 records (tool, ok, redaction check):")
tok = open(os.path.join(ROOT, ".secrets_quarantine", "env_extract.json"),
           encoding="utf-8").read()
secrets = json.loads(tok)
token_val = secrets.get("YTLC_TOKEN", "")
raw = open(p, encoding="utf-8").read()
leak = token_val and token_val in raw
print("YTLC_TOKEN leaked in audit:", leak)
for ln in lines[-12:]:
    try:
        d = json.loads(ln)
        print(" ", d.get("ts"), d.get("tool"), "ok=", d.get("ok"),
              f"{d.get('duration_ms', 0):.0f}ms")
    except Exception:
        print("  <unparsable line>")

# mcpo server log 尾部（不应含 token）
log = os.path.join(ROOT, "_tools", "mcpo_server.log")
if os.path.exists(log):
    raw_log = open(log, encoding="utf-8", errors="replace").read()
    print("\nmcpo_server.log size:", len(raw_log))
    print("token in mcpo log:", token_val in raw_log if token_val else "n/a")
    print("-- tail --")
    print("\n".join(raw_log.splitlines()[-15:]))
