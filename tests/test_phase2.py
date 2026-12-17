# -*- coding: utf-8 -*-
"""Phase 2 自检套件（离线优先，不依赖内网/DB 即可跑通主体）。

覆盖:
  A. 知识库检索（引用、过滤、幽灵路径改写、片段去重）
  A2. MCP kb_search Tool（C1 LEDGER-C1-KB-SEARCH-TOOL: 引用格式/过滤/去重改写/缓存复用/注册注解）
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
# NOTE (C1 幂等注记): A2 组为 LEDGER-C1-KB-SEARCH-TOOL 交付测试（幂等键
# C1.kb_search.v1）。重复执行 C1 时若本组存在且全绿, 不再追加同名用例。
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


# ====================================================== A2. MCP kb_search Tool
# C1 (LEDGER-C1-KB-SEARCH-TOOL / 幂等键 C1.kb_search.v1) 交付测试:
# 第 9 个只读 Tool, 复用 kb/search.py 原函数, 带进程内索引缓存。
def _kb(mcp, **kw):
    import asyncio
    res = asyncio.run(mcp.server.call_tool("kb_search", kw))
    return _payload(res)


def test_kb_search_tool_registered_readonly(mcp):
    """C1: 工具已注册且只读注解正确（第 9 个 Tool, 不动既有 8 个）。"""
    import asyncio
    tools = asyncio.run(mcp.server.list_tools())
    names = {t.name for t in tools}
    assert "kb_search" in names, "kb_search 未注册"
    ann = {t.name: t.annotations for t in tools}
    assert ann["kb_search"].read_only_hint is True
    assert ann["kb_search"].destructive_hint is not True   # None=未标记(与既有只读组一致)
    # 既有 8 工具原样在册
    assert {"db_schema_discover", "db_query", "openapi_lookup", "crm_auth",
            "bss_api_read", "config_toggle_evict", "stock_mirror_ops",
            "baseline_restore"} <= names


def test_kb_search_tool_citation_format(mcp):
    """C1 断言类 1 — 引用格式: source 必须是 文件#L起-止, 冲突裁决可检得。"""
    pl = _kb(mcp, query="dealerBranchCode 冲突 废止", top=3)
    assert pl["ok"], pl.get("error")
    assert pl["data"]["hits"] >= 1, "检索应命中"
    top = pl["data"]["results"][0]
    assert "conflict_register" in top["source"], f"裁决文件应排第一: {top['source']}"
    import re as _re
    assert _re.search(r"#L\d+-\d+$", top["source"]), \
        f"引用必须带行号区间: {top['source']}"
    assert top["snippet"], "片段非空"


def test_kb_search_tool_domain_schema_filter(mcp):
    """C1 断言类 2 — 过滤: domain/schema 生效, 未知 domain 显式零命中。"""
    # domain+schema 组合应有命中（全命中面收敛到 db-schema 层）
    pl = _kb(mcp, query="ACC_NBR", domain="db-schema", schema="CRM", top=5)
    assert pl["ok"] and pl["data"]["hits"] >= 1, "db-schema/CRM 过滤应有命中"
    for r in pl["data"]["results"]:
        assert r["meta"].get("domain") == "db-schema" or \
            "schema" in r["source"], r["source"]
    # 对照: 过滤使命中面收窄（无过滤命中更多）
    pl_all = _kb(mcp, query="ACC_NBR", top=20)
    assert pl_all["data"]["hits"] > pl["data"]["hits"]
    # 未知 domain → 零命中（过滤真实生效而非被忽略）
    pl_none = _kb(mcp, query="ACC_NBR", domain="no-such-domain", top=5)
    assert pl_none["ok"] and pl_none["data"]["hits"] == 0, "未知 domain 应零命中"


def test_kb_search_tool_dedupe_and_ghost_rewrite(mcp):
    """C1 断言类 3 — 去重 + 幽灵路径改写:
    1) 8 份 kb/apis/*.md 有一段逐字相同的 Authorization 参数表 →
       命中片段唯一(去重), sources 各文件最多出现一次;
    2) 幽灵路径查询的输出片段中 v27_retest_7193 必须被改写为 Test_7193。"""
    # 1) 同内容去重: 该重复片段可由 Authorization 关键词直接命中
    pl = _kb(mcp, query="Authorization header required 参数表", top=20)
    assert pl["ok"]
    hits = pl["data"]["results"]
    assert hits, "Authorization 通用参数表应可命中"
    bodies = [r["snippet"] for r in hits]
    norm = [" ".join(b.split()) for b in bodies]
    assert len(norm) == len(set(norm)), "同内容片段未去重(出现重复 snippet)"

    # 2) 幽灵路径改写: 命中语料提及该裁决的片段, 输出不得残留幽灵字面量
    plg = _kb(mcp, query="幽灵路径 v27_retest_7193 evidence", top=5)
    assert plg["ok"] and plg["data"]["hits"] >= 1, "幽灵路径裁决块应可命中"
    blob = json.dumps(plg["data"]["results"], ensure_ascii=False)
    assert "v27_retest_7193" not in blob, "输出残留幽灵路径(应改写为 Test_7193)"
    assert "Test_7193" in blob, "改写后的 Test_7193 未出现"


def test_kb_search_tool_index_cache_reuse(mcp, monkeypatch):
    """C1: 进程内缓存生效 —— 第二次调用不再重建索引(load_corpus 只跑一次)。"""
    import kb.search as kbs
    calls = {"n": 0}
    real = kbs.load_corpus

    def counting():
        calls["n"] += 1
        return real()

    monkeypatch.setattr(kbs, "load_corpus", counting)
    mcp._KB_INDEX_CACHE = None          # 复位缓存(不覆盖已有工具定义)
    try:
        pl1 = _kb(mcp, query="ACC_NBR", top=3)
        assert pl1["ok"]
        assert calls["n"] == 1, "首次调用应建索引"
        pl2 = _kb(mcp, query="queryMsisdnList", top=3)
        assert pl2["ok"]
        assert calls["n"] == 1, f"第二次调用应复用缓存(重建了 {calls['n'] - 1} 次)"
    finally:
        monkeypatch.setattr(kbs, "load_corpus", real)
        mcp._KB_INDEX_CACHE = None      # 还原现场, 不留注入痕迹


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
                 "crm_auth", "bss_api_read", "kb_search"):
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
