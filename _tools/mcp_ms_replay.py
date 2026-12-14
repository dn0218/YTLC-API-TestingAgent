# -*- coding: utf-8 -*-
"""回放最近一次 bss_api_read(queryMsisdnList) 的完整响应 (直接会话内重放并取全文)。"""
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
            t0 = time.time()
            res = await session.call_tool("bss_api_read", {
                "path": "queryMsisdnList", "env": "TRUNK",
                "params": {"channelId": "2", "noOfMsisdn": "3",
                           "commonPoolFlag": "Y"}, "timeout": 30})
            dt = round((time.time() - t0) * 1000)
            r = _payload(res)
            d = r.get("data") or {}
            resp = d.get("response") or {}
            res_body = resp.get("result") or {}
            dtos = res_body.get("msisdnDtoList") or []
            print(f"  [MCP] bss_api_read queryMsisdnList(ch2,n=3) ok={r.get('ok')} "
                  f"{dt}ms http={d.get('http_status')}")
            print(f"  resultCode={res_body.get('resultCode')} "
                  f"resultMsg={res_body.get('resultMsg')} count={len(dtos)}")
            for x in dtos:
                print("   ", json.dumps(x, ensure_ascii=False)[:220])
            entry = {"tool": "bss_api_read", "args": {
                "path": "queryMsisdnList", "env": "TRUNK",
                "params": {"channelId": "2", "noOfMsisdn": "3",
                           "commonPoolFlag": "Y", "timeout": 30}},
                "ok": r.get("ok"),
                "summary": {"http": d.get("http_status"),
                            "resultCode": res_body.get("resultCode"),
                            "count": len(dtos),
                            "msisdns": [x.get("msisdn") for x in dtos]},
                "ms": dt, "note": "业务样例复现 ch2 n=3 响应明细回放",
                "guard_hit": False}
            with open(AUDIT_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False, default=str) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
