# -*- coding: utf-8 -*-
"""kit.db - Oracle CC DB base layer for YTLC BSS tests.

Wraps `oracle_conn_kit.OracleClient` (which is FORBIDDEN to modify) and loads
its connection parameters from the root `config_ocs.json` ("db" section);
any ORACLE_* environment variables override the file key-by-key (C3:
server deployments can run env-only, without config_ocs.json on disk).

Usage:
    from kit.db import get_db, query, query_one, execute

    rows = query("SELECT 1 FROM DUAL")
    #   (params from config_ocs.json, ORACLE_* env vars win if set)
    row  = query_one("SELECT iccid FROM sim_card WHERE iccid = :1", ["896..."])
    n    = execute("UPDATE t SET x = :1 WHERE id = :2", [v, tid])  # auto-commit
"""
import json
import os
import threading

# root dir = parent of this kit/ directory; config_ocs.json lives there
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT_DIR, "config_ocs.json")

# make the standalone kit importable regardless of how this module was loaded
_ROOT_ON_PATH = ROOT_DIR not in [os.path.abspath(p) for p in __import__("sys").path]
if _ROOT_ON_PATH:
    import sys
    sys.path.insert(0, ROOT_DIR)

from oracle_conn_kit import OracleClient  # noqa: E402  (read-only dependency)

_lock = threading.Lock()
_db = None
_cfg = None


def _env_overrides() -> dict:
    """C3 env override bridge (governance #3: credentials live in process env).

    Any of ORACLE_HOST / ORACLE_PORT / ORACLE_SERVICE / ORACLE_USER /
    ORACLE_PASSWORD / ORACLE_SCHEMA set in the environment wins over the
    config file value, key by key (partial override, not all-or-nothing).
    Passwords may be plain or enc:v1: (decrypted inside OracleClient).

    This lets a server run WITHOUT config_ocs.json on disk (env-only
    deployment) while local dev keeps using the gitignored file.
    """
    out = {}
    for suffix in ("HOST", "PORT", "SERVICE", "USER", "PASSWORD", "SCHEMA"):
        val = os.environ.get(f"ORACLE_{suffix}")
        if val:                       # empty string = not set (env.example semantics)
            key = "service_name" if suffix == "SERVICE" else suffix.lower()
            out[key] = val
    return out


def _load_config() -> dict:
    """Load the 'db' section from config_ocs.json (plain + enc:v1: passwords
    are both handled inside OracleClient), then apply ORACLE_* env overrides.

    File missing entirely + env vars present → env-only config (C3 server
    posture: credentials centralised in the server env file).
    """
    global _cfg
    if _cfg is None:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, encoding="utf-8") as f:
                data = json.load(f)
            section = dict(data.get("db", data))
        else:
            section = {}
        section.setdefault("schema", "CC")
        section.update(_env_overrides())
        _cfg = section
    return _cfg


def get_db() -> OracleClient:
    """Return the process-wide singleton OracleClient (thread-safe).

    The client is lazy-connecting and ping-checks + auto-reconnects on every
    operation (behaviour inherited from oracle_conn_kit), so long-running
    agents survive idle session timeouts.
    """
    global _db
    if _db is None:
        with _lock:
            if _db is None:
                _db = OracleClient.from_config(_load_config())
    return _db


def query(sql, params=None):
    """SELECT -> list of row tuples."""
    return get_db().query_all(sql, params or [])


def query_one(sql, params=None):
    """SELECT -> first row tuple or None."""
    return get_db().query_one(sql, params or [])


def execute(sql, params=None):
    """DML -> affected row count (auto-commit on success / rollback on error)."""
    return get_db().execute(sql, params or [])


def close():
    """Close the singleton connection (next get_db() reconnects lazily)."""
    global _db
    if _db is not None:
        _db.close()
        _db = None
