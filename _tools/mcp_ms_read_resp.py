# -*- coding: utf-8 -*-
"""读 ch2 n=3 实际返回 (audit 通道回放, 不发新请求)。"""
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")
# 从 mcpo server 自身审计日志读最后一次 queryMsisdnList 调用的响应
LOG = r"mcp_server\audit_logs\mcp_audit.jsonl"
last = None
for line in open(LOG, encoding="utf-8"):
    try:
        e = json.loads(line)
    except Exception:
        continue
    if e.get("tool") == "bss_api_read" and "queryMsisdnList" in str(
            e.get("args", {}).get("path", "")):
        last = e
if last:
    print("audit entry ts=%s ms=%s" % (last.get("ts"), last.get("ms")))
    resp = (last.get("result") or {}).get("data", {}).get("response") or {}
    res = resp.get("result") or {}
    dtos = res.get("msisdnDtoList") or []
    print("resultCode:", res.get("resultCode"), "count:", len(dtos))
    for d in dtos:
        print("  ", json.dumps(d, ensure_ascii=False)[:200])
else:
    print("no queryMsisdnList entry found")
