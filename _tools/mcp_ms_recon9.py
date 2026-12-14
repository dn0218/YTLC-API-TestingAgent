# -*- coding: utf-8 -*-
"""Step1 最后确认: 历史轮测试划拨用的 011 段号码在 41668/63656 下的残留。"""
import asyncio
import io
import json
import os
import sys
import time

sys.path.insert(0, ".")
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace") if hasattr(sys.stdout, "buffer") \
    else sys.stdout

from mcp import ClientSession, StdioServerParameters  # noqa: E402
from mcp.client.stdio import stdio_client  # noqa: E402

ROOT = os.getcwd()
AUDIT_PATH = os.path.join(ROOT, "_tools", "mcp_ms_audit.jsonl")


def _payload(res):
    txt = " ".join(c.text for c in res.content if hasattr(c, "text"))
    try:
        return json.loads(txt)
    except Exception:
        return {"ok": False, "error": f"non-json: {txt[:120]}"}


async def call(session, tool, args, note=""):
    t0 = time.time()
    res = await session.call_tool(tool, args)
    dt = round((time.time() - t0) * 1000)
    r = _payload(res)
    entry = {"tool": tool, "args": {k: (v if not isinstance(v, str) or len(v) < 90
                                        else v[:90] + "…")
                                    for k, v in args.items()},
             "ok": r.get("ok"),
             "summary": (r.get("data") if r.get("ok")
                         else {"error": str(r.get("error"))[:160]}),
             "ms": dt, "note": note, "guard_hit": False}
    with open(AUDIT_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    print(f"  [MCP] {tool} ok={entry['ok']} {dt}ms  "
          f"{json.dumps(entry['summary'], ensure_ascii=False, default=str)[:360]}")
    return r


async def main():
    env = {**os.environ, "PYTHONIOENCODING": "utf-8",
           "YTLC_ALLOWED_ENVS": "TRUNK,PREPROD"}
    params = StdioServerParameters(
        command=r"C:\Python314\python.exe",
        args=["-X", "utf8", "-m", "mcp_server.server"],
        cwd=ROOT, env=env)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            # 011 段在 41668/63656 下的残留 (历轮测试划拨段)
            await call(session, "db_query", {
                "sql": "SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE FROM "
                       "CRM.ACC_NBR WHERE ACC_NBR LIKE '011%' AND "
                       "ORG_ID IN (41668, 63656)",
                "max_rows": 20}, "011 段测试划拨残留检查(应为 0)")

    print("  [done]")


if __name__ == "__main__":
    asyncio.run(main())
