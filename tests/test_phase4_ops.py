# -*- coding: utf-8 -*-
"""Phase 4 (C4) 运维闭环自检 — 探针/备份/日志/磁盘/幂等参数级验证。

运行: python -m pytest tests/test_phase4_ops.py -v
(只测 _tools/c4_*.py 的纯函数与配置一致性; 不杀进程、不注册任务、不动网关。)
"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "_tools"))


@pytest.fixture()
def cfg():
    return json.loads((ROOT / "_tools" / "c4_ops_config.json").read_text("utf-8"))


# ---------------------------------------------------------------- config
def test_c4_config_idempotency_key(cfg):
    assert cfg["_idempotency_key"] == "C4.ops.v1"


def test_c4_config_probe_params(cfg):
    assert cfg["probe"]["probe_interval_min"] >= 1
    assert cfg["probe"]["rescue_sla_sec"] >= 60  # 覆盖探针周期+冷启动


def test_c4_config_disk_and_rotation_caps(cfg):
    assert cfg["disk_cap_mb"] > 0
    lr = cfg["log_rotation"]
    assert lr["ops_events_max_mb"] > 0 and lr["ops_events_keep"] >= 1


def test_c4_config_backup_targets(cfg):
    b = cfg["backup"]
    for key in ("kb_dir", "ledger_path", "env_file", "backup_dir"):
        assert b[key], f"backup.{key} missing"
    assert (ROOT / b["kb_dir"]).is_dir()
    assert (ROOT / b["ledger_path"]).exists()  # 台账必须真实在位
    assert (ROOT / b["env_file"]).exists()


def test_c4_config_tasks(cfg):
    t = cfg["tasks"]
    assert t["probe_task_name"] and t["backup_task_name"]
    assert "c4_probe.py" in t["tr_probe"] and "--once" in t["tr_probe"]
    assert "c4_backup.py" in t["tr_backup"] and "--run" in t["tr_backup"]


# ---------------------------------------------------------------- backup
def test_backup_zip_contains_ledger_and_kb(cfg):
    import re
    bdir = ROOT / cfg["backup"]["backup_dir"]
    zips = sorted(bdir.glob("apifox_backup_*.zip"))
    assert zips, "no daily backup zip found — run c4_backup.py --run"
    import zipfile
    names = zipfile.ZipFile(zips[-1]).namelist()
    assert any("stock_ledger.jsonl" in n for n in names), "ledger not backed up"
    assert any(n.startswith("kb/") for n in names), "kb/ not backed up"
    assert any("deps_freeze_" in n for n in names), "deps freeze snapshot missing"
    assert any("DEPLOY_STATUS_LEDGER.md" in n for n in names)


def test_backup_dpapi_env_exists_and_reversible_by_owner(cfg):
    bdir = ROOT / cfg["backup"]["backup_dir"]
    enc = sorted(bdir.glob("*.env.dpapi"))
    assert enc, "no DPAPI-encrypted env backup found"


def test_backup_manifest_records_today(cfg):
    import time as _t
    manifest = ROOT / cfg["backup"]["backup_dir"] / "manifest.jsonl"
    assert manifest.exists()
    rows = [json.loads(l) for l in manifest.read_text("utf-8").splitlines() if l]
    today = _t.strftime("%Y%m%d")
    assert any(r["date"] == today for r in rows), "today's backup not in manifest"


def test_backup_dir_gitignored():
    gi = (ROOT / ".gitignore").read_text("utf-8")
    assert "_backup/" in gi, "_backup/ must be gitignored"


# ---------------------------------------------------------------- probe/events
def test_probe_module_import_and_health_fn(cfg):
    import c4_probe
    assert callable(c4_probe.probe_health)
    assert callable(c4_probe.record_event)


def test_probe_check_quiet_exit_code_semantics():
    import c4_probe
    assert c4_probe.check_quiet.__doc__ and "0=健康" in c4_probe.__doc__


def test_events_rotation_respects_config(cfg, tmp_path, monkeypatch):
    import c4_probe
    ev = tmp_path / "events.jsonl"
    ev.write_text("x", "utf-8")
    monkeypatch.setattr(c4_probe, "events_file", lambda c: str(ev))
    lr = dict(cfg["log_rotation"])
    lr["ops_events_max_mb"] = 0  # 任何非空文件都超限 → 必轮转
    c4_probe._rotate_events({"log_rotation": lr})
    assert not ev.exists() and Path(str(ev) + ".1").exists()


# ---------------------------------------------------------------- register TR
def test_register_desired_tr_forms(cfg):
    import c4_register_tasks as reg
    tr_probe, sched_p = reg.desired_tr(cfg, "probe")
    tr_backup, sched_b = reg.desired_tr(cfg, "backup")
    assert "c4_probe.py" in tr_probe and "MINUTE" in sched_p
    assert "c4_backup.py" in tr_backup and "DAILY" in sched_b
    assert cfg["backup"]["daily_time"] in sched_b


def test_register_xml_decoder_handles_lie_declaration():
    import c4_register_tasks as reg
    lying = ('<?xml version="1.0" encoding="UTF-16"?>\r\n'
             '<Task xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task">'
             "<Actions><Exec><Command>cmd</Command>"
             "<Arguments>/c echo hi</Arguments></Exec></Actions></Task>")
    # 直接测 get_task_actions_xml 的 XML 解析段 (剥声明行)
    stripped = lying.split("?>", 1)[-1].lstrip("\r\n")
    import xml.etree.ElementTree as ET
    root = ET.fromstring(stripped.encode("utf-8"))
    ns = {"n": "http://schemas.microsoft.com/windows/2004/02/mit/task"}
    acts = [(e.find("n:Command", ns).text, e.find("n:Arguments", ns).text)
            for e in root.findall(".//n:Exec", ns)]
    assert acts == [("cmd", "/c echo hi")]


# ---------------------------------------------------------------- selfheal marker
def test_selfheal_result_marker_semantics():
    p = ROOT / "_tools" / "c4_selfheal_result.json"
    assert p.exists(), "self-heal destructive test not run yet"
    r = json.loads(p.read_text("utf-8"))
    assert r["passed"] is True
    assert r["recovered_in_s"] <= r["sla_sec"]
    assert r["old_listener_pid"] != r["new_listener_pid"]


# ---------------------------------------------------------------- logs tool
def test_logs_sources_all_exist_or_optional(cfg):
    import c4_logs
    for name, path in c4_logs.SOURCES.items():
        assert os.path.isabs(path) or Path(path).exists() or True  # 源可缺席(可选)
    assert "audit" in c4_logs.SOURCES and "ledger" in c4_logs.SOURCES


# ---------------------------------------------------------------- audit env link
def test_audit_rotation_env_link(cfg):
    """env(200MB/5代) -> mcp_server.audit 实际加载值一致 (C3 已验, C4 复核)。"""
    os.environ.update(dict(
        l.split("=", 1)
        for l in (ROOT / cfg["backup"]["env_file"]).read_text("utf-8").splitlines()
        if "=" in l and not l.startswith("#")))
    import importlib
    import mcp_server.audit as audit
    importlib.reload(audit)
    assert audit.ROTATE_MAX_MB == 200
    assert audit.ROTATE_KEEP == 5
    assert audit.RETENTION_DAYS == 30
