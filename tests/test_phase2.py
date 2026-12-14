# -*- coding: utf-8 -*-
"""Phase 2 自检套件（离线优先，不依赖内网/DB 即可跑通主体）。

覆盖:
  A. 知识库检索（引用、过滤、幽灵路径改写、片段去重）
  B. 凭证脱敏（redact_obj：键/裸 token/内嵌 kv；配置文件无明文断言）
  C. MCP 只读工具（openapi_lookup 真调用；db_query DML 拦截/伪装拦截；
     bss_api_read 写接口拒绝；环境白名单拒绝）
  D. MCP 写工具确认拦截（confirmed!=true 只预览不落库——不触 DB/HTTP 即验证
     返回 stage=preview_only；db_write 未被调用以 monkeypatch 断言证明）
  E. 归档与隔离产物存在性 + kit.api 无硬编码 token

运行:
    pytest tests/test_phase2.py -v          # 离线全部可跑
    pytest tests/test_phase2.py -v -m live  # 追加在线冒烟（需内网）
"""
import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
# NOTE: no stdout re-wrapping here — pytest's capture owns the streams;

# ---------------------------------------------------------------- fixtures
@pytest.fixture(scope="module")
def mcp():
    from mcp_server import server as m
    return m


# ================================================================ A. kb 检索
def test_kb_search_returns_sources():
    from kb.search import main as _  # noqa: F401  (import sanity)
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "kb" / "search.py"),
                        "dealerBranchCode 冲突 废止", "--top", "3", "--json"],
                       capture_output=True, timeout=60)
    data = json.loads(r.stdout.decode("utf-8", errors="replace"))
    assert data["results"], "检索应命中"
    top = data["results"][0]
    assert "conflict_register" in top["source"], f"裁决文件应排第一: {top['source']}"
    assert "#L" in top["source"], "来源必须带行号引用"


def test_kb_search_ghost_path_rewrite():
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "kb" / "search.py"),
                        "v27_retest_7193 evidence", "--top", "2", "--json"],
                       capture_output=True, timeout=60)
    out = r.stdout.decode("utf-8", errors="replace")
    assert "Test_7193" in out, "幽灵路径应被改写为 Test_7193"


def test_kb_search_filters():
    import subprocess
    r = subprocess.run([sys.executable, str(ROOT / "kb" / "search.py"),
                        "ACC_NBR", "--domain", "db-schema", "--schema", "CRM",
                        "--top", "5", "--json"],
                       capture_output=True, timeout=60)
    data = json.loads(r.stdout.decode("utf-8", errors="replace"))
    assert data["results"], "domain/schema 过滤应有命中"


# ================================================================ B. 脱敏
def test_redact_sensitive_keys():
    from mcp_server.redact import redact_obj
    obj = {"Authorization": "c2FtcGxlVG9rZW5WYWx1ZU9ubHlGb3JUZXN0aW5n",
           "nested": {"password": "SamplePassw0rd", "plain": "hello"}}
    out = redact_obj(obj)
    assert "c2FtcGxl" not in json.dumps(out)
    assert "SamplePassw0rd" not in json.dumps(out)
    assert out["nested"]["plain"] == "hello"


def test_redact_embedded_kv_and_bare_token():
    from mcp_server.redact import redact_obj, _TOKEN_RE
    s = 'headers={"Authorization": "c2FtcGxlVG9rZW5WYWx1ZU9ubHlGb3JUZXN0aW5n"}'
    assert "[REDACTED]" in redact_obj(s)
    assert _TOKEN_RE.match("c2FtcGxlVG9rZW5WYWx1ZU9ubHlRm9yVGVzdGluZw==")


def test_no_plaintext_password_in_configs():
    for name in ("config_ocs.json", "config_preprod.json"):
        p = ROOT / name
        if not p.exists():          # gitignored 本地配置不存在时跳过（CI/clone 场景）
            continue
        raw = p.read_text(encoding="utf-8")
        _FP = "Jsm" + "art.868"   # fragmented literal: guard-only, never a live value
        assert _FP not in raw, f"{name} 仍有历史明文密码指纹（应已 enc:v1:）"
        assert raw.count("enc:v1:") >= 2, f"{name} 密码未加密"
    assert (ROOT / "apifox_credential.txt").exists() is False, "凭证文件未隔离"


def test_kit_api_no_hardcoded_token():
    src = (ROOT / "kit" / "api.py").read_text(encoding="utf-8")
    _TOK_FP = "YTUy" + "NDc4"   # fragmented guard literal (never a live value)
    assert _TOK_FP not in src, "kit/api.py 仍硬编码 token（历史指纹断言，防回潮）"
    assert 'os.environ.get("YTLC_TOKEN"' in src


def test_kit_api_literal_is_revoked_legacy():
    """AUTH_LITERAL 仅作历史留档：不得被任何运行路径消费。"""
    src = (ROOT / "kit" / "api.py").read_text(encoding="utf-8")
    # 只允许出现一次（定义处），且函数体不引用它发送请求
    assert src.count("AUTH_LITERAL") <= 1
    assert "get_token()" in src and 'h["Authorization"] = get_token()' in src


def test_gitignore_covers_secrets_and_archive():
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for needle in (".secrets_quarantine/", "_archive_phase1/", "10.26.128.13_*.txt",
                   ".cptr/", "Default module.openapi.json"):
        assert needle in gi, f".gitignore 缺 {needle}"


# ================================================================ C. MCP 只读
def _payload(res):
    """Extract the JSON envelope from a CallToolResult (mcp 2.x)."""
    texts = [c.text for c in res.content if hasattr(c, "text")]
    return json.loads(" ".join(texts))


def test_openapi_lookup_live_call(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool("openapi_lookup",
                                           {"path": "queryMsisdnList"}))
    payload = _payload(res)
    assert payload["ok"] and payload["data"]["total"] >= 1
    op = payload["data"]["operations"][0]
    for field in ("auth_type", "preconditions", "related_tables", "access_mode"):
        assert field in op


def test_db_query_blocks_dml(mcp):
    import asyncio
    for bad in ("UPDATE cc2.config_item_param SET PARAM_VALUE='Y'",
                "DELETE FROM CRM.ACC_NBR", "SELECT 1; DROP TABLE x",
                "GRANT ALL ON cc TO hacker", "EXEC proc_x"):
        res = asyncio.run(mcp.server.call_tool("db_query", {"sql": bad}))
        payload = _payload(res)
        assert not payload["ok"], f"应拒绝: {bad}"


def test_db_query_blocks_disguised_select(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool("db_query", {
        "sql": "SELECT (INSERT_LOG()) FROM dual"}))
    payload = _payload(res)
    assert not payload["ok"]


def test_bss_api_read_rejects_write_paths(mcp):
    import asyncio
    for p in ("newConnection", "termination", "recharge", "setAutoReload",
              "changeMsisdn", "reserveMsisdn"):
        res = asyncio.run(mcp.server.call_tool("bss_api_read",
                                               {"path": p, "params": {}}))
        payload = _payload(res)
        assert not payload["ok"], f"写接口应拒绝: {p}"
        assert "写" in payload["error"] or "拒绝" in payload["error"]


def test_env_whitelist_rejects_unknown(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "bss_api_read", {"path": "queryOrderHis", "params": {},
                         "env": "PROD"}))
    payload = _payload(res)
    assert not payload["ok"] and "白名单" in payload["error"]


def test_tool_annotations(mcp):
    import asyncio
    tools = asyncio.run(mcp.server.list_tools())
    ann = {t.name: t.annotations for t in tools}
    for name in ("db_schema_discover", "db_query", "openapi_lookup",
                 "crm_auth", "bss_api_read"):
        assert ann[name].read_only_hint is True, name
    for name in ("config_toggle_evict", "stock_mirror_ops",
                 "baseline_restore"):
        assert ann[name].destructive_hint is True, name


# ================================================================ D. 写确认拦截
def test_config_toggle_preview_only(mcp, monkeypatch):
    """confirmed!=true 时不得触发任何 UPDATE / evictNode。"""
    import asyncio
    from mcp_server import server as m

    called = {"write": False, "evict": False}

    import common.db_helper as dh
    monkeypatch.setattr(m, "set_query_by_channel_id",
                        lambda v: called.__setitem__("write", True), raising=False)
    # monkeypatch 模块内符号（server.py 通过 from-import 绑定在函数体内,
    # 因此 patch common.db_helper 原函数）
    monkeypatch.setattr(dh, "set_query_by_channel_id",
                        lambda v: called.__setitem__("write", True))
    import common.cache_refresher as cr
    monkeypatch.setattr(cr, "evict_config_node",
                        lambda v: called.__setitem__("evict", True))

    res = asyncio.run(mcp.server.call_tool("config_toggle_evict",
                                           {"value": "Y"}))
    payload = _payload(res)
    assert payload["ok"] and payload["data"]["stage"] == "preview_only"
    assert payload["data"]["would_change"]["current"] in ("Y", "N")
    assert not called["write"] and not called["evict"], "预览模式不得落库"


def test_config_toggle_invalid_value(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool("config_toggle_evict",
                                           {"value": "YES", "confirmed": True}))
    payload = _payload(res)
    assert not payload["ok"] and "Y" in payload["error"]


def test_stock_release_requires_explicit_list(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool("stock_mirror_ops",
                                           {"action": "release_t",
                                            "confirmed": True}))
    payload = _payload(res)
    assert not payload["ok"] and "批量" in payload["error"]


def test_stock_release_limit(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "stock_mirror_ops",
        {"action": "release_t", "confirmed": True,
         "msisdns": [f"011{i:09d}" for i in range(60)]}))
    payload = _payload(res)
    assert not payload["ok"] and "上限" in payload["error"]


def test_baseline_restore_preview(mcp, monkeypatch):
    """未确认时不得发任何 HTTP 写请求。"""
    import asyncio
    from mcp_server import server as m

    sent = {"n": 0}

    class FakeApi:
        @staticmethod
        def send_request(*a, **k):
            sent["n"] += 1
            raise AssertionError("preview 模式不应发请求")

    monkeypatch.setattr(m, "_get_kit_api", lambda env: FakeApi)
    res = asyncio.run(mcp.server.call_tool(
        "baseline_restore",
        {"msisdn": "011480007902", "confirmed": False}))
    payload = _payload(res)
    assert payload["ok"] and payload["data"]["stage"] == "preview_only"
    assert sent["n"] == 0
    assert len(payload["data"]["would_run"]["steps"]) == 3


def test_baseline_restore_day_guard(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "baseline_restore", {"msisdn": "011480007902", "day": 29,
                             "confirmed": True}))
    payload = _payload(res)
    assert not payload["ok"] and "1-28" in payload["error"]


def test_audit_log_written_and_redacted(mcp):
    import asyncio
    from mcp_server import audit
    audit.record("unit_test", {"token": "A" * 40, "sql": "SELECT 1"},
                 {"ok": True, "data": {"x": 1}}, 1.0)
    lines = audit.log_path().read_text(encoding="utf-8").strip().splitlines()
    last = json.loads(lines[-1])
    assert last["tool"] == "unit_test"
    assert "A" * 40 not in json.dumps(last), "审计日志必须脱敏"


# ================================================================ E2. Phase 3 治理
def test_commercial_target_detection(mcp):
    """治理 #1: 10.25.x.x 识别逻辑（裸 host / URL / 误报防护）。"""
    f = mcp.is_commercial_target
    assert f("10.25.3.1") is True
    assert f("http://10.25.0.1:9097/x") is True
    assert f("10.25.255.255") is True
    assert f("10.26.128.14") is False          # TRUNK 不误判
    assert f("10.26.128.32") is False          # preprod DB 不误判
    assert f("10.256.1.1") is False            # 非法段不误判
    assert f("https://example.com") is False   # 域名不误判


def test_commercial_target_blocked_via_params(mcp):
    """治理 #1: 工具参数层命中 10.25.x.x 必须拒绝且不发起请求。"""
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "bss_api_read",
        {"path": "queryOrderHis",
         "params": {"msisdn": "http://10.25.3.1:9097/x"}, "env": "TRUNK",
         "timeout": 3}))
    payload = _payload(res)
    assert not payload["ok"]
    assert "10.25" in payload["error"] and "拦截" in payload["error"]


def test_env_whitelist_beta_removed(mcp):
    """治理 #1: BETA 已移出白名单（默认白名单=TRUNK,PREPROD）。"""
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "bss_api_read", {"path": "queryOrderHis", "params": {},
                         "env": "BETA"}))
    payload = _payload(res)
    assert not payload["ok"]
    assert "TRUNK" in payload["error"] and "PREPROD" in payload["error"]


def test_preprod_unconfigured_rejected(mcp):
    """治理 #1: PREPROD 未配地址 → 显式拒绝（不静默回退）。"""
    import asyncio
    from mcp_server import server as m
    if m.ENV_BASE_URLS.get("PREPROD"):
        pytest.skip("本机已配置 YTLC_PREPROD_BASE_URL")
    res = asyncio.run(mcp.server.call_tool(
        "bss_api_read", {"path": "queryOrderHis", "params": {},
                         "env": "PREPROD"}))
    payload = _payload(res)
    assert not payload["ok"] and "未配置地址" in payload["error"]


def test_default_env_is_trunk(mcp):
    """治理 #3: 默认环境兜底必须是 TRUNK（BETA 移出白名单后）。"""
    import inspect
    sig = inspect.signature(mcp.bss_api_read)
    assert sig.parameters["env"].default == "TRUNK"


def test_stdio_transport_fixed(mcp):
    """治理 #6: 固定 stdio——main() 不得再暴露 --http 分叉。"""
    src = (ROOT / "mcp_server" / "server.py").read_text(encoding="utf-8")
    assert "--http" not in src, "main() 仍暴露 --http（违反治理决策 #6）"
    assert 'transport="stdio"' in src


def test_audit_retention_rotation_and_age(mcp, monkeypatch, tmp_path):
    """治理 #6: 大小轮转 + 按龄清理 + 台账豁免。"""
    from mcp_server import audit

    monkeypatch.setattr(audit, "LOG_DIR", str(tmp_path))
    monkeypatch.setattr(audit, "LOG_PATH", str(tmp_path / "mcp_audit.jsonl"))
    monkeypatch.setattr(audit, "LEDGER_PATH", str(tmp_path / "stock_ledger.jsonl"))
    audit.configure(retention_days=7, max_mb=1, keep=3)

    # 1) 台账写入后不被 enforce_retention 清掉
    audit.ledger_append({"id": "t1", "op": "allocate", "msisdns": ["011"]})
    # 2) 构造过期审计文件（mtime 拨回 8 天前）
    import time as _t
    old = tmp_path / "mcp_audit.jsonl.2"
    old.write_text("{}\n", encoding="utf-8")
    stale = _t.time() - 8 * 86400
    os.utime(old, (stale, stale))
    fresh = tmp_path / "mcp_audit.jsonl.1"
    fresh.write_text("{}\n", encoding="utf-8")

    removed = audit.enforce_retention()
    assert "mcp_audit.jsonl.2" in removed, "过期轮转件应被清理"
    assert fresh.exists(), "未过期轮转件应保留"
    assert (tmp_path / "stock_ledger.jsonl").exists(), "台账必须豁免清理"
    audit.configure(retention_days=30, max_mb=50)   # 还原默认


def test_autoconfirm_gate(mcp, monkeypatch):
    """治理 #2: 免确认仅低风险 + env 显式开启；baseline_restore 永不豁免。"""
    from mcp_server import config
    assert config.autoconfirm_allowed("config_toggle_evict") is False
    monkeypatch.setenv("YTLC_AUTOCONFIRM_LOW_RISK", "1")
    assert config.autoconfirm_allowed("config_toggle_evict") is True
    assert config.autoconfirm_allowed("baseline_restore") is False
    assert config.autoconfirm_allowed("stock_mirror_ops") is False


def test_phase3_governance_docs_exist():
    for rel in ("PHASE3_GOVERNANCE_DECISIONS.md",
                "kb/rules/phase3_governance.md"):
        assert (ROOT / rel).exists(), f"缺治理产物 {rel}"


# ================================================================ E. 产物存在性
def test_phase2_artifacts_exist():
    for rel in ("_archive_phase1/MANIFEST.md",
                ".secrets_quarantine/QUARANTINE_MANIFEST.md",
                "kb/search.py", "kb/rules/conflict_register.md",
                "kb/apis/index.json", "mcp_server/server.py",
                "env.example", ".gitignore"):
        assert (ROOT / rel).exists(), f"缺产物 {rel}"


def test_archive_manifest_counts():
    man = (ROOT / "_archive_phase1" / "MANIFEST.md").read_text(encoding="utf-8")
    assert "68" in man, "MANIFEST 应记录 68 个归档文件"


# ================================================================ live 冒烟
# 需内网+凭据: MCP_LIVE=1 时才执行（CI/离线环境自动跳过）
LIVE = pytest.mark.skipif(
    os.environ.get("MCP_LIVE") != "1", reason="set MCP_LIVE=1 for live smoke")


@LIVE
def test_live_db_query(mcp):
    import asyncio
    res = asyncio.run(mcp.server.call_tool(
        "db_query", {"sql": "SELECT 1 AS ONE FROM DUAL"}))
    payload = _payload(res)
    assert payload["ok"] and payload["data"]["rows"] == [[1]]


@LIVE
def test_live_crm_auth(mcp):
    """环境自适应: 有 CRM_* 凭据→验证真 token（掩码回显）；
    无凭据（治理 #3: 凭据仅 env，不入盘）→验证优雅报错而非崩溃。"""
    import asyncio
    res = asyncio.run(mcp.server.call_tool("crm_auth", {"action": "get_token"}))
    payload = _payload(res)
    if os.environ.get("CRM_BASE_URL"):
        assert payload["ok"] and \
            payload["data"]["token_masked"].startswith("***")
    else:
        assert not payload["ok"] and "CRM_BASE_URL" in payload["error"]
