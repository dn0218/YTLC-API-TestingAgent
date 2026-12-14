# -*- coding: utf-8 -*-
"""Step1 终查: 018 段残留号码的横向画像 (是否环境既有业务库存)。

对 01858x / 01830x 段做整体归属分布 —— 若整个号段大批量挂在多个
org 下, 则说明这是环境既有业务库存(其他渠道/网点的正常数据),
而非历轮测试划拨残留(历轮只用 011 段)。
"""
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

            # 01858x 段整体归属分布
            await call(session, "db_query", {
                "sql": "SELECT ORG_ID, COUNT(*) FROM CRM.ACC_NBR "
                       "WHERE ACC_NBR LIKE '01858%' AND ACC_NBR_STATE='A' "
                       "GROUP BY ORG_ID ORDER BY 2 DESC",
                "max_rows": 10}, "01858 段归属分布(A 状态, 是否环境库存)")

            # 01830x 段整体归属分布
            await call(session, "db_query", {
                "sql": "SELECT ORG_ID, COUNT(*) FROM CRM.ACC_NBR "
                       "WHERE ACC_NBR LIKE '01830%' AND ACC_NBR_STATE='A' "
                       "GROUP BY ORG_ID ORDER BY 2 DESC",
                "max_rows": 10}, "01830 段归属分布(A 状态, 是否环境库存)")

            # org 41668/63656 的号码段全谱 (所有状态)
            await call(session, "db_query", {
                "sql": "SELECT ORG_ID, SUBSTR(ACC_NBR,1,4) P4, "
                       "ACC_NBR_STATE, COUNT(*) FROM CRM.ACC_NBR "
                       "WHERE ORG_ID IN (41668, 63656) GROUP BY ORG_ID, "
                       "SUBSTR(ACC_NBR,1,4), ACC_NBR_STATE ORDER BY 1,2,3",
                "max_rows": 30}, "org 41668/63656 号段x状态全谱")

    print("  [done]")


if __name__ == "__main__":
    asyncio.run(main())
