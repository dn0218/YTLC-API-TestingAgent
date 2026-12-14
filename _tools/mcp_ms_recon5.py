# -*- coding: utf-8 -*-
"""Step1 最后一轮摸底: UNION_ORG_POOL SQL 全文抓取 (抓虫问题核心证据)。"""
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
    print(f"  [MCP] {tool} ok={entry['ok']} {dt}ms")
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
            r = await call(session, "db_query", {
                "sql": "SELECT SQL_ID, SQL_TEXT FROM V$SQL "
                       "WHERE SQL_ID IN ('1m0f0qtpsz7xm','ckw084pz96t5m')",
                "max_rows": 5}, "UNION_ORG_POOL/ORG_ONLY SQL 全文")
            if r.get("ok"):
                for row in r["data"]["rows"]:
                    sql_id, text = row
                    out = os.path.join(ROOT, "_tools",
                                       f"mcp_sql_{sql_id}.txt")
                    with open(out, "w", encoding="utf-8") as f:
                        f.write(text or "")
                    print(f"    SQL {sql_id} 全文已存 {out} "
                          f"(len={len(text or '')})")
    print("  [done]")


if __name__ == "__main__":
    asyncio.run(main())
