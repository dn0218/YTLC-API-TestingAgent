# -*- coding: utf-8 -*-
"""C4 · 健康探针 + 即刻自愈 (幂等键 C4.ops.v1)。

形态: schtasks 每分钟调 `python -X utf8 _tools\\c4_probe.py --once`
     (任务注册器: _tools/c4_register_tasks.py; 参数: _tools/c4_ops_config.json)

职责 (单一, 最小权限):
  1) /healthz 带 Bearer 探活 (127.0.0.1:8081, 复用 C2 启动器同口径);
  2) 不健康 → 立即 respawn (复用 mcp_proxy_watchdog.run_once,
     即 C2 已实测 6.3s 恢复的幂等启动器路径) + 记录 gateway_rescue 事件;
  3) 事件写 _tools/c4_ops_events.jsonl (结构化 JSONL, 带轮转);
  4) --check-quiet: 供告警自动化消费, 只退出码 (0=健康, 3=不健康,
     5=不健康且救援失败), stdout 单行 JSON 概要。

红线 (与 C2 一致):
  - 绝不触碰 127.0.0.1:8000 (cptr 后端) / 8010 (mcpo);
  - 只按 8081 端口与 marker 定位 mcp-proxy 自家进程;
  - 探活失败重拉走 mcp_proxy_start.py 幂等启动器 (健康即 SKIP, 不杀不重建)。
"""
import json
import os
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "_tools")
CONFIG_PATH = os.path.join(TOOLS, "c4_ops_config.json")

sys.path.insert(0, TOOLS)


def load_cfg():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def events_file(cfg):
    return os.path.join(ROOT, cfg["log_rotation"]["ops_events_file"])


def _rotate_events(cfg):
    """ops 事件文件轮转: >max_mb 时 shift .1/.2..keep (仿 audit.py 口径)。"""
    path = events_file(cfg)
    try:
        if os.path.getsize(path) <= cfg["log_rotation"]["ops_events_max_mb"] * 1024 * 1024:
            return
    except OSError:
        return
    keep = cfg["log_rotation"]["ops_events_keep"]
    for gen in range(keep - 1, 0, -1):
        src, dst = f"{path}.{gen}", f"{path}.{gen + 1}"
        if os.path.exists(src):
            os.replace(src, dst)
    if os.path.exists(path):
        os.replace(path, f"{path}.1")


def record_event(cfg, etype, detail, **extra):
    """写一条 ops 事件 (JSONL)。含 8010(mcpo) 共存状态供排障。"""
    ev = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "event": etype,
        "detail": detail,
        "mcpo_8010": _port_state(8010),
        **extra,
    }
    path = events_file(cfg)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    _rotate_events(cfg)
    return ev


def _port_state(port):
    import subprocess
    r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
    for ln in (r.stdout or "").splitlines():
        parts = ln.split()
        if "LISTENING" in parts and len(parts) >= 5 and parts[1].endswith(f":{port}"):
            return f"listening(pid={parts[parts.index('LISTENING') + 1]})"
    return "down"


def probe_health(cfg):
    """复用 C2 watchdog 的健康口径 (/healthz + Bearer)。"""
    import mcp_proxy_watchdog as wd
    return wd._healthz_ok(wd._api_key())


def run_once(verbose=True):
    """探针主路径: 探活 → (不健康)即刻 respawn → 复验 → 事件记录。"""
    cfg = load_cfg()
    t0 = time.time()
    if probe_health(cfg):
        return 0, {"status": "healthy"}
    if verbose:
        print("probe: gateway UNHEALTHY -> immediate respawn (rescue_sla="
              f"{cfg['probe']['rescue_sla_sec']}s)")
    import mcp_proxy_watchdog as wd
    wd.run_once()          # respawn + 复验 (C2 实测 6.3s 恢复路径)
    took = round(time.time() - t0, 1)
    ok_now = probe_health(cfg)
    record_event(cfg,
                 "gateway_rescue" if ok_now else "gateway_unhealthy",
                 f"respawn took {took}s, healthy={ok_now}",
                 rescue_sla_sec=cfg["probe"]["rescue_sla_sec"],
                 took_s=took)
    return (0 if ok_now else 5), {"status": "rescued" if ok_now else "rescue_failed",
                                  "took_s": took}


def check_quiet():
    """告警消费口: 只退出码 + 单行 JSON。"""
    cfg = load_cfg()
    ok = probe_health(cfg)
    print(json.dumps({"probe": "ok" if ok else "FAIL",
                      "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}, ensure_ascii=False))
    return 0 if ok else 3


def main():
    if "--check-quiet" in sys.argv:
        sys.exit(check_quiet())
    rc, summary = run_once()
    if "--once" in sys.argv:
        print(json.dumps(summary, ensure_ascii=False))
        sys.exit(rc)
    print(f"probe done: {summary}")


if __name__ == "__main__":
    main()
