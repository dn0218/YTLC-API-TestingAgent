# -*- coding: utf-8 -*-
"""Step1 补充摸底 (修正列名 + env 注入后的 CRM 鉴权)。"""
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
          f"{json.dumps(entry['summary'], ensure_ascii=False, default=str)[:300]}")
    return r


async def main():
    # CRM 凭据/地址走 .mcpo.env (与 mcpo 挂载同源; 不落明文)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8",
           "YTLC_ALLOWED_ENVS": "TRUNK,PREPROD"}
    envp = os.path.join(ROOT, ".mcpo.env")
    if os.path.exists(envp):
        for line in open(envp, encoding="utf-8-sig"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, _, v = line.partition("=")
                env[k.strip()] = v.strip().strip('"').strip("'")

    params = StdioServerParameters(
        command=r"C:\Python314\python.exe",
        args=["-X", "utf8", "-m", "mcp_server.server"],
        cwd=ROOT, env=env)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()

            # 1.6b CRM 鉴权健康 (env 注入后)
            await call(session, "crm_auth", {"action": "get_token"},
                       "CRM token 健康(.mcpo.env 注入后)")

            # 1.8b 渠道映射: CONTACT_CHANNEL 主键列名修正
            await call(session, "db_query", {
                "sql": "SELECT CONTACT_CHANNEL_ID, CONTACT_CHANNEL_NAME, "
                       "CONTACT_CHANNEL_CODE FROM CC.CONTACT_CHANNEL "
                       "WHERE CONTACT_CHANNEL_ID IN (2,4,24)",
                "max_rows": 10}, "渠道表: id->code 映射(CC)")

            # 1.8c BFM_ORG 归属 owner 探查 (CC 不存在, 全 owner 搜)
            r = await call(session, "db_schema_discover",
                           {"table": "BFM_ORG", "knowledgebase": False},
                           "BFM_ORG 真实 owner 探查")
            if r.get("ok"):
                await call(session, "db_query", {
                    "sql": "SELECT OWNER, TABLE_NAME FROM ALL_TABLES "
                           "WHERE TABLE_NAME='BFM_ORG'",
                    "max_rows": 10}, "BFM_ORG owner/表名确认")

            # 1.8d ch2/4/24 -> org (owner 修正后重查)
            await call(session, "db_query", {
                "sql": "SELECT c.CONTACT_CHANNEL_ID, c.CONTACT_CHANNEL_CODE, "
                       "o.ORG_ID, o.ORG_NAME, o.ORG_CODE, o.PARENT_ORG_ID "
                       "FROM CC.CONTACT_CHANNEL c LEFT JOIN CC2.BFM_ORG o "
                       "ON o.ORG_CODE = c.CONTACT_CHANNEL_CODE "
                       "WHERE c.CONTACT_CHANNEL_ID IN (2,4,24)",
                "max_rows": 10}, "ch2/4/24 -> org 映射(CC2.BFM_ORG)")

            # 1.10b Enterprise-OPS 确认 (任一 schema)
            await call(session, "db_query", {
                "sql": "SELECT OWNER, ORG_ID, ORG_NAME, ORG_CODE, PARENT_ORG_ID "
                       "FROM ALL_TABLES t JOIN CC2.BFM_ORG o "
                       "ON t.OWNER='CC2' WHERE 1=0",
                "max_rows": 5}, "探针(占位, 下一查)")
            await call(session, "db_query", {
                "sql": "SELECT ORG_ID, ORG_NAME, ORG_CODE, PARENT_ORG_ID "
                       "FROM CC2.BFM_ORG WHERE ORG_NAME LIKE '%Enterprise%' "
                       "OR ORG_ID IN (113359, 41668, 41670)",
                "max_rows": 10}, "Enterprise-OPS/渠道 org 行(CC2)")

            # 1.11b 公共池样例号码 (0183312572 口径对照)
            await call(session, "db_query", {
                "sql": "SELECT ACC_NBR, ORG_ID, ACC_NBR_STATE, IS_BINDING_FLAG "
                       "FROM CRM.ACC_NBR WHERE ACC_NBR IN "
                       "('0187006932','0187003739','0183312572')",
                "max_rows": 5}, "现场基准样例号码三态画像")

    print("  [done] 补充摸底完成")


if __name__ == "__main__":
    asyncio.run(main())
