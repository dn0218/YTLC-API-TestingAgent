# -*- coding: utf-8 -*-
"""C2 · 网关自愈 watchdog (蓝本 §3.2 systemd Restart=always 的 Windows 对应物)。

职责 (单一, 最小权限):
  - 每 30s 探活一次: /healthz 带 Bearer -> 204 视为健康;
  - 连续 3 次失败 -> 重拉网关 (复用 mcp_proxy_start.py 幂等启动器);
  - 全程只碰 mcp-proxy 自己的进程 (按 marker.pid + 端口 8081 定位),
    绝不触碰 8000 (cptr) / 8010 (mcpo)。

部署形态:
  a) 手动/交互: python -X utf8 _tools/mcp_proxy_watchdog.py --loop
  b) schtasks 常驻: 每 5 分钟 schtasks /RU SYSTEM 计划任务调
     "python -X utf8 _tools/mcp_proxy_watchdog.py --once"
     (注册需管理员, 属系统级管理动作 -> 缓行待用户批准, 本脚本先支持两种模式)
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
import urllib.error

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKER = os.path.join(ROOT, "_tools", "mcp_proxy_runtime.marker.json")
LOG = os.path.join(ROOT, "_tools", "mcp_proxy_watchdog.log")
INTERVAL = 30
MAX_FAILS = 3


def _read_env_file(path):
    out = {}
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v
    return out


def _api_key():
    env = _read_env_file(os.path.join(ROOT, ".mcp_proxy.env"))
    if env.get("MCP_PROXY_AUTH_TOKEN"):
        return env["MCP_PROXY_AUTH_TOKEN"]
    return _read_env_file(os.path.join(ROOT, ".mcpo.env")).get("MCPO_API_KEY", "")


def _healthz_ok(api_key, timeout=5):
    req = urllib.request.Request("http://127.0.0.1:8081/healthz")
    req.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status in (200, 204)
    except Exception:
        return False


def _wlog(msg):
    line = f"[{time.strftime('%Y-%m-%dT%H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


def run_once():
    """单次探活; 不健康则重拉。返回 0=健康(或已修复), 非 0=异常。"""
    key = _api_key()
    if _healthz_ok(key):
        return 0
    _wlog("healthz FAILED -> respawn via mcp_proxy_start.py")
    r = subprocess.run(
        [sys.executable, "-X", "utf8",
         os.path.join(ROOT, "_tools", "mcp_proxy_start.py")],
        capture_output=True, text=True, timeout=180, cwd=ROOT)
    _wlog(f"respawn rc={r.returncode} :: "
          f"{(r.stdout or '')[-400:].replace(chr(10), ' | ')}")
    return 0 if _healthz_ok(key) else 5


def main():
    if "--once" in sys.argv:
        sys.exit(run_once())
    _wlog("watchdog loop start (30s interval, 3-fail respawn)")
    fails = 0
    while True:
        try:
            if _healthz_ok(_api_key()):
                fails = 0
            else:
                fails += 1
                _wlog(f"probe fail x{fails}")
                if fails >= MAX_FAILS:
                    run_once()
                    fails = 0
        except Exception as e:
            _wlog(f"loop error: {type(e).__name__}: {e}")
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
