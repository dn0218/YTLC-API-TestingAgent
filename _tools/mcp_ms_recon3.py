# -*- coding: utf-8 -*-
"""Step1 摸底收尾 (业务口径 org/样例号码/Enterprise-OPS 定位)。"""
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

            # 1.10c 现场基准样例号码画像 (0187006932/0187003739/0183312572)
            await call(session, "db_query", {
                "sql": "SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE, "
                       "IS_BINDING_FLAG FROM CRM.ACC_NBR WHERE ACC_NBR IN "
                       "('0187006932','0187003739','0183312572')",
                "max_rows": 5}, "现场基准样例号码三态画像(CRM)")

            # 1.10d 样例号码 0187006932 的 org 归属名称
            await call(session, "db_query", {
                "sql": "SELECT o.ORG_ID, o.ORG_NAME, o.ORG_CODE, "
                       "o.PARENT_ORG_ID FROM CC2.BFM_ORG o WHERE o.ORG_ID IN "
                       "(SELECT ORG_ID FROM CRM.ACC_NBR WHERE ACC_NBR="
                       "'0187006932')",
                "max_rows": 5}, "样例号码 org 归属名称(Enterprise-OPS?)")

            # 1.10e 018 号段归属分布 (业务号码所在段)
            await call(session, "db_query", {
                "sql": "SELECT SUBSTR(ACC_NBR,1,3) PFX, COUNT(*), "
                       "SUM(CASE WHEN ORG_ID IS NULL THEN 1 ELSE 0 END) "
                       "POOL_N FROM CRM.ACC_NBR WHERE ACC_NBR_STATE='A' "
                       "AND (IS_BINDING_FLAG IS NULL OR IS_BINDING_FLAG='N') "
                       "AND ACC_NBR LIKE '018%' GROUP BY "
                       "SUBSTR(ACC_NBR,1,3) ORDER BY 2 DESC",
                "max_rows": 10}, "018 段 A 状态分布(总/池)")

            # 1.10f Enterprise-OPS 在线查找 (名称匹配全库)
            await call(session, "db_query", {
                "sql": "SELECT ORG_ID, ORG_NAME, ORG_CODE, PARENT_ORG_ID "
                       "FROM CC2.BFM_ORG WHERE UPPER(ORG_NAME) LIKE "
                       "'%ENTERPRISE-OPS%' OR UPPER(ORG_NAME) LIKE "
                       "'%ENTERPRISE OPS%'",
                "max_rows": 10}, "Enterprise-OPS 定位(CC2.BFM_ORG)")

            # 1.10g 任务书 channelId=2 -> Enterprise-OPS 113359 假设核验
            await call(session, "db_query", {
                "sql": "SELECT ORG_ID, ORG_NAME, ORG_CODE, PARENT_ORG_ID "
                       "FROM CC2.BFM_ORG WHERE ORG_ID=113359 OR "
                       "ORG_CODE='Enterprise-OPS'",
                "max_rows": 5}, "org 113359 / Enterprise-OPS 行核验")

            # 1.12b 服务实走 SQL 三分支绑定值 (抓虫证据)
            await call(session, "db_query", {
                "sql": "SELECT s.SQL_ID, b.BIND_NAME, b.VALUE_STRING "
                       "FROM V$SQL s LEFT JOIN V$SQL_BIND_CAPTURE b "
                       "ON s.SQL_ID=b.SQL_ID WHERE s.SQL_ID IN "
                       "('1m0f0qtpsz7xm','ckw084pz96t5m') "
                       "AND b.VALUE_STRING IS NOT NULL",
                "max_rows": 30}, "V$SQL bind capture 双分支绑定值")

    print("  [done] 摸底收尾完成")


if __name__ == "__main__":
    asyncio.run(main())
