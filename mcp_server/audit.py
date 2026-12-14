# -*- coding: utf-8 -*-
"""mcp_server.audit — 调用审计日志（JSONL，自动脱敏）。

每次 Tool 调用写一行: ts/tool/action/args(redacted)/result_summary/duration_ms。
位置: mcp_server/audit_logs/mcp_audit.jsonl（gitignored）。
"""
import json
import os
import threading
from datetime import datetime, timezone

# NOTE: no import-time stdout wrapping (pytest/MCP own the streams).
from .redact import redact_obj  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG_DIR = os.path.join(ROOT, "mcp_server", "audit_logs")
LOG_PATH = os.path.join(LOG_DIR, "mcp_audit.jsonl")
LEDGER_PATH = os.path.join(LOG_DIR, "stock_ledger.jsonl")

# ---------------------------------------------------------------- retention
# Phase 3 治理决策 #6: 日志保留策略可配置（默认 30 天 / 50MB 轮转 / 留 3 代）。
# stock_ledger.jsonl 是还原台账（问责依据）——永不参与保留期清理/轮转删除。
def _env_int(name, default):
    try:
        return int(os.environ.get(name, default))
    except (TypeError, ValueError):
        return default


RETENTION_DAYS = _env_int("MCP_AUDIT_RETENTION_DAYS", 30)
ROTATE_MAX_MB = _env_int("MCP_AUDIT_MAX_MB", 50)
ROTATE_KEEP = _env_int("MCP_AUDIT_ROTATE_KEEP", 3)
_AGE_CHECK_EVERY = 100          # records between lazy age-based cleanups
_age_counter = 0

_lock = threading.Lock()


def configure(retention_days=None, max_mb=None, keep=None):
    """Programmatic override of retention settings (tests / embedding)."""
    global RETENTION_DAYS, ROTATE_MAX_MB, ROTATE_KEEP
    if retention_days is not None:
        RETENTION_DAYS = int(retention_days)
    if max_mb is not None:
        ROTATE_MAX_MB = int(max_mb)
    if keep is not None:
        ROTATE_KEEP = max(1, int(keep))


def log_path():
    """Public accessor (tests use this; str constant kept for internals)."""
    import pathlib
    return pathlib.Path(LOG_PATH)


def _rotate_if_oversize(path):
    """Shift path -> path.1 -> path.2 ... keeping ROTATE_KEEP generations."""
    try:
        if os.path.getsize(path) <= ROTATE_MAX_MB * 1024 * 1024:
            return False
    except OSError:
        return False
    with _lock:
        for gen in range(ROTATE_KEEP - 1, 0, -1):
            src = f"{path}.{gen}"
            dst = f"{path}.{gen + 1}"
            if os.path.exists(src):
                os.replace(src, dst)
        os.replace(path, f"{path}.1")
    return True


def enforce_retention(now=None):
    """Delete audit rotations older than RETENTION_DAYS (ledger exempted).

    Returns list of removed files. `now` injectable for tests (epoch sec).
    """
    import time as _time
    now = now if now is not None else _time.time()
    cutoff = now - RETENTION_DAYS * 86400
    removed = []
    _ensure_dir()
    for name in os.listdir(LOG_DIR):
        if not name.startswith("mcp_audit.jsonl"):
            continue  # never touch stock_ledger.jsonl or unrelated files
        full = os.path.join(LOG_DIR, name)
        try:
            if os.path.getmtime(full) < cutoff:
                os.remove(full)
                removed.append(name)
        except OSError:
            continue
    return removed


def _ensure_dir():
    os.makedirs(LOG_DIR, exist_ok=True)


def record(tool, args, result, duration_ms, ok=True):
    """Append one audit line (args & result are redacted before hit disk).

    Retention: lazy enforcement — size rotation checked every append,
    age-based cleanup every _AGE_CHECK_EVERY appends (cheap stat loop).
    """
    global _age_counter
    entry = {
        "ts": datetime.now(timezone.utc).isoformat(timespec="milliseconds"),
        "tool": tool,
        "args": redact_obj(args),
        "ok": bool(ok),
        "duration_ms": round(duration_ms, 1),
        "result_summary": _summarize(result),
    }
    _ensure_dir()
    with _lock:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    _rotate_if_oversize(LOG_PATH)
    _age_counter += 1
    if _age_counter >= _AGE_CHECK_EVERY:
        _age_counter = 0
        enforce_retention()
    return entry


def _summarize(result):
    if isinstance(result, dict):
        r = result.get("data", result)
        if isinstance(r, dict):
            keys = list(r.keys())[:8]
            return {"keys": keys, "ok": result.get("ok")}
        if isinstance(r, list):
            return {"list_len": len(r)}
    return {"type": type(result).__name__}


def ledger_append(entry):
    """stock_mirror_ops 台账（快照 + 操作 + 时间，还原依据）。"""
    entry = dict(entry)
    entry["ts"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    entry.setdefault("reverted", False)
    _ensure_dir()
    with _lock:
        with open(LEDGER_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def ledger_load():
    if not os.path.exists(LEDGER_PATH):
        return []
    out = []
    with open(LEDGER_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return out


def ledger_mark_reverted(ids):
    """把台账项标记为已还原（重写文件）。"""
    _ensure_dir()
    with _lock:
        rows = ledger_load()
        for r in rows:
            if r.get("id") in ids:
                r["reverted"] = True
        tmp = LEDGER_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        os.replace(tmp, LEDGER_PATH)
