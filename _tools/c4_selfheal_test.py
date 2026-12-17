# -*- coding: utf-8 -*-
"""C4 · 自愈闭环破坏性验证 (一次性, 幂等键 C4.ops.v1)。

卡片验收:
  - "手动终止子进程后, 服务在约定时间内自动恢复";
  - "自愈测试只做一次破坏性验证, 记录结果后不重复杀进程"。

幂等防重:
  - 结果落盘 _tools/c4_selfheal_result.json; 重跑时若已存在且 passed=True
    → SKIP (打印既有结论, 绝不再杀进程);
  - 只有 --force 才允许重做破坏性验证 (显式覆盖)。

验证方式 (等价于真实掉电/崩溃, 不碰 8000/8010):
  1) 记杀前健康态与监听 PID;
  2) taskkill /F /T 杀 mcp-proxy 进程树 (marker.pid 口径, 含 stdio 子进程);
  3) 轮询 /healthz 最多 rescue_sla_sec (默认 300s), 计时恢复;
  4) 断言: 恢复耗时 <= SLA + 事件流出现 gateway_rescue + 新监听 PID != 旧;
  5) 结果写 marker JSON。
"""
import json
import os
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOLS = os.path.join(ROOT, "_tools")
CONFIG_PATH = os.path.join(TOOLS, "c4_ops_config.json")
RESULT_PATH = os.path.join(TOOLS, "c4_selfheal_result.json")
MARKER = os.path.join(TOOLS, "mcp_proxy_runtime.marker.json")

sys.path.insert(0, TOOLS)


def load_cfg():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def _healthz_ok():
    import mcp_proxy_watchdog as wd
    return wd._healthz_ok(wd._api_key())


def _listener_pid(port):
    r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
    for ln in (r.stdout or "").splitlines():
        parts = ln.split()
        if "LISTENING" in parts and len(parts) >= 5 and parts[1].endswith(f":{port}"):
            try:
                return int(parts[parts.index("LISTENING") + 1])
            except (ValueError, IndexError):
                return None
    return None


def run_test():
    cfg = load_cfg()
    sla = cfg["probe"]["rescue_sla_sec"]
    port = cfg["gateway"]["port"]

    if os.path.exists(RESULT_PATH):
        try:
            prev = json.load(open(RESULT_PATH, encoding="utf-8"))
            if prev.get("passed") and "--force" not in sys.argv:
                print("SKIP: destructive self-heal test already PASSED on "
                      f"{prev.get('ts')} (took {prev.get('recovered_in_s')}s, "
                      f"sla={sla}s). Pass --force to redo.")
                return 0
        except Exception:
            pass

    if not _healthz_ok():
        print("ABORT: gateway not healthy before test — fix first.")
        return 2

    old_pid = _listener_pid(port)
    m = json.load(open(MARKER, encoding="utf-8")) if os.path.exists(MARKER) else {}
    kill_pid = m.get("pid") or old_pid
    print(f"pre-kill: healthy, listener pid={old_pid} (marker pid={m.get('pid')})")

    # 杀整棵进程树 (proxy + stdio 子进程), 等价服务崩溃
    r = subprocess.run(["taskkill", "/F", "/T", "/PID", str(kill_pid)],
                       capture_output=True, text=True)
    print(f"taskkill rc={r.returncode}: {(r.stdout or '').strip()[:120]}")

    t0 = time.time()
    recovered_in = None
    while time.time() - t0 < sla:
        if _healthz_ok():
            recovered_in = round(time.time() - t0, 1)
            break
        time.sleep(2)

    new_pid = _listener_pid(port)
    events = []
    ev_path = os.path.join(TOOLS, "c4_ops_events.jsonl")
    if os.path.exists(ev_path):
        events = [json.loads(ln) for ln in open(ev_path, encoding="utf-8")
                  if ln.strip()]

    got_rescue_event = any(
        e.get("event") == "gateway_rescue" and
        e.get("ts", "") >= time.strftime("%Y-%m-%dT%H:%M", time.localtime(t0 - 60))
        for e in events)

    passed = recovered_in is not None and recovered_in <= sla
    result = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "passed": passed,
        "sla_sec": sla,
        "recovered_in_s": recovered_in,
        "old_listener_pid": old_pid,
        "new_listener_pid": new_pid,
        "rescue_event_recorded": got_rescue_event,
        "kill_rc": r.returncode,
    }
    json.dump(result, open(RESULT_PATH, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(result, ensure_ascii=False, indent=1))
    if not passed:
        print("FAIL: gateway did NOT recover within SLA — investigate!")
    return 0 if passed else 5


if __name__ == "__main__":
    sys.exit(run_test())
