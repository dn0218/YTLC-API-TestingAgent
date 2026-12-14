# -*- coding: utf-8 -*-
"""Step1 摸底最终补查 (Enterprise-OPS 库存 / bind capture 列名修正 / 011 可用画像)。"""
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
          f"{json.dumps(entry['summary'], ensure_ascii=False, default=str)[:340]}")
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

            # Enterprise-OPS 113359 库存 (A, 未绑定)
            await call(session, "db_query", {
                "sql": "SELECT ORG_ID, COUNT(*) FROM CRM.ACC_NBR "
                       "WHERE ORG_ID=113359 AND ACC_NBR_STATE='A' "
                       "AND (IS_BINDING_FLAG IS NULL OR "
                       "IS_BINDING_FLAG='N') GROUP BY ORG_ID",
                "max_rows": 5}, "Enterprise-OPS 113359 可用库存")

            # 113359 号段分布 (是否含 018 段)
            await call(session, "db_query", {
                "sql": "SELECT SUBSTR(ACC_NBR,1,3) PFX, COUNT(*) FROM "
                       "CRM.ACC_NBR WHERE ORG_ID=113359 GROUP BY "
                       "SUBSTR(ACC_NBR,1,3) ORDER BY 2 DESC",
                "max_rows": 10}, "113359 号段分布")

            # V$SQL_BIND_CAPTURE 列名发现
            await call(session, "db_schema_discover",
                       {"table": "V$SQL_BIND_CAPTURE", "knowledgebase": False},
                       "V$SQL_BIND_CAPTURE 列结构")

            # bind capture 重查 (NAME 列)
            await call(session, "db_query", {
                "sql": "SELECT SQL_ID, NAME, VALUE_STRING, LAST_CAPTURED "
                       "FROM V$SQL_BIND_CAPTURE WHERE SQL_ID IN "
                       "('1m0f0qtpsz7xm','ckw084pz96t5m','16gtg8h6s5wm1') "
                       "AND VALUE_STRING IS NOT NULL",
                "max_rows": 30}, "V$SQL bind capture 三分支绑定值(NAME)")


if __name__ == "__main__":
    asyncio.run(main())
