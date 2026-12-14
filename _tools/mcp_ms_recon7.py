# -*- coding: utf-8 -*-
"""Step1 收尾: 划拨残留溯源 (MCP ledger + DB 双向核对) + org 现存号码画像。"""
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
          f"{json.dumps(entry['summary'], ensure_ascii=False, default=str)[:400]}")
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

            # 划拨台账 (stock_mirror_ops ledger, 只读)
            await call(session, "stock_mirror_ops", {"action": "ledger"},
                       "读划拨台账(是否有未还原 allocate)")

            # org 41668/63656 现存号码明细
            await call(session, "db_query", {
                "sql": "SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE, "
                       "IS_BINDING_FLAG, SUBSTR(ACC_NBR,1,3) PFX FROM "
                       "CRM.ACC_NBR WHERE ORG_ID IN (41668, 63656) "
                       "AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL "
                       "OR IS_BINDING_FLAG='N')",
                "max_rows": 30}, "org 41668/63656 现存 A 状态号码明细")

            # 台账号码当前三 schema 状态对照 (若台账有内容)
            r = _payload(await session.call_tool(
                "stock_mirror_ops", {"action": "ledger"}))
            ledger = (r.get("data") or {}).get("ledger") or []
            msisdns = sorted({m for a in ledger
                              for m in (a.get("msisdns") or [])})
            if msisdns:
                ph = ",".join(f":{i+1}" for i in range(len(msisdns)))
                await call(session, "db_query", {
                    "sql": f"SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE FROM "
                           f"CRM.ACC_NBR WHERE ACC_NBR IN ({ph})",
                    "params": msisdns, "max_rows": 30},
                    "台账号码 CRM 当前状态")
            else:
                print("  [info] 台账为空 -> 5+5 号码非 stock_mirror_ops 所留")

    print("  [done]")


if __name__ == "__main__":
    asyncio.run(main())
