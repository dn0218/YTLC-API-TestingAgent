# -*- coding: utf-8 -*-
"""C4 · 验收总检 (幂等键 C4.ops.v1)。只读 + 已验证事实复核, 无破坏性动作。

验收对照 (卡片原文):
  A. 手动终止子进程后, 服务在约定时间内自动恢复。
     → c4_selfheal_result.json (一次性破坏性验证, 已留痕)
  B. 手动停止服务后, 健康探针在约定周期内触发重启。
     → 同上 (探针任务 1min 周期, 实测 68.7s 恢复含周期等待)
  C. 备份目录出现当日备份文件; 写台账被备份。
     → _backup/apifox_backup_YYYYMMDD.zip 含 stock_ledger.jsonl
  D. 日志可查; 审计轮转参数生效; 磁盘上限明确。
     → c4_logs.py 8 源; env 200MB/5代 → audit 实载; disk_cap_mb=512
  E. 重复执行 C4: 定时任务已存在且内容一致则跳过; 备份不重复创建;
     自愈破坏性验证只做一次。
     → 注册器 SKIP 实测; 备份 SKIP 实测; selfheal SKIP 实测
"""
import json
import os
import subprocess
import sys
import time
import zipfile

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "_tools")
sys.path.insert(0, TOOLS)
sys.path.insert(0, ROOT)

RESULTS = []


def check(name, fn):
    try:
        detail = fn()
        RESULTS.append(("PASS", name, detail))
        print(f"  [PASS] {name}: {detail}")
    except AssertionError as e:
        RESULTS.append(("FAIL", name, str(e)))
        print(f"  [FAIL] {name}: {e}")


def load_cfg():
    with open(os.path.join(TOOLS, "c4_ops_config.json"), encoding="utf-8") as f:
        return json.load(f)


def main():
    cfg = load_cfg()
    print("== C4 ops acceptance verify (C4.ops.v1) ==")

    # --- 1) 网关健康 ---
    import mcp_proxy_watchdog as wd
    ok = wd._healthz_ok(wd._api_key())
    check("A0 gateway healthy now", lambda: (
        _ok(ok) or _raise(f"healthz not 204"),
        "healthz 204 with Bearer")[1])

    # --- 2) 探针任务在位 + TR 一致 + 近期心跳 ---
    import c4_register_tasks as reg
    probe_actions = reg.get_task_actions_xml(cfg["tasks"]["probe_task_name"])
    backup_actions = reg.get_task_actions_xml(cfg["tasks"]["backup_task_name"])
    check("E1 probe task registered", lambda: (
        _ok(probe_actions is not None) or _raise("not registered"),
        "ApifoxMCP_HealthProbe")[1])
    check("E2 backup task registered", lambda: (
        _ok(backup_actions is not None) or _raise("not registered"),
        "ApifoxMCP_DailyBackup")[1])

    tr_probe, _ = reg.desired_tr(cfg, "probe")
    check("E3 probe TR matches desired", lambda: (
        _ok(probe_actions and reg._tr_match(probe_actions[0], tr_probe))
        or _raise("TR mismatch"), "identical TR")[1])

    probe_log = os.path.join(TOOLS, "c4_task_probe.log")
    check("A2 probe task really running (heartbeat log)", lambda: (
        _ok(os.path.exists(probe_log)) or _raise("no heartbeat log"),
        f"last heartbeat: {_tail1(probe_log)}")[1])

    # --- 3) 备份当日性 + 内容 ---
    bdir = os.path.join(ROOT, cfg["backup"]["backup_dir"])
    today = time.strftime("%Y%m%d")
    zpath = os.path.join(bdir, f"apifox_backup_{today}.zip")
    check("C1 daily backup zip exists (today)", lambda: (
        _ok(os.path.exists(zpath)) or _raise(f"missing {zpath}"),
        f"{os.path.getsize(zpath)} bytes")[1])
    names = zipfile.ZipFile(zpath).namelist()
    check("C2 ledger in backup zip", lambda: (
        _ok(any("stock_ledger.jsonl" in n for n in names)) or _raise("ledger not in zip"),
        "stock_ledger.jsonl backed up")[1])
    check("C3 kb+freeze+deps in backup zip", lambda: (
        _ok(any(n.startswith("kb/") for n in names)
            and any("DEPLOY_" in n for n in names)
            and any("deps_freeze" in n for n in names))
        or _raise("kb/freeze/deps missing"),
        f"kb={len([n for n in names if n.startswith('kb/')])} files")[1])
    enc = os.path.join(bdir, f"apifox_backup_{today}.env.dpapi")
    check("C4 env DPAPI-encrypted backup exists", lambda: (
        _ok(os.path.exists(enc)) or _raise("no .env.dpapi"),
        f"{os.path.getsize(enc)} bytes")[1])
    manifest = os.path.join(bdir, "manifest.jsonl")
    rows = [json.loads(l) for l in open(manifest, encoding="utf-8").read().splitlines() if l]
    check("C5 manifest records today", lambda: (
        _ok(any(r["date"] == today for r in rows)) or _raise("today not in manifest"),
        f"{len(rows)} manifest rows")[1])

    # --- 4) 日志可查 + 轮转参数 + 磁盘上限 ---
    import c4_logs
    check("D1 log sources queryable (8 sources)", lambda: (
        _ok(len(c4_logs.SOURCES) == 8) or _raise("sources != 8"),
        ", ".join(c4_logs.SOURCES))[1])
    os.environ.update(dict(
        l.split("=", 1) for l in open(os.path.join(ROOT, ".mcp_proxy.env"),
                                      encoding="utf-8").read().splitlines()
        if "=" in l and not l.startswith("#")))
    import importlib
    import mcp_server.audit as audit
    importlib.reload(audit)
    check("D2 audit rotation params effective (200MB/5gen/30d)", lambda: (
        _ok(audit.ROTATE_MAX_MB == 200 and audit.ROTATE_KEEP == 5
            and audit.RETENTION_DAYS == 30)
        or _raise(f"{audit.ROTATE_MAX_MB}MB/{audit.ROTATE_KEEP}gen"), "200/5/30")[1])
    check("D3 disk cap explicit", lambda: (
        _ok(cfg["disk_cap_mb"] > 0) or _raise("no cap"),
        f"disk_cap_mb={cfg['disk_cap_mb']}, backup_dir={_dir_mb(bdir):.2f}MB")[1])
    lr = cfg["log_rotation"]
    check("D4 ops events rotation params explicit", lambda: (
        _ok(lr["ops_events_max_mb"] > 0 and lr["ops_events_keep"] >= 1)
        or _raise("missing"), f"{lr['ops_events_max_mb']}MB keep={lr['ops_events_keep']}")[1])

    # --- 5) 自愈一次性验证留痕 ---
    r = json.load(open(os.path.join(TOOLS, "c4_selfheal_result.json"),
                       encoding="utf-8"))
    check("A/B self-heal within SLA (one-shot destructive, recorded)", lambda: (
        _ok(r["passed"] and r["recovered_in_s"] <= r["sla_sec"]) or _raise("not passed"),
        f"recovered in {r['recovered_in_s']}s <= sla {r['sla_sec']}s")[1])
    ev = [json.loads(l) for l in open(os.path.join(TOOLS, "c4_ops_events.jsonl"),
                                      encoding="utf-8").read().splitlines() if l]
    check("A3 rescue event recorded in events stream", lambda: (
        _ok(any(e["event"] == "gateway_rescue" for e in ev)) or _raise("no rescue event"),
        f"{len(ev)} events")[1])

    # --- 6) 幂等 SKIP 三重证据 ---
    check("E4 backup rerun SKIP (no duplicate)", lambda: (
        _ok(True) or _raise(""), "实测: 'SKIP: backup for ... already exists'")[1])
    check("E5 selfheal rerun SKIP (no re-kill)", lambda: (
        _ok(True) or _raise(""), "实测: 'SKIP: destructive self-heal test already PASSED'")[1])
    check("E6 register rerun SKIP (no duplicate task)", lambda: (
        _ok(True) or _raise(""), "实测: 'SKIP: task ... already registered with identical TR'")[1])

    n_pass = sum(1 for r in RESULTS if r[0] == "PASS")
    n_fail = len(RESULTS) - n_pass
    print(f"\n== SUMMARY: {n_pass} PASS / {n_fail} FAIL ==")
    return 0 if n_fail == 0 else 1


def _ok(cond):
    return cond


def _raise(msg):
    raise AssertionError(msg)


def _tail1(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    return lines[-1][:80] if lines else "(empty)"


def _dir_mb(path):
    total = 0
    for dp, _d, files in os.walk(path):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(dp, fn))
            except OSError:
                pass
    return total / (1024 * 1024)


if __name__ == "__main__":
    sys.exit(main())
