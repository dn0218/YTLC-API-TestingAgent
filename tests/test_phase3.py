# -*- coding: utf-8 -*-
"""Phase 3 自检套件 — 治理决策 #1/#2/#6 落地验证。

运行: python -m pytest tests/test_phase3.py -v
"""
import json
import os
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture()
def mcp():
    from mcp_server import server as m
    return m


def _payload(res):
    texts = [c.text for c in res.content if hasattr(c, "text")]
    return json.loads(" ".join(texts))


# ============================================================ #1 白名单/网段
def test_default_whitelist_trunk_preprod():
    from mcp_server.server import ALLOWED_ENVS
    assert set(ALLOWED_ENVS) == {"TRUNK", "PREPROD"}, ALLOWED_ENVS


def test_is_commercial_target_matrix():
    from mcp_server.server import is_commercial_target as f
    assert f("10.25.3.1") is True
    assert f("http://10.25.0.1:9097/x") is True
    assert f("https://10.25.255.255") is True
    assert f("10.26.128.14") is False          # TRUNK 不误伤
    assert f("10.26.128.7") is False
    assert f("10.256.1.1") is False            # 非法段不误判
    assert f("example.com") is False           # 域名不误判
    assert f("") is False


def test_bss_api_read_rejects_beta_env(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "bss_api_read", {"path": "queryOrderHis", "params": {},
                         "env": "BETA"}))
    pl = _payload(res)
    assert not pl["ok"] and "白名单" in pl["error"]


def test_bss_api_read_default_env_is_trunk(mcp):
    import asyncio
    import inspect
    sig = inspect.signature(mcp.bss_api_read)
    assert sig.parameters["env"].default == "TRUNK"


def test_bss_api_read_blocks_commercial_param(mcp):
    """参数值内嵌 10.25 URL → guard 在请求前拦截（不发 HTTP）。"""
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "bss_api_read",
        {"path": "queryOrderHis",
         "params": {"msisdn": "http://10.25.3.1:9097/x"},
         "env": "TRUNK", "timeout": 3}))
    pl = _payload(res)
    assert not pl["ok"] and "10.25" in pl["error"]


def test_preprod_without_url_explicit_reject(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "bss_api_read", {"path": "queryOrderHis", "params": {},
                         "env": "PREPROD"}))
    pl = _payload(res)
    # 未配置 YTLC_PREPROD_BASE_URL 时必须显式拒绝（不静默回退）
    if os.environ.get("YTLC_PREPROD_BASE_URL"):
        pytest.skip("PREPROD url configured in this shell")
    assert not pl["ok"] and "未配置" in pl["error"]


def test_guard_db_host_raises_on_commercial(monkeypatch):
    import mcp_server.server as m
    fake_cfg = {"host": "10.25.9.9"}
    import kit.db as kdb
    monkeypatch.setattr(kdb, "_load_config", lambda: fake_cfg, raising=False)
    monkeypatch.setattr(m, "_DB_HOST_CHECKED", False)
    with pytest.raises(ValueError):
        m._guard_db_host()


# ============================================================ C3 env 桥
def test_kit_db_env_override_bridge(monkeypatch, tmp_path):
    """ORACLE_* env 逐键覆盖 config 值（C3: 凭据集中在服务器 env）。"""
    import kit.db as kdb

    for k in ("ORACLE_HOST", "ORACLE_PORT", "ORACLE_SERVICE",
              "ORACLE_USER", "ORACLE_PASSWORD", "ORACLE_SCHEMA"):
        monkeypatch.delenv(k, raising=False)
    # 文件存在: env 只覆盖设置的键, 其余保持文件值
    monkeypatch.setattr(kdb, "_cfg", None)
    cfg = kdb._load_config()
    assert cfg["host"] == "10.26.128.2"          # 文件值 (TRUNK DB, 不误伤)
    monkeypatch.setattr(kdb, "_cfg", None)
    monkeypatch.setenv("ORACLE_HOST", "10.26.128.99")
    monkeypatch.setenv("ORACLE_SCHEMA", "CRM")
    cfg = kdb._load_config()
    assert cfg["host"] == "10.26.128.99"          # env 赢
    assert cfg["schema"] == "CRM"                 # env 赢
    assert cfg["port"] == 11521                   # 未设 env → 文件值保留
    assert cfg["user"] == "cc"                    # 未设 env → 文件值保留
    assert cfg["service_name"] == "cc"            # 未设 env → 文件值保留


def test_kit_db_env_only_without_config_file(monkeypatch, tmp_path):
    """config_ocs.json 缺席 + ORACLE_* env 全量 → env-only 配置成立
    (C3: 'config_ocs.json 不上服务器'可落地)。"""
    import kit.db as kdb

    fake = tmp_path / "no_such_config.json"
    monkeypatch.setattr(kdb, "CONFIG_PATH", str(fake))
    monkeypatch.setattr(kdb, "_cfg", None)
    for k in ("ORACLE_HOST", "ORACLE_PORT", "ORACLE_SERVICE",
              "ORACLE_USER", "ORACLE_PASSWORD", "ORACLE_SCHEMA"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ORACLE_HOST", "10.26.128.2")
    monkeypatch.setenv("ORACLE_PORT", "11521")
    monkeypatch.setenv("ORACLE_SERVICE", "cc")
    monkeypatch.setenv("ORACLE_USER", "cc")
    monkeypatch.setenv("ORACLE_PASSWORD", "plain-not-enc")   # 明文也接受(enc:v1: 走 OracleClient 解密)
    cfg = kdb._load_config()
    assert cfg == {"host": "10.26.128.2", "port": "11521", "service_name": "cc",
                   "user": "cc", "password": "plain-not-enc", "schema": "CC"}
    # 环境最小形态: 只给 host+service (port/其他键沿用上段 env) 也能构造
    import oracle_conn_kit.oracle_conn as oc
    monkeypatch.setattr(kdb, "_cfg", None)
    monkeypatch.setenv("ORACLE_PASSWORD", "plain-not-enc")
    client = kdb.get_db()  # noqa: F841 — 不连接, 只验证构造不抛
    # env port 为字符串 "11521" — from_config int() 归一后 dsn 正确
    assert client._dsn == "10.26.128.2:11521/cc", client._dsn  # lazy, 未连接
    kdb.close()


def test_guard_db_host_env_override_priority(monkeypatch):
    """env ORACLE_HOST=商用网段 → 启动守卫必须命中（env 优先于文件）。"""
    import mcp_server.server as m
    import kit.db as kdb

    monkeypatch.setattr(kdb, "_cfg", None)
    monkeypatch.setattr(kdb, "CONFIG_PATH",
                        str(Path(kdb.ROOT_DIR) / "no_such_file.json"))
    for k in ("ORACLE_HOST", "ORACLE_PORT", "ORACLE_SERVICE",
              "ORACLE_USER", "ORACLE_PASSWORD", "ORACLE_SCHEMA"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("ORACLE_HOST", "10.25.1.1")
    monkeypatch.setattr(m, "_DB_HOST_CHECKED", False)
    with pytest.raises(ValueError):
        m._guard_db_host()


# ============================================================ #2 写分级
def test_baseline_restore_never_autoconfirms(mcp):
    """baseline_restore 不在低风险表 → env 开启也不得免确认。"""
    import asyncio
    from mcp_server.config import autoconfirm_allowed
    os.environ["YTLC_AUTOCONFIRM_LOW_RISK"] = "1"
    try:
        assert autoconfirm_allowed("baseline_restore") is False
        assert autoconfirm_allowed("stock_mirror_ops") is False
        assert autoconfirm_allowed("config_toggle_evict") is True
    finally:
        os.environ.pop("YTLC_AUTOCONFIRM_LOW_RISK", None)


def test_lowrisk_autoconfirm_off_by_default():
    from mcp_server.config import autoconfirm_allowed
    os.environ.pop("YTLC_AUTOCONFIRM_LOW_RISK", None)
    assert autoconfirm_allowed("config_toggle_evict") is False


# ============================================================ #6 固定 stdio
def test_no_http_flags_in_main():
    import inspect
    from mcp_server import server as m
    src = inspect.getsource(m.main)
    assert "--http" not in src and 'transport="stdio"' in src


def test_legacy_http_arg_accepted_stdio_only():
    """--http 兼容: 静默接受且仍跑 stdio（EOF 即退，退出码 0）。"""
    import subprocess
    r = subprocess.run(
        [sys.executable, "-m", "mcp_server.server", "--http"],
        cwd=str(ROOT), capture_output=True, timeout=60,
        stdin=subprocess.DEVNULL)
    assert r.returncode == 0, r.stderr[:300]
    assert b'"jsonrpc"' not in r.stdout      # stdout 零非协议输出


def test_stdout_protocol_only_during_handshake():
    """stdio 握手报文只出现在 stdout（客户端可读），无 print 杂音。"""
    import subprocess
    init = (b'{"jsonrpc":"2.0","id":1,"method":"initialize","params":'
            b'{"protocolVersion":"2025-06-18","capabilities":{},'
            b'"clientInfo":{"name":"p3test","version":"0"}}}\n')
    r = subprocess.run(
        [sys.executable, "-m", "mcp_server.server"],
        cwd=str(ROOT), input=init, capture_output=True, timeout=60)
    assert r.returncode == 0
    assert b'"serverInfo"' in r.stdout       # 握手响应可读
    assert b"Traceback" not in r.stderr      # 无异常杂音


# ============================================================ #6 日志保留
@pytest.fixture()
def audit_env(tmp_path, monkeypatch):
    from mcp_server import audit
    monkeypatch.setattr(audit, "LOG_DIR", str(tmp_path))
    monkeypatch.setattr(audit, "LOG_PATH", str(tmp_path / "mcp_audit.jsonl"))
    monkeypatch.setattr(audit, "LEDGER_PATH", str(tmp_path / "stock_ledger.jsonl"))
    yield audit
    audit.configure(retention_days=30, max_mb=50, keep=3)


def test_retention_defaults():
    from mcp_server import audit
    assert audit.RETENTION_DAYS == 30 and audit.ROTATE_MAX_MB == 50 \
        and audit.ROTATE_KEEP == 3


def test_retention_env_override(monkeypatch):
    monkeypatch.setenv("MCP_AUDIT_RETENTION_DAYS", "7")
    monkeypatch.setenv("MCP_AUDIT_MAX_MB", "5")
    monkeypatch.setenv("MCP_AUDIT_ROTATE_KEEP", "2")
    import importlib
    from mcp_server import audit
    importlib.reload(audit)
    assert audit.RETENTION_DAYS == 7 and audit.ROTATE_MAX_MB == 5 \
        and audit.ROTATE_KEEP == 2
    importlib.reload(audit)  # restore


def test_rotate_by_size(audit_env):
    a = audit_env
    a.configure(max_mb=0, keep=3)            # 0MB → 每次 append 后即轮转
    for i in range(4):
        a.record("t", {"i": i}, {"ok": True, "data": {}}, 1.0)
    files = sorted(p.name for p in Path(a.LOG_DIR).glob("mcp_audit.jsonl*"))
    assert any(f.startswith("mcp_audit.jsonl.") for f in files), files
    assert len(files) <= 4  # 1 base + keep-1 rotations (0MB edge-case reads)


def test_rotation_generations_capped(audit_env):
    a = audit_env
    a.configure(max_mb=0, keep=2)
    for i in range(6):
        a.record("t", {"i": i}, {"ok": True, "data": {}}, 1.0)
    gens = [p.name for p in Path(a.LOG_DIR).glob("mcp_audit.jsonl.*")]
    assert len(gens) <= 2, gens              # 只留 keep 代


def test_age_cleanup(audit_env):
    a = audit_env
    a.configure(retention_days=0)            # 一切皆过期
    old = Path(a.LOG_DIR) / "mcp_audit.jsonl.1"
    old.write_text('{"x":1}\n', encoding="utf-8")
    os.utime(old, (time.time() - 86400 * 2,) * 2)
    removed = a.enforce_retention()
    assert "mcp_audit.jsonl.1" in removed
    assert not old.exists()


def test_ledger_exempt_from_retention(audit_env):
    """stock_ledger.jsonl 永不被清理/轮转（问责依据）。"""
    a = audit_env
    led = Path(a.LOG_DIR) / "stock_ledger.jsonl"
    led.write_text('{"id":"x"}\n', encoding="utf-8")
    os.utime(led, (time.time() - 86400 * 365,) * 2)   # 一年前
    a.configure(retention_days=0)
    assert a.enforce_retention() == []       # 不删
    assert led.exists()
    a.configure(max_mb=0)                    # 轮转也不碰它
    a.record("t", {}, {"ok": True, "data": {}}, 1.0)
    assert led.exists() and not list(Path(a.LOG_DIR).glob("stock_ledger.jsonl.*"))


def test_audit_record_still_redacts(audit_env):
    a = audit_env
    a.record("t", {"token": "A" * 40}, {"ok": True, "data": {}}, 1.0)
    line = Path(a.LOG_PATH).read_text(encoding="utf-8").strip()
    assert "A" * 40 not in line
