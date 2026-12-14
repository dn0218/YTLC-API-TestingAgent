# -*- coding: utf-8 -*-
"""分步版重启 mcpo (每步独立输出到日志, 规避 cmd 吞输出问题)。

本版: 先跑 mcpo_start.py 前置(端口/env), 但 env 已由改版后的 mcpo_start.py
自带 CRM_*; 因此这里只需要: 杀旧 mcpo -> 起新 mcpo -> 验证 crm_auth。
"""
import json
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOG = os.path.join(ROOT, "_tools", "mcpo_restart.log")


def log(msg):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(str(msg) + "\n")


log("=" * 60)
log(f"restart run @ {time.strftime('%Y-%m-%d %H:%M:%S')}")

# step1: 找到 mcpo 相关进程并 kill (绝不匹配/触碰 8000 cptr)
ps = subprocess.run(
    ["powershell", "-NoProfile", "-Command",
     "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "
     "'uvx mcpo|mcpo.exe|mcp_server.server' } | ForEach-Object { "
     "\"$($_.ProcessId)|$($_.CommandLine)\" }"],
    capture_output=True, text=True, timeout=60).stdout
pids = []
for line in (ps or "").splitlines():
    line = line.strip()
    if "|" not in line:
        continue
    pid, cl = line.split("|", 1)
    if "mcpo" in cl or "mcp_server.server" in cl:
        pids.append((int(pid), cl[:90]))
log(f"step1 found mcpo procs: {pids}")
for pid, cl in pids:
    r = subprocess.run(["taskkill", "/PID", str(pid), "/F", "/T"],
                       capture_output=True, text=True, timeout=30)
    log(f"  killed {pid} rc={r.returncode}")
time.sleep(2)

# step2: 重新启动 (mcpo_start.py 改版后自带 CRM_* env 写入)
r = subprocess.run([sys.executable, "-X", "utf8",
                    os.path.join(ROOT, "_tools", "mcpo_start.py")],
                   cwd=ROOT, capture_output=True, timeout=180)
log(f"step2 start rc={r.returncode}")
log("  stdout: " + (r.stdout or b"").decode("utf-8", errors="replace")[-800:])
log("  stderr: " + (r.stderr or b"").decode("utf-8", errors="replace")[-400:])

# step3: 验证 crm_auth (走 MCP Tool 通道, 证明 env 注入生效)
try:
    req = urllib.request.Request(
        "http://127.0.0.1:8010/apifox-agent-bss/crm_auth",
        data=json.dumps({"action": "get_token"}).encode(), method="POST")
    req.add_header("Authorization", "Bearer " + os.environ.get("MCPO_API_KEY", ""))
    req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=90) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    d = body.get("data") or {}
    log(f"step3 crm_auth ok={body.get('ok')} tok={d.get('token_masked')} "
        f"base={d.get('base_url')}")
except Exception as e:
    log(f"step3 FAILED: {type(e).__name__}: {e}")
