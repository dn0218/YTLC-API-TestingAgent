# -*- coding: utf-8 -*-
"""C2 · 幂等启动器: mcp-proxy 网关常驻 (Trae 兼容 Streamable HTTP)。

蓝本: docs/DEPLOY_TRAE_TEAM.md §3.2 Windows 备选路径 (仿 _tools/mcpo_start.py)。
治理 #6: 服务端形态唯一 stdio; HTTP 一律外层网关 (mcpo:8010 与 mcp-proxy:8081 并存)。

端点 (mcp-proxy 0.15.2):
  GET  /healthz   -> 204 (需带 Bearer; 不带即拒绝 = 鉴权生效的组成部分)
  POST /mcp       -> Streamable HTTP (Trae HTTP 型)
  GET  /sse       -> SSE (老客户端兜底)

幂等防重 (幂等键 C2.mcp_proxy.v1):
  - 端口被占时先探测是否"已是健康的本网关": /healthz+key 204 → SKIP 不杀不重建;
  - env 文件只补缺失键 (既有值一律保留, token 不轮换);
  - 凭据从 .mcpo.env (既有) 与 .secrets_quarantine/env_extract.json 只读回灌,
    绝不写新凭据落盘、绝不在命令行出现 token (--auth-bearer-token 禁用, 走 env)。

安全红线:
  - 绝不触碰 127.0.0.1:8000 (cptr 后端);
  - 绑定 127.0.0.1 (防火墙对 python 入站默认拒绝, 不新增放行规则);
  --allowed-host 校验 Host 头防注入。
"""
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
import urllib.error

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PORT = 8081
HOST = "127.0.0.1"
ENV_PATH = os.path.join(ROOT, ".mcp_proxy.env")     # gitignored (*.env)
MCP_ENV_PATH = os.path.join(ROOT, ".mcpo.env")      # 既有凭据源 (gitignored)
SECRETS = os.path.join(ROOT, ".secrets_quarantine", "env_extract.json")
LOG = os.path.join(ROOT, "_tools", "mcp_proxy_server.log")
MARKER = os.path.join(ROOT, "_tools", "mcp_proxy_runtime.marker.json")


def _log(msg):
    print(msg, flush=True)


def _read_env_file(path):
    """解析 env 文件 -> dict (忽略注释/空行)。"""
    out = {}
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v
    return out


def _existing_gateway_pid():
    """8081 监听者 PID (netstat); None=端口空闲。

    行格式: TCP  127.0.0.1:8081  0.0.0.0:0  LISTENING  <pid>
    PID 是 LISTENING 标记之后的 token (兼容中英文 locale 输出)。
    """
    r = subprocess.run(["netstat", "-ano"], capture_output=True, text=True)
    for ln in (r.stdout or "").splitlines():
        parts = ln.split()
        if "LISTENING" not in parts or len(parts) < 5:
            continue
        if parts[1] == f"{HOST}:{PORT}":
            try:
                return int(parts[parts.index("LISTENING") + 1])
            except (ValueError, IndexError):
                return None
    return None


def _healthz_ok(api_key):
    """/healthz 带 Bearer -> 204 即网关健康。"""
    req = urllib.request.Request(f"http://{HOST}:{PORT}/healthz")
    req.add_header("Authorization", f"Bearer {api_key}")
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            return r.status in (200, 204)
    except Exception:
        return False


def _token_from_env():
    """MCP_PROXY_AUTH_TOKEN 只从 env 文件/隔离区读; 不回显。"""
    env = _read_env_file(ENV_PATH)
    if env.get("MCP_PROXY_AUTH_TOKEN"):
        return env["MCP_PROXY_AUTH_TOKEN"]
    mcpo = _read_env_file(MCP_ENV_PATH)
    if mcpo.get("MCPO_API_KEY"):
        return mcpo["MCPO_API_KEY"]
    return ""


def _ensure_env_file():
    """环境文件只补缺失键, 绝不覆盖既有值 (幂等防重红线)。

    合成口径 = C3 目标形: YTLC_* / ORACLE_* / CRM_* / MCP_AUDIT_* 全量,
    值来源: .mcpo.env (既有权威) + .secrets_quarantine (补缺) + 静态默认。
    """
    env = _read_env_file(ENV_PATH)
    mcpo = _read_env_file(MCP_ENV_PATH)
    secrets = {}
    if os.path.exists(SECRETS):
        try:
            secrets = json.load(open(SECRETS, encoding="utf-8"))
        except Exception:
            secrets = {}

    def fill(key, value, source):
        if key not in env and value:
            env[key] = value
            _log(f"  env + {key} <- {source}")
        elif key in env:
            _log(f"  env = {key} 保留既有值 (不覆盖)")

    # 治理/网关键
    fill("MCP_PROXY_AUTH_TOKEN", mcpo.get("MCPO_API_KEY") or
         secrets.get("MCP_PROXY_AUTH_TOKEN", ""), "MCPO_API_KEY (既有共享)")
    fill("YTLC_ALLOWED_ENVS", "TRUNK,PREPROD", "治理 #1 默认")
    fill("YTLC_TRUNK_BASE_URL", mcpo.get("YTLC_TRUNK_BASE_URL") or
         "http://10.26.128.14:9097/api/transferRest", ".mcpo.env")
    # Oracle env 覆盖 (C3 目标形; 值不落 config_ocs.json)
    if "ORACLE_HOST" not in env:
        env["ORACLE_HOST"] = mcpo.get("ORACLE_HOST", "10.26.128.2")
    if "ORACLE_PORT" not in env:
        env["ORACLE_PORT"] = mcpo.get("ORACLE_PORT", "11521")
    if "ORACLE_SERVICE" not in env:
        env["ORACLE_SERVICE"] = mcpo.get("ORACLE_SERVICE", "cc")
    if "ORACLE_USER" not in env:
        env["ORACLE_USER"] = mcpo.get("ORACLE_USER", "cc")
    if "ORACLE_PASSWORD" not in env:
        env["ORACLE_PASSWORD"] = mcpo.get("ORACLE_PASSWORD", "")
    # CRM (既有权威 .mcpo.env)
    fill("CRM_BASE_URL", mcpo.get("CRM_BASE_URL", "http://10.26.128.13:9110"),
         ".mcpo.env")
    fill("CRM_USERNAME", mcpo.get("CRM_USERNAME", ""), ".mcpo.env")
    fill("CRM_PASSWORD", mcpo.get("CRM_PASSWORD", ""), ".mcpo.env")
    # 审计策略
    fill("MCP_AUDIT_RETENTION_DAYS", mcpo.get("MCP_AUDIT_RETENTION_DAYS", "30"),
         ".mcpo.env")
    fill("MCP_AUDIT_MAX_MB", mcpo.get("MCP_AUDIT_MAX_MB", "50"), ".mcpo.env")
    fill("MCP_AUDIT_ROTATE_KEEP", mcpo.get("MCP_AUDIT_ROTATE_KEEP", "3"),
         ".mcpo.env")
    fill("MCP_DB_MAX_ROWS", mcpo.get("MCP_DB_MAX_ROWS", "100"), ".mcpo.env")
    if "YTLC_TOKEN" not in env:
        env["YTLC_TOKEN"] = mcpo.get("YTLC_TOKEN") or secrets.get("YTLC_TOKEN", "")

    # 权限收紧: 600 等价 (Windows ACL: 仅当前用户+SYSTEM 完全控制)
    existed = os.path.exists(ENV_PATH)
    content = "\n".join(f"{k}={v}" for k, v in env.items()) + "\n"
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        f.write(content)
    try:
        # 移除继承, 只留当前用户/ADMINISTRATORS/SYSTEM (icacls 幂等)
        subprocess.run(["icacls", ENV_PATH, "/inheritance:r"], capture_output=True)
        subprocess.run(
            ["icacls", ENV_PATH, "/grant:r",
             f"{os.environ.get('USERNAME', 'User')}:F",
             "SYSTEM:F", "Administrators:F"],
            capture_output=True)
    except Exception as e:
        _log(f"  WARN: icacls 收紧失败(非致命): {e}")
    _log(f"env file {'updated (only missing keys added)' if existed else 'created'}: "
         f"{ENV_PATH} [keys={len(env)}]")
    return env


def _spawn_gateway(env):
    """拉起 mcp-proxy (0.0.0.0 或 127.0.0.1; Host 校验; Bearer 鉴权)。"""
    bind = env.get("MCP_PROXY_BIND", HOST)   # 默认回环; 需对外时显式改
    # Host 白名单: 默认 {bind}:{PORT}; MCP_PROXY_ALLOWED_HOSTS 可叠加多个
    # (逗号分隔, 如 tailscale serve 反代带来的 ts.net 主机名)。
    # --allowed-host 是追加式信任权威, 叠加不影响既有回环口径。
    allowed = [f"{bind}:{PORT}"]
    extra = [h.strip() for h in
             env.get("MCP_PROXY_ALLOWED_HOSTS", "").split(",") if h.strip()]
    for h in extra:
        if h not in allowed:
            allowed.append(h)
    cmd = [
        "mcp-proxy",
        "--host", bind,
        "--port", str(PORT),
        "--pass-environment",
    ]
    for h in allowed:
        cmd += ["--allowed-host", h]
    cmd += [
        "--log-level", env.get("MCP_PROXY_LOG_LEVEL", "INFO"),
        "--",
        sys.executable, "-X", "utf8", "-m", "mcp_server.server",
    ]
    _log(f"spawn: mcp-proxy --host {bind} --port {PORT} --pass-environment "
         + " ".join(f"--allowed-host {h}" for h in allowed)
         + " -- python -X utf8 -m mcp_server.server")
    child_env = {**os.environ, **{k: v for k, v in env.items()
                                  if k != "MCP_PROXY_AUTH_TOKEN"}}
    child_env["MCP_PROXY_AUTH_TOKEN"] = env.get("MCP_PROXY_AUTH_TOKEN", "")
    log = open(LOG, "a", encoding="utf-8")
    proc = subprocess.Popen(
        cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
        env=child_env, creationflags=subprocess.CREATE_NO_WINDOW)
    return proc, cmd


def _wait_health(api_key, proc, timeout=45):
    """等待 /healthz 204。"""
    t0 = time.time()
    while time.time() - t0 < timeout:
        if _healthz_ok(api_key):
            return True, round(time.time() - t0, 1)
        if proc.poll() is not None:
            return False, f"proxy exited rc={proc.returncode}"
        time.sleep(1)
    return False, "timeout"


def main():
    _log("== C2 mcp-proxy 幂等启动器 (C2.mcp_proxy.v1) ==")

    # 0) 红线: 8000 绝禁触碰 (仅探测确认, 不 bind)
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", 8000))
        _log("note: 8000 currently free (cptr backend may start later; "
             "we never touch it)")
    except OSError:
        _log("8000 = cptr backend in use (不动, 仅确认)")
    finally:
        s.close()

    # 1) env 文件: 只补缺失键
    env = _ensure_env_file()
    api_key = _token_from_env()
    if not api_key:
        _log("FATAL: no MCP_PROXY_AUTH_TOKEN/MCPO_API_KEY source — abort.")
        return 2

    # 2) 幂等预检: 端口已被健康网关占用 -> SKIP
    pid = _existing_gateway_pid()
    if pid is not None:
        if _healthz_ok(api_key):
            _log(f"SKIP: healthy mcp-proxy already running "
                 f"(pid={pid}, :{PORT}) — no restart, no rebuild.")
            m = {}
            if os.path.exists(MARKER):
                try:
                    m = json.load(open(MARKER, encoding="utf-8"))
                except Exception:
                    m = {}
            if m.get("pid") != pid:   # marker 口径归一化 (旧 shim pid -> 监听者)
                m.update({"status": "skip_healthy", "pid": pid, "port": PORT,
                          "ts": time.strftime("%Y-%m-%dT%H:%M:%S")})
                json.dump(m, open(MARKER, "w", encoding="utf-8"),
                          ensure_ascii=False, indent=1)
            return 0
        _log(f"port {PORT} occupied by pid={pid} but NOT healthy gateway "
             f"(no valid bearer /healthz) — 外部占用者, 不杀不重建, 中止。")
        return 3

    # 3) 拉起 + 健康等待
    proc, cmd = _spawn_gateway(env)
    healthy, detail = _wait_health(api_key, proc)
    # 监听者真实 PID (uv shim -> venv python; marker 记录 netstat 口径)
    listener_pid = _existing_gateway_pid() or proc.pid
    if not healthy:
        _log(f"FATAL: gateway not healthy: {detail}; log -> {LOG}")
        return 4
    _log(f"gateway healthy ({detail}s): /healthz 204 with Bearer on :{PORT}")

    # 4) runtime marker (监听者真实 PID 供 watchdog/e2e 引用)
    json.dump({"status": "running",
               "pid": listener_pid, "shim_pid": proc.pid,
               "stdio_child_hint": f"{sys.executable} -X utf8 -m mcp_server.server",
               "port": PORT,
               "bind": env.get("MCP_PROXY_BIND", HOST),
               "spawn": cmd, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")},
              open(MARKER, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    _log(f"marker -> {MARKER} (pid={proc.pid})")
    _log(f"endpoints: http://{env.get('MCP_PROXY_BIND', HOST)}:{PORT}/mcp "
         f"| /sse | /healthz")
    return 0


if __name__ == "__main__":
    sys.exit(main())
