# -*- coding: utf-8 -*-
"""mcp_server.redact — 统一脱敏（黄金规则 #7）。

所有 MCP Tool 输出在返回前必须过 redact_obj()：
- 键名命中 SENSITIVE_KEYS → 值掩码（保留类型提示与长度）
- 任意字符串值内嵌 base64-ish token / 疑似密码 → 掩码
- MSISDN/ICCID 类标识可选尾 4 位保留（模式 B）
"""
import re

SENSITIVE_KEYS = {
    "password", "passwd", "pwd", "token", "authorization", "csrf",
    "csrf_token", "x-csrf-token", "sessionid", "session_id", "secret",
    "api_key", "apikey", "ppc_pwd", "pps_pwd", "ki", "ki_plain", "puk1",
    "puk2", "pin1", "pin2", "imsi", "cookie",
}
_TOKEN_RE = re.compile(r"^[A-Za-z0-9+/]{28,}={0,2}$")           # bare base64-ish
_KV_TOKEN_RE = re.compile(
    r"(authorization[\"\']?\s*[:=]\s*[\"\']?)([A-Za-z0-9+/=]{16,})", re.I)
_PWD_RE = re.compile(
    r"(password[\"\']?\s*[:=]\s*[\"\']?)([^\"\',\s}]{4,})", re.I)


def mask_value(v, keep=4):
    s = str(v)
    if len(s) <= keep:
        return "***"
    return f"***({len(s)}ch)…{s[-keep:]}"


def redact_str(s):
    s = _KV_TOKEN_RE.sub(lambda m: m.group(1) + "[REDACTED]", s)
    s = _PWD_RE.sub(lambda m: m.group(1) + "[REDACTED]", s)
    return s


def redact_obj(obj, keep=4, _depth=0):
    """Recursively mask sensitive values. Returns a JSON-safe copy."""
    if _depth > 12:
        return "…"
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            kl = str(k).lower()
            if kl in SENSITIVE_KEYS or kl.endswith("_token") or kl.endswith("_password"):
                out[k] = mask_value(v, keep) if v else v
            else:
                out[k] = redact_obj(v, keep, _depth + 1)
        return out
    if isinstance(obj, (list, tuple)):
        return [redact_obj(v, keep, _depth + 1) for v in obj]
    if isinstance(obj, str):
        if _TOKEN_RE.match(obj):
            return mask_value(obj, keep)
        return redact_str(obj)
    return obj
