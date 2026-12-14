# -*- coding: utf-8 -*-
"""启动 mcpo: 独立 8010 端口, 挂载 apifox-agent-bss stdio 子进程。

- 严格避开 127.0.0.1:8000 (PID 17240, cptr 后端)。
- env 注入: .secrets_quarantine 凭据 + 治理 env, 全部走进程环境变量,
  config JSON 里不落任何凭据明文。
- 供 PHASE3_MCPO_OPENWEBUI_REPORT.md 引用; 也可手工复用。
"""
import json
import os
import socket
import subprocess
import sys
import time

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CONFIG_PATH = os.path.join(ROOT, "mcpo.config.json")
ENV_PATH = os.path.join(ROOT, ".mcpo.env")          # gitignored

PORT = 8010
SUB_APP = "apifox-agent-bss"

# --- 1. 端口占用预检 (绝不能撞 8000) -------------------------------------
for p in (PORT,):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", p))
    except OSError:
        print(f"FATAL: port {p} already in use — abort.")
        sys.exit(2)
    finally:
        s.close()
print(f"port {PORT} free (8000 untouched, PID 17240 cptr).")

# --- 2. 从隔离区加载凭据到本进程 env (不落新盘) -----------------------------
secrets = json.load(open(os.path.join(ROOT, ".secrets_quarantine",
                                      "env_extract.json"), encoding="utf-8"))
os.environ.setdefault("YTLC_TOKEN", secrets.get("YTLC_TOKEN", ""))

# 治理 env（白名单/审计策略）——与 env.example 模板一致
os.environ.setdefault("YTLC_ALLOWED_ENVS", "TRUNK,PREPROD")
os.environ.setdefault("YTLC_TRUNK_BASE_URL",
                      "http://10.26.128.14:9097/api/transferRest")
os.environ.setdefault("MCP_AUDIT_RETENTION_DAYS", "30")
os.environ.setdefault("MCP_AUDIT_MAX_MB", "50")
os.environ.setdefault("MCP_AUDIT_ROTATE_KEEP", "3")
os.environ.setdefault("MCP_DB_MAX_ROWS", "100")

# --- 3. 写 env file (gitignored, 供 mcpo --env-path) ----------------------
# CRM_* 三行: evictNode(crm_auth evict)通道凭据, PHASE3 报告 §7-2 既定注入
# 凭据口径见 Retest_Guide.md（值从 env/隔离区注入，不落代码）。只落 gitignored env 文件。
env_lines = [
    "MCPO_API_KEY=" + (os.environ.get("MCPO_API_KEY") or "<set-your-key>"),
    f"YTLC_TOKEN={os.environ.get('YTLC_TOKEN', '')}",
    "YTLC_ALLOWED_ENVS=TRUNK,PREPROD",
    "YTLC_TRUNK_BASE_URL=http://10.26.128.14:9097/api/transferRest",
    "MCP_AUDIT_RETENTION_DAYS=30",
    "MCP_AUDIT_MAX_MB=50",
    "MCP_AUDIT_ROTATE_KEEP=3",
    "MCP_DB_MAX_ROWS=100",
    "CRM_BASE_URL=http://10.26.128.13:9110",
    "CRM_USERNAME=admin",
    "CRM_PASSWORD=" + (os.environ.get("CRM_PASSWORD") or ""),
]
open(ENV_PATH, "w", encoding="utf-8").write("\n".join(env_lines) + "\n")
print(f"wrote {ENV_PATH} (gitignored).")

# --- 4. 写 mcpo config (不含凭据) -----------------------------------------
PY = sys.executable
config = {
    "mcpServers": {
        SUB_APP: {
            "command": PY,
            "args": ["-X", "utf8", "-m", "mcp_server.server"],
            "cwd": ROOT,
            "env": {},
        }
    }
}
open(CONFIG_PATH, "w", encoding="utf-8").write(
    json.dumps(config, indent=2, ensure_ascii=False) + "\n")
print(f"wrote {CONFIG_PATH}")

# --- 5. 启动 mcpo (后台常驻) ----------------------------------------------
cmd = ["uvx", "mcpo", "--host", "127.0.0.1", "--port", str(PORT),
       "--api-key", os.environ.get("MCPO_API_KEY", ""),
       "--env-path", ENV_PATH,
       "--config", CONFIG_PATH,
       "--name", "apifox-agent-bss",
       "--description", "YTLC BSS 原子工具集 (5 read + 3 write, governed)"]
log = open(os.path.join(ROOT, "_tools", "mcpo_server.log"), "w",
           encoding="utf-8")
proc = subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT,
                        creationflags=subprocess.CREATE_NO_WINDOW)
print(f"mcpo started pid={proc.pid} -> _tools/mcpo_server.log")

# --- 6. 健康等待 -----------------------------------------------------------
import urllib.request
for i in range(40):
    time.sleep(1)
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{PORT}/docs",
                                    timeout=3) as r:
            print(f"mcpo healthy after {i + 1}s (/docs -> {r.status})")
            sys.exit(0)
    except Exception:
        if proc.poll() is not None:
            print(f"FATAL: mcpo exited rc={proc.returncode}; see log")
            sys.exit(3)
print("TIMEOUT: mcpo not healthy in 40s")
sys.exit(4)
