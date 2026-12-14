# -*- coding: utf-8 -*-
"""common.history - history.json 追加式写入（带并发文件锁）。

记录规范（每条）：
{
  "ts": "UTC ISO8601",
  "case_id": "ARL-001",
  "request": {"payload": {...}, "params": {...}},
  "response": {"http_status": 200, "body": {...}, "elapsed_ms": 123},
  "verdict": "PASS" | "FAIL",
  "notes": "断言明细或人工备注"
}
"""
from __future__ import annotations

import json
import os
import threading

from common.runner import now_iso

_LOCK = threading.Lock()


def _hist_path(api_dir: str) -> str:
    return os.path.join(api_dir, "history.json")


def load(api_dir: str) -> list[dict]:
    p = _hist_path(api_dir)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def append(api_dir: str, entry: dict) -> dict:
    """追加一条历史记录（含 ts / request / response / verdict）。自动补 ts。"""
    entry.setdefault("ts", now_iso())
    with _LOCK:
        p = _hist_path(api_dir)
        rows = load(api_dir)
        rows.append(entry)
        tmp = p + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        os.replace(tmp, p)
    return entry


def make_entry(case_id: str, rec: dict, verdict: str, notes: str = "",
               checks: list[dict] | None = None) -> dict:
    """把 runner 的 rec 转成 history 条目。"""
    return {
        "ts": now_iso(),
        "case_id": case_id,
        "request": rec.get("request"),
        "response": {
            "http_status": rec.get("http_status"),
            "body": rec.get("body"),
            "elapsed_ms": rec.get("elapsed_ms"),
            "error": rec.get("error"),
        },
        "verdict": "PASS" if verdict.upper() == "PASS" else "FAIL",
        "notes": notes,
        "checks": checks or [],
    }


def summary(api_dir: str) -> dict:
    """统计该接口历史：总条数 / PASS / FAIL / 最近一次结论。"""
    rows = load(api_dir)
    p = sum(1 for r in rows if r.get("verdict") == "PASS")
    f = len(rows) - p
    return {"total": len(rows), "pass": p, "fail": f,
            "last": rows[-1] if rows else None}
