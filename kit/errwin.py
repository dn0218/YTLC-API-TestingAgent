# -*- coding: utf-8 -*-
"""kit.errwin - error message truncation for YTLC BSS test outputs.

铁律 (from shared brain): 报错信息只取前 50 字符, 绝不全量返回/全量打印。
长 errorMsg (ZSmart 堆栈、参数回显) 会把聊天窗口与 shared_brain.md 撑爆,
历史上多次因此丢失上下文。所有落盘/记录前统一过 extract_err()。
"""
import json

ERR_WINDOW = 50  # hard limit: first N chars of any error text


def _to_text(obj):
    """Best-effort flatten of response payload (str / dict / bytes) to text."""
    if obj is None:
        return ""
    if isinstance(obj, bytes):
        return obj.decode("utf-8", errors="replace")
    if isinstance(obj, str):
        return obj
    if isinstance(obj, (dict, list)):
        try:
            return json.dumps(obj, ensure_ascii=False)
        except Exception:                       # noqa: BLE001
            return str(obj)
    return str(obj)


def extract_err(response_text, width=ERR_WINDOW):
    """Return ONLY the first `width` (default 50) chars of the error text.

    Accepts a raw response body (str), or a parsed dict/list (e.g. resp.json()).
    Order of extraction for dict payloads:
        result.errorMsg -> result.errorDescription -> message -> error
        -> full JSON (truncated)
    Newlines are collapsed to spaces so the window stays one single line.

    绝不全量返回: output is always <= width + len("...") chars.
    """
    txt = _to_text(response_text).strip()

    # for dict payloads prefer the dedicated error fields
    if isinstance(response_text, dict):
        result = response_text.get("result")
        if isinstance(result, dict):
            for key in ("errorMsg", "errorDescription", "errorDesc"):
                val = result.get(key)
                if val:
                    txt = str(val).strip()
                    break
        if response_text.get("message"):
            txt = str(response_text["message"]).strip()

    txt = " ".join(txt.split())                 # collapse \n / tabs
    if len(txt) <= width:
        return txt
    return txt[:width] + "..."
