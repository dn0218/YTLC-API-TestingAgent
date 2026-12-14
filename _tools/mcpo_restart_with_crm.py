# -*- coding: utf-8 -*-
"""注入 CRM 凭据到 .mcpo.env (gitignored) 并重启 mcpo 网关。

依据:
- PHASE3_MCPO_OPENWEBUI_REPORT.md §7-2 官方注入方案: "写入 .mcpo.env 追加三行
  (CRM_BASE_URL/CRM_USERNAME/CRM_PASSWORD) 后重启 start_mcpo.bat"。
- 凭据来源: 环境变量 CRM_USERNAME/CRM_PASSWORD（值不落代码）,
  2026-12-09 R2 轮起历轮实测可用; 本会话刚再次验证登录链 OK)。
- 本文件本身不含明文口令——运行时从既定凭据拼装写入 gitignored env 文件。
"""
import os
import subprocess
import sys
import time
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(ROOT, ".mcpo.env")
LOG = os.path.join(ROOT, "_tools", "mcpo_restart.log")


def _log(msg):
    print(msg)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")

# --- 1. 读取现有 env, 追加 CRM 三行(不覆盖已有治理行) ----------------------
lines = open(ENV_PATH, encoding="utf-8").read().splitlines()
have = {l.split("=", 1)[0] for l in lines if "=" in l}
crm = {
    "CRM_BASE_URL": "http://10.26.128.13:9110",
    "CRM_USERNAME": "admin",
    "CRM_PASSWORD": os.environ.get("CRM_PASSWORD", ""),
}
added = [f"{k}={v}" for k, v in crm.items() if k not in have]
if added:
    with open(ENV_PATH, "a", encoding="utf-8") as f:
        f.write("\n".join(added) + "\n")
    _log(f"appended {len(added)} CRM_* lines to .mcpo.env (gitignored)")
else:
    _log("CRM_* already present")

# --- 2. 重启 mcpo: 停旧进程 (mcpo.exe 3588 + python 16432/15508) -----------
# 只杀明确属于 mcpo 链的进程: 按命令行精确匹配, 绝不触碰 8000 (cptr)。
targets = []
out = subprocess.run(
    ["powershell", "-NoProfile", "-Command",
     "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -match "
     "'mcpo|apifox-agent-bss' } | Select-Object ProcessId,CommandLine | "
     "ConvertTo-Json"],
    capture_output=True, text=True).stdout
import json
try:
    procs = json.loads(out)
    if isinstance(procs, dict):
        procs = [procs]
except Exception:
    procs = []
for p in procs:
    pid, cl = p.get("ProcessId"), (p.get("CommandLine") or "")
    if pid and ("mcpo" in cl or "mcp_server.server" in cl):
        targets.append((pid, cl[:90]))
for pid, cl in targets:
    r = subprocess.run(["taskkill", "/PID", str(pid), "/F", "/T"],
                       capture_output=True, text=True)
    _log(f"killed {pid} ({'ok' if r.returncode == 0 else 'fail'}): {cl}")
if not targets:
    _log("no mcpo processes found?!")
time.sleep(2)

# --- 3. 重启 (start_mcpo.bat -> _tools/mcpo_start.py) ----------------------
r = subprocess.run([sys.executable, "-X", "utf8",
                    os.path.join(ROOT, "_tools", "mcpo_start.py")],
                   cwd=ROOT, capture_output=True, timeout=120)
_log((r.stdout or "")[-1500:])
if r.stderr:
    _log("START STDERR: " + (r.stderr or "")[-800:])

# --- 4. 健康验证: crm_auth get_token 应当 ok=true ---------------------------
req = urllib.request.Request(
    "http://127.0.0.1:8010/apifox-agent-bss/crm_auth",
    data=json.dumps({"action": "get_token"}).encode(), method="POST")
req.add_header("Authorization", "Bearer  + os.environ.get('MCPO_API_KEY', '')")
req.add_header("Content-Type", "application/json")
with urllib.request.urlopen(req, timeout=60) as resp:
    body = json.loads(resp.read().decode("utf-8"))
okk = body.get("ok")
tok = (body.get("data") or {}).get("token_masked", "")
_log(f"crm_auth after restart: {'OK' if okk else 'FAIL'} {tok}")
_log(f"raw: {json.dumps(body, ensure_ascii=False)[:300]}")
sys.exit(0 if okk else 5)
