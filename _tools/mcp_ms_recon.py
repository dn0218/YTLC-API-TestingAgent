# -*- coding: utf-8 -*-
"""Step1 摸底 + 全程 MCP 调用审计驱动（queryMsisdnList 矩阵重测前置）。

模式: 真实 stdio 子进程 —— uv/协议层 ClientSession <-> mcp_server.server
(与 mcpo/OpenWebUI 挂载同一入口), 每次调用记录:
  tool_name / 关键入参 / 响应摘要 / 耗时 ms / ok? / 命中护栏?
产出: _tools/mcp_ms_audit.jsonl (供报告《MCP Server 调用审计与生效证明》引用)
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
NOTES = []


def _payload(res):
    txt = " ".join(c.text for c in res.content if hasattr(c, "text"))
    try:
        return json.loads(txt)
    except Exception:
        return {"ok": False, "error": f"non-json: {txt[:120]}"}


def _summary(r, tool):
    d = r.get("data") or {}
    if tool == "db_query":
        return {"row_count": d.get("row_count"), "rows": d.get("rows")}
    if tool == "db_schema_discover":
        return {"table": d.get("table"), "owners": d.get("owners"),
                "col_count": len(d.get("columns") or []),
                "cols_head": [c["name"] for c in (d.get("columns") or [])[:14]]}
    if tool == "openapi_lookup":
        return {"total": d.get("total"), "shown": d.get("shown"),
                "ops": d.get("ops") or d.get("operations")}
    if tool == "crm_auth":
        return {"token_masked": d.get("token_masked"),
                "obtained_at": d.get("obtained_at"), "base_url": d.get("base_url")}
    if tool == "config_toggle_evict":
        return {"stage": d.get("stage"), "current": (d.get("would_change") or {})
                .get("current"), "target": (d.get("would_change") or {}).get("target")}
    return d if len(json.dumps(d, default=str)) < 800 else \
        {"keys": list(d)[:10]}


async def call(session, log, tool, args, note=""):
    t0 = time.time()
    res = await session.call_tool(tool, args)
    dt = round((time.time() - t0) * 1000)
    r = _payload(res)
    entry = {
        "tool": tool, "args": {k: (v if not isinstance(v, str) or len(v) < 90
                                   else v[:90] + "…") for k, v in args.items()},
        "ok": r.get("ok"), "summary": _summary(r, tool) if r.get("ok")
        else {"error": str(r.get("error"))[:160]},
        "ms": dt, "note": note,
        "guard_hit": (not r.get("ok")) and (
            "拦截" in str(r.get("error")) or "拒绝" in str(r.get("error"))
            or "白名单" in str(r.get("error")) or "只读" in str(r.get("error"))),
    }
    log.append(entry)
    with open(AUDIT_PATH, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")
    s = json.dumps(entry["summary"], ensure_ascii=False, default=str)
    print(f"  [MCP] {tool} ok={entry['ok']} {dt}ms  {s[:300]}")
    if note:
        NOTES.append(note)
    return r


async def main():
    params = StdioServerParameters(
        command=r"C:\Python314\python.exe",
        args=["-X", "utf8", "-m", "mcp_server.server"],
        cwd=ROOT,
        env={**os.environ, "PYTHONIOENCODING": "utf-8",
             "YTLC_ALLOWED_ENVS": "TRUNK,PREPROD"},
    )
    log = []
    print("=" * 76)
    print("STEP 1  MCP 摸底（stdio 子进程 <-> mcp_server.server, TRUNK）")
    print("=" * 76)
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as session:
            await session.initialize()
            tools = await session.list_tools()
            names = [t.name for t in tools.tools]
            print(f"  [MCP] list_tools -> {len(names)}: {names}")
            log.append({"tool": "__list_tools__", "args": {},
                        "ok": True, "summary": {"tools": names},
                        "ms": 0, "note": "协议握手+工具发现", "guard_hit": False})

            # 1.1 OpenAPI 契约: queryMsisdnList 定义
            r1 = await call(session, log, "openapi_lookup",
                            {"path": "queryMsisdnList"},
                            "查 queryMsisdnList 契约(参数/表)")
            # 1.2 OpenAPI 契约: evictNode (CRM 缓存刷新)
            r2 = await call(session, log, "openapi_lookup",
                            {"q": "evictNode"},
                            "查 evictNode 契约(缓存刷新通道)")
            # 1.3 表结构: CRM.ACC_NBR (服务读取侧主表)
            r3 = await call(session, log, "db_schema_discover",
                            {"table": "ACC_NBR", "schema": "CRM",
                             "knowledgebase": False},
                            "ACC_NBR@CRM 列结构(状态/ORG_ID/绑定)")
            # 1.4 表结构: config_item_param (QUERY_BY_CHANNEL_ID 落点)
            await call(session, log, "db_schema_discover",
                       {"table": "CONFIG_ITEM_PARAM", "schema": "CC2",
                        "knowledgebase": False},
                       "CONFIG_ITEM_PARAM@CC2 列结构")
            # 1.5 表结构: BFM_ORG / CONTACT_CHANNEL (渠道映射链)
            await call(session, log, "db_schema_discover",
                       {"table": "BFM_ORG", "schema": "CC", "knowledgebase": False},
                       "BFM_ORG@CC 列结构(渠道映射链)")
            await call(session, log, "db_schema_discover",
                       {"table": "CONTACT_CHANNEL", "schema": "CC",
                        "knowledgebase": False},
                       "CONTACT_CHANNEL@CC 列结构")
            # 1.6 CRM 鉴权健康 (evictNode 通道前置)
            await call(session, log, "crm_auth", {"action": "get_token"},
                       "CRM token 健康(evict 前置)")

            # 1.7 当前配置 QUERY_BY_CHANNEL_ID (基线记录)
            await call(session, log, "db_query",
                       {"sql": "SELECT PARAM_VALUE FROM cc2.config_item_param "
                               "WHERE PARAM_CODE='QUERY_BY_CHANNEL_ID' "
                               "AND SP_ID=101", "max_rows": 5},
                       "读当前 QUERY_BY_CHANNEL_ID 基线")

            # 1.8 渠道映射: channelId -> org (CC.BFM_ORG 二层 + CC2 对照)
            await call(session, log, "db_query", {
                "sql": "SELECT c.CHANNEL_ID, c.CONTACT_CHANNEL_CODE, "
                       "o.ORG_ID, o.ORG_NAME, o.ORG_CODE, o.PARENT_ORG_ID "
                       "FROM CC.CONTACT_CHANNEL c LEFT JOIN CC.BFM_ORG o "
                       "ON o.ORG_CODE = c.CONTACT_CHANNEL_CODE "
                       "WHERE c.CHANNEL_ID IN (2,4,24)",
                "max_rows": 10}, "ch2/4/24 -> org 映射(CC 口径)")
            await call(session, log, "db_query", {
                "sql": "SELECT o.ORG_ID, o.ORG_NAME, o.ORG_CODE "
                       "FROM CC2.BFM_ORG o WHERE o.ORG_CODE IN "
                       "(SELECT CONTACT_CHANNEL_CODE FROM CC2.CONTACT_CHANNEL "
                       "WHERE CHANNEL_ID IN (2,4,24)) OR o.ORG_ID IN "
                       "(113359, 41668, 41670)",
                "max_rows": 10}, "ch 映射对照(CC2 口径, 含 113359)")

            # 1.9 dealer 网点: A77820002MN -> org + 库存
            await call(session, log, "db_query", {
                "sql": "SELECT ORG_ID, ORG_NAME, ORG_CODE, PARENT_ORG_ID "
                       "FROM CC.BFM_ORG WHERE ORG_CODE='A77820002MN'",
                "max_rows": 5}, "dealerBranchCode A77820002MN -> org")
            await call(session, log, "db_query", {
                "sql": "SELECT ORG_ID, COUNT(*) FROM CRM.ACC_NBR "
                       "WHERE ORG_ID IN (SELECT ORG_ID FROM CC.BFM_ORG "
                       "WHERE ORG_CODE='A77820002MN') AND ACC_NBR_STATE='A' "
                       "AND (IS_BINDING_FLAG IS NULL OR IS_BINDING_FLAG='N') "
                       "GROUP BY ORG_ID",
                "max_rows": 5}, "dealer org A 状态可用库存")

            # 1.10 渠道 org 41668 / Enterprise-OPS(113359) 库存画像
            await call(session, log, "db_query", {
                "sql": "SELECT ORG_ID, COUNT(*) FROM CRM.ACC_NBR "
                       "WHERE ORG_ID IN (41668, 41670, 113359) "
                       "AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL "
                       "OR IS_BINDING_FLAG='N') GROUP BY ORG_ID",
                "max_rows": 10}, "渠道/业务样例 org 库存(41668/41670/113359)")

            # 1.11 公共池总量 (CRM 口径, 011 号段 + 全段)
            await call(session, log, "db_query", {
                "sql": "SELECT 'POOL_011' AS K, COUNT(*) FROM CRM.ACC_NBR "
                       "WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A' "
                       "AND (IS_BINDING_FLAG IS NULL OR IS_BINDING_FLAG='N') "
                       "AND ACC_NBR LIKE '011%' UNION ALL "
                       "SELECT 'POOL_ALL', COUNT(*) FROM CRM.ACC_NBR "
                       "WHERE ORG_ID IS NULL AND ACC_NBR_STATE='A' "
                       "AND (IS_BINDING_FLAG IS NULL OR IS_BINDING_FLAG='N')",
                "max_rows": 5}, "CRM 公共池可用量(011 段/全段)")

            # 1.12 V$SQL 三分支基线 (归因用)
            await call(session, log, "db_query", {
                "sql": "SELECT SQL_ID, EXECUTIONS FROM V$SQL WHERE SQL_ID IN "
                       "('16gtg8h6s5wm1','1m0f0qtpsz7xm','ckw084pz96t5m')",
                "max_rows": 5}, "V$SQL 三分支 executions 基线")

            # 1.13 治理护栏自证: 只读通道拒绝写路径 (预期 err)
            r13 = await call(session, log, "bss_api_read",
                             {"path": "reserveMsisdn",
                              "params": {"msisdn": "0110000001"},
                              "env": "TRUNK"},
                             "护栏自证: bss_api_read 拒绝写接口")
            # 1.14 治理护栏自证: 商用网段拦截 (预期 err)
            r14 = await call(session, log, "bss_api_read",
                             {"path": "queryMsisdnList", "env": "TRUNK",
                              "params": {"x": "http://10.25.1.1/x"}},
                             "护栏自证: 10.25.x.x 参数值拦截")

    print()
    print("=" * 76)
    print(f"STEP 1 完成: {len(log)} 条 MCP 调用记录 -> {AUDIT_PATH}")
    print("=" * 76)


if __name__ == "__main__":
    # 清空旧审计, 开始本轮记录
    open(AUDIT_PATH, "w", encoding="utf-8").close()
    asyncio.run(main())
