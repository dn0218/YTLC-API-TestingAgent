# -*- coding: utf-8 -*-
"""最终核查: openapi servers 字段 / 子进程形态 / ledger 豁免 / 日志检查。"""
import json
import os
import subprocess
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import os
K = {"Authorization": "Bearer " + os.environ.get("MCPO_API_KEY", "")}

# 1. sub-app openapi.json 的 servers 字段（OpenWebUI 解析路径的依据）
req = urllib.request.Request(
    "http://127.0.0.1:8010/apifox-agent-bss/openapi.json", headers=K)
spec = json.loads(urllib.request.urlopen(req, timeout=15).read().decode())
print("openapi servers:", spec.get("servers"))
print("openapi paths[0..2]:", sorted(spec.get("paths", {}))[:3])

# 2. mcpo 子进程形态（python -m mcp_server.server, cwd=ROOT）
out = subprocess.run(
    ["powershell", "-NoProfile", "-Command",
     "Get-CimInstance Win32_Process | Where-Object "
     "{$_.CommandLine -match 'mcp_server.server'} | "
     "Select-Object ProcessId, CommandLine | ConvertTo-Json"],
    capture_output=True, text=True, timeout=30).stdout
print("mcp_server child procs:")
try:
    d = json.loads(out)
    for it in (d if isinstance(d, list) else [d]):
        print("  pid", it["ProcessId"], "->",
              (it["CommandLine"] or "")[:140])
except Exception:
    print(out[:400])

# 3. audit dir: ledger 豁免现状（未发生确认写 -> ledger 应不存在）
ad = os.path.join(ROOT, "mcp_server", "audit_logs")
print("\naudit dir:", sorted(os.listdir(ad)))
print("ledger exists:", os.path.exists(os.path.join(ad, "stock_ledger.jsonl")))

# 4. mcpo log: 无 token、无 traceback
log = open(os.path.join(ROOT, "_tools", "mcpo_server.log"),
           encoding="utf-8", errors="replace").read()
secrets = json.load(open(os.path.join(ROOT, ".secrets_quarantine",
                                      "env_extract.json"), encoding="utf-8"))
print("token in mcpo log:", secrets.get("YTLC_TOKEN", "") in log)
print("traceback in mcpo log:", "Traceback" in log)
print("log lines:", len(log.splitlines()))
