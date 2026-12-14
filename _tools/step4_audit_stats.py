# -*- coding: utf-8 -*-
"""汇总 MCP 调用审计数据 -> 报告素材 (调用次数/工具分布/耗时/护栏命中)。"""
import json
import sys

sys.path.insert(0, r"C:\Users\User\Desktop\Enabling\Apifox agent")

# 客户端侧日志 (本轮全部调用)
calls = [json.loads(l) for l in open(
    r"C:\Users\User\Desktop\Enabling\Apifox agent\_tools\mcp_calls_log.jsonl",
    encoding="utf-8").read().splitlines()]
import collections
tool_cnt = collections.Counter(c["tool"] for c in calls)
dur = {t: round(sum(c["duration_ms"] for c in calls if c["tool"] == t)
                / max(1, sum(1 for c in calls if c["tool"] == t)), 1)
       for t in tool_cnt}
total_ms = sum(c["duration_ms"] for c in calls)
err_calls = [c for c in calls if not c["ok"]]

print(f"client-side calls: {len(calls)}, total {total_ms/1000:.1f}s")
print("by tool:", dict(tool_cnt))
print("avg ms by tool:", dur)
print("errors:", [(c["seq"], c["tool"], c["tag"],
                   c["result_brief"][:60]) for c in err_calls][:10])

# 服务端审计 (mcp_server/audit_logs/mcp_audit.jsonl 本会话段)
srv = [json.loads(l) for l in open(
    r"C:\Users\User\Desktop\Enabling\Apifox agent\mcp_server\audit_logs"
    r"\mcp_audit.jsonl", encoding="utf-8").read().splitlines()]
print(f"\nserver-side audit records (total file): {len(srv)}")
today = [e for e in srv if e.get("ts", "").startswith("2026-12-13T1"
                                                       "4:") or
         e.get("ts", "").startswith("2026-12-13T15:") or
         e.get("ts", "").startswith("2026-12-13T1")]
recent = srv[-len(calls) * 2:]  # 尾部对齐
tail_cnt = collections.Counter(e.get("tool") for e in recent)
print("server tail-by-tool:", dict(tail_cnt))

# 护栏命中样例 (写确认拦截在 e2e 中已验证; 本轮全部 confirmed=true)
json.dump({"client_calls": len(calls), "total_s": round(total_ms / 1000, 1),
           "by_tool": dict(tool_cnt), "avg_ms": dur,
           "server_file_records": len(srv)},
          open(r"C:\Users\User\Desktop\Enabling\Apifox agent\_tools"
               r"\mcp_audit_stats.json", "w", encoding="utf-8"),
          ensure_ascii=False, indent=1)
