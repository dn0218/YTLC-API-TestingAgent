# -*- coding: utf-8 -*-
"""Phase 3 — OpenWebUI/客户端接入形态的端到端冒烟（真实 stdio 链路）。

模拟 OpenWebUI(≤0.5)/MCPO/Cline 接入形态: 以 MCP 官方 ClientSession 通过
stdio_client 拉起 `python -m mcp_server.server`，逐项验证:
  1. initialize 握手 + tools/list 加载 8 工具
  2. 只读工具逐个调用（db_schema_discover / db_query / openapi_lookup /
     crm_auth / bss_api_read）
  3. 10.25.x.x 商用目标拦截（工具参数层）
  4. 写工具未确认仅出预览（config_toggle_evict / baseline_restore /
     stock_mirror_ops release_t）
输出: 每步 PASS/FAIL 摘要（stdout 仅供人工看；协议通道不受影响）。
"""
import asyncio
import json
import os
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = r"C:\Users\User\Desktop\Enabling\Apifox agent"

RESULTS = []


def step(name, ok, detail=""):
    RESULTS.append((name, bool(ok), detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}" + (f" — {detail}" if detail else ""))


def payload(res):
    return json.loads(" ".join(c.text for c in res.content if hasattr(c, "text")))


async def main():
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "mcp_server.server"],
        cwd=ROOT,
        env={**os.environ, "MCP_LIVE": "1"},   # live 场景走真实只读调用
    )
    t0 = time.time()
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as session:
            init = await session.initialize()
            step("stdio 握手 initialize", init is not None and
                 init.server_info.name == "apifox-agent-bss",
                 f"server={init.server_info.name} v{init.server_info.version}")

            tools = await session.list_tools()
            names = sorted(t.name for t in tools.tools)
            step("tools/list 8 工具", len(names) == 8, ",".join(names))

            # ---- 只读 5 连测 ------------------------------------------------
            r = payload(await session.call_tool(
                "db_schema_discover", {"table": "ACC_NBR", "schema": "CRM"}))
            owners = r["data"]["owners"] if r["ok"] else []
            step("db_schema_discover ACC_NBR@CRM",
                 r["ok"] and "CRM" in owners, f"owners={owners}")

            r = payload(await session.call_tool(
                "db_query", {"sql": "SELECT 1 AS ONE FROM DUAL"}))
            step("db_query SELECT 1", r["ok"] and r["data"]["rows"] == [[1]])

            r = payload(await session.call_tool(
                "openapi_lookup", {"path": "queryMsisdnList"}))
            op = r["data"]["operations"][0] if r["ok"] else {}
            step("openapi_lookup",
                 r["ok"] and op.get("access_mode") == "read"
                 and op.get("auth_type") == "env_token_header",
                 f"access={op.get('access_mode')}")

            r = payload(await session.call_tool("crm_auth", {"action": "get_token"}))
            has_creds = bool(os.environ.get("CRM_BASE_URL"))
            if has_creds:
                step("crm_auth get_token",
                     r["ok"] and r["data"]["token_masked"].startswith("***"))
            else:
                step("crm_auth get_token（无凭据环境）",
                     (not r["ok"]) and "CRM_BASE_URL" in r["error"],
                     "优雅报错（凭据仅 env，符合治理 #3）")

            r = payload(await session.call_tool(
                "bss_api_read",
                {"path": "queryOrderHis",
                 "params": {"channelId": "4", "msisdn": "0119999999900"},
                 "env": "TRUNK", "timeout": 30}))
            rc = (r.get("data", {}).get("response", {}).get("result", {})
                  or {}).get("resultCode")
            step("bss_api_read @TRUNK", r["ok"] and rc == "2035",
                 f"resultCode={rc} (2035=号不存在, 链路+token 正常)")

            # ---- 治理拦截 ---------------------------------------------------
            r = payload(await session.call_tool(
                "bss_api_read",
                {"path": "queryOrderHis",
                 "params": {"msisdn": "http://10.25.3.1:9097/x"},
                 "env": "TRUNK", "timeout": 10}))
            step("10.25.x.x 商用目标拦截",
                 (not r["ok"]) and "拦截" in r.get("error", ""),
                 str(r.get("error", ""))[:50])

            # ---- 写工具未确认仅预览 -----------------------------------------
            r = payload(await session.call_tool(
                "config_toggle_evict", {"value": "Y"}))
            step("config_toggle_evict 未确认=预览",
                 r["ok"] and r["data"]["stage"] == "preview_only"
                 and r["data"]["would_change"]["target"] == "Y")

            r = payload(await session.call_tool(
                "baseline_restore", {"msisdn": "011480007902"}))
            step("baseline_restore 未确认=三步计划预览",
                 r["ok"] and r["data"]["stage"] == "preview_only"
                 and len(r["data"]["would_run"]["steps"]) == 3)

            r = payload(await session.call_tool(
                "stock_mirror_ops", {"action": "release_t",
                                     "msisdns": ["011480007902"],
                                     "confirmed": False}))
            step("stock_mirror_ops 未确认=T态计数预览",
                 r["ok"] and r["data"]["stage"] == "preview_only")

    print(f"\n耗时: {time.time()-t0:.1f}s | PASS/FAIL: "
          f"{sum(1 for _, ok, _ in RESULTS if ok)}/"
          f"{len(RESULTS)}")
    return 0 if all(ok for _, ok, _ in RESULTS) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
