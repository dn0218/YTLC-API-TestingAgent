# -*- coding: utf-8 -*-
"""common.runner - API 请求封装（复用 kit.api 的传输层，叠加框架所需能力）。

职责：
1. 统一入口 call_api(op, payload, params) —— 自动注入 Authorization / requestId / channelId
2. 采集每次调用的完整记录（时间戳/请求/响应/耗时/错误）
3. 与 kit.db 联动的 DB 复核钩子（可选）

约定：
- Authorization 使用环境 token（{{token}}），不用 OpenAPI 字面量（历史全 401）
- channelId 默认 "4"（YesShop，已验证可用）
- requestId 由 gen_request_id() 保证唯一
"""
from __future__ import annotations

import time
from datetime import datetime, timezone

from kit import api as kit_api


def now_iso() -> str:
    """UTC ISO8601 时间戳，用于 history.json。"""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def call_api(op: str, payload: dict | None = None, params: dict | None = None,
             channel_id: str = kit_api.CHANNEL_YES_SHOP,
             timeout: int = kit_api.DEFAULT_TIMEOUT,
             extra_headers: dict | None = None) -> dict:
    """执行一次接口调用并返回结构化记录。

    返回 dict 结构：
      ts / op / request{payload,params} / http_status / body / elapsed_ms / error
    不会因业务失败抛异常；网络/HTTP 层错误记录在 error 字段。
    """
    payload = dict(payload or {})
    params = dict(params or {})
    # 自动补 requestId / channelId（GET 查询参数版）
    payload.setdefault("requestId", kit_api.gen_request_id())
    payload.setdefault("channelId", channel_id)
    params.setdefault("requestId", payload.get("requestId"))
    params.setdefault("channelId", channel_id)

    rec = {
        "ts": now_iso(),
        "op": op,
        "request": {"payload": payload, "params": params},
        "http_status": None,
        "body": None,
        "elapsed_ms": None,
        "error": None,
    }
    method = "GET" if op.lower().startswith(("query", "get")) else "POST"
    t0 = time.time()
    try:
        resp = kit_api.send_request(method, op, headers=extra_headers,
                                    params=params or None,
                                    json=payload or None, timeout=timeout)
        rec["http_status"] = resp.status_code
        try:
            rec["body"] = resp.json()
        except ValueError:
            rec["body"] = {"_raw": resp.text[:2000]}
        rec["elapsed_ms"] = int((time.time() - t0) * 1000)
    except Exception as e:  # noqa: BLE001 - 记录一切失败，不中断批次
        rec["elapsed_ms"] = int((time.time() - t0) * 1000)
        rec["error"] = f"{type(e).__name__}: {e}"
    return rec


def biz_code(resp_rec: dict) -> str | None:
    """TRUNK 信封适配：业务码在 body.result.resultCode；裸结构在 body.resultCode。"""
    body = resp_rec.get("body") or {}
    res = body.get("result")
    res = res if isinstance(res, dict) else body
    return res.get("resultCode")


def ok(resp_rec: dict) -> bool:
    """业务成功判定：HTTP 200 且业务层 resultCode == '0'（TRUNK 信封适配）。"""
    return (resp_rec.get("http_status") == 200
            and biz_code(resp_rec) == "0")
