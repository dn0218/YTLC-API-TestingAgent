# -*- coding: utf-8 -*-
"""C3 · 网关安全重启器 (LEDGER-C3-CREDENTIALS-CENTRAL, 幂等键 C3.security.v1)。

职责: 让 `.mcp_proxy.env` (含多人化审计参数 + env 桥凭据) 真正进入运行进程。
  1. 只杀 mcp-proxy 自己的进程树 (按 marker.pid + 8081 监听者双口径校验,
     命令行必须含 mcp-proxy/8081 特征, 绝不匹配 8000 (cptr) / 8010 (mcpo));
  2. 端口释放等待;
  3. 复用 C2 幂等启动器 `_tools/mcp_proxy_start.py` 重拉 (env 只补缺键);
  4. 健康验证 /healthz 204。

幂等: 若网关已健康且 env 无未生效变更 → 仍执行重启 (使 env 生效是本脚本
唯一目的); 重跑无害 (重启是幂等动作, 不产生重复进程/规则/token)。

红线: 8000/8010 绝禁触碰; 不动防火墙; 不改 env 值 (那是 c3_env_centralize.py 的域)。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARKER = os.path.join(ROOT, "_tools", "mcp_proxy_runtime.marker.json")
STARTER = os.path.join(ROOT, "_tools", "mcp_proxy_start.py")
PORT = 8081
LOG = os.path.join(ROOT, "_tools", "c3_gateway_restart.log")


def _log(msg):
    line = f"[{time.strftime('%Y-%m-%dT%H:%M:%S')}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except OSError:
        pass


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


def _listener_pid():
    r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
    for ln in (r.stdout or "").splitlines():
        parts = ln.split()
        if "LISTENING" not in parts or len(parts) < 5:
            continue
        if parts[1] == f"127.0.0.1:{PORT}":
            try:
                return int(parts[parts.index("LISTENING") + 1])
            except (ValueError, IndexError):
                return None
    return None


def _cmdline(pid):
    r = subprocess.run(
        ["powershell", "-NoProfile", "-Command",
         f"(Get-CimInstance Win32_Process -Filter \"ProcessId={pid}\").CommandLine"],
        capture_output=True, text=True, timeout=30)
    return (r.stdout or "").strip()


def _healthz(key):
    req = urllib.request.Request(f"http://127.0.0.1:{PORT}/healthz")
    req.add_header("Authorization", f"Bearer {key}")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status in (200, 204)
    except Exception:
        return False


def kill_own_tree():
    """只杀 mcp-proxy 进程树: PID 来自 marker+netstat 双口径, 且命令行必须
    含 'mcp-proxy' 特征 —— 双保险, 绝不误杀 8000/8010。"""
    victims = []
    # 口径1: marker pid
    marker_pid = None
    if os.path.exists(MARKER):
        try:
            marker_pid = json.load(open(MARKER, encoding="utf-8")).get("pid")
        except Exception:
            pass
    # 口径2: netstat 监听者
    listener = _listener_pid()
    for pid in {marker_pid, listener}:
        if not pid:
            continue
        cl = _cmdline(pid)
        if "mcp-proxy" in cl:
            victims.append((pid, cl[:90]))
        else:
            _log(f"  guard: pid={pid} cmdline 不含 mcp-proxy 特征 → 不杀 "
                 f"({cl[:60] or 'no-cmdline'})")
    for pid, cl in victims:
        r = subprocess.run(["taskkill", "/PID", str(pid), "/F", "/T"],
                           capture_output=True, text=True, timeout=30)
        _log(f"  killed pid={pid} rc={r.returncode} :: {cl}")
    return len(victims)


def wait_port_free(timeout=20):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if _listener_pid() is None:
            return True
        time.sleep(1)
    return False


def main():
    _log("== C3 网关安全重启 (使 env 生效) ==")
    env = _read_env_file(os.path.join(ROOT, ".mcp_proxy.env"))
    key = env.get("MCP_PROXY_AUTH_TOKEN", "")

    before = _healthz(key)
    _log(f"gateway before: healthy={before}")

    n = kill_own_tree()
    _log(f"killed {n} own process(es)")
    if n == 0 and before:
        _log("无 mcp-proxy 进程但端口健康? 保守处理: 仍走启动器 (其有 SKIP 语义)")
    if not wait_port_free():
        # 端口仍被占: 启动器自身有外部占用者中止逻辑, 交由它判断
        _log("WARN: 8081 端口未释放, 交给启动器判定 (外部占用者 → 中止不抢占)")

    r = subprocess.run([sys.executable, "-X", "utf8", STARTER],
                       capture_output=True, text=True, timeout=180, cwd=ROOT)
    _log(f"starter rc={r.returncode}")
    for ln in (r.stdout or "").splitlines():
        _log(f"  | {ln}")

    ok = _healthz(key)
    _log(f"gateway after: healthy={ok}")
    _log(f"== C3 重启完成 {'OK' if ok else 'FAILED'} ==")
    return 0 if ok else 5


if __name__ == "__main__":
    sys.exit(main())
