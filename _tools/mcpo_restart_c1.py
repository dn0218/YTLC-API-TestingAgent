# -*- coding: utf-8 -*-
"""C1 网关重启+验证: mcpo 拉起新 server.py (含第 9 个 Tool kb_search) 并验:
  a) /docs 健康;  b) openapi.json 第 9 path = kb_search;
  c) kb_search 真调用返回 文件#L起-止 引用。

安全口径 (同 mcpo_restart2.py):
- 只杀 CommandLine 匹配 'uvx mcpo|mcpo.exe|mcp_server.server' 的进程,
  绝不匹配/触碰 8000 (cptr.exe, PID 17240)。
- .mcpo.env 既有值 (MCPO_API_KEY/CRM_*) 先回灌 os.environ,
  防止 mcpo_start.py 重写 env 文件时凭据被空值覆盖。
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
ENV_PATH = os.path.join(ROOT, ".mcpo.env")
PORT = 8010


def log(msg):
    line = str(msg)
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


log("=" * 60)
log(f"C1 restart run @ {time.strftime('%Y-%m-%d %H:%M:%S')}")

# step0: 回灌既有 .mcpo.env 值 (防 mcpo_start.py 重写时凭据清空)
if os.path.exists(ENV_PATH):
    for line in open(ENV_PATH, encoding="utf-8"):
        line = line.strip()
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1)
            if v and not os.environ.get(k):
                os.environ[k] = v
    log("step0 preserved existing .mcpo.env values (never printed).")

# step1: 杀旧 mcpo (绝不匹配 8000 cptr)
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

# step2: 重启 (mcpo_start.py: 端口预检避开 8000, 重写 env/config, 拉起)
r = subprocess.run([sys.executable, "-X", "utf8",
                    os.path.join(ROOT, "_tools", "mcpo_start.py")],
                   cwd=ROOT, capture_output=True, timeout=180)
log(f"step2 start rc={r.returncode}")
log("  stdout: " + (r.stdout or b"").decode("utf-8", errors="replace")[-600:])
log("  stderr: " + (r.stderr or b"").decode("utf-8", errors="replace")[-300:])

# step3: 健康 + 第 9 path + kb_search 真调用
def call(path, body=None):
    url = f"http://127.0.0.1:{PORT}/apifox-agent-bss{path}"
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data,
                                 method="POST" if data else "GET")
    req.add_header("Authorization", "Bearer " + os.environ.get("MCPO_API_KEY", ""))
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=90) as resp:
        return json.loads(resp.read().decode("utf-8"))


try:
    for i in range(40):
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{PORT}/docs", timeout=3) as rr:
                log(f"step3 mcpo healthy after {i + 1}s (/docs -> {rr.status})")
                break
        except Exception:
            time.sleep(1)
    else:
        raise RuntimeError("mcpo not healthy in 40s")

    with urllib.request.urlopen(
            f"http://127.0.0.1:{PORT}/apifox-agent-bss/openapi.json",
            timeout=30) as rr:
        openapi = json.loads(rr.read().decode("utf-8"))
    paths = sorted((openapi.get("paths", {}) or {}).keys())
    tools = sorted(p.strip("/").split("/")[0] for p in paths if
                   p.strip("/").count("/") == 0)
    log(f"step4 openapi tool paths ({len(tools)}): {tools}")
    assert "kb_search" in tools, "第 9 path 未出现"
    assert len(tools) == 9, f"应为 9 tools, 实为 {len(tools)}"

    body = call("/kb_search", {"query": "dealerBranchCode 冲突 废止", "top": 3})
    top = (body.get("data", {}).get("results") or [{}])[0]
    log(f"step5 kb_search ok={body.get('ok')} hits={body.get('data', {}).get('hits')} "
        f"top.source={top.get('source')}")
    assert body.get("ok") and "#L" in str(top.get("source")), "kb_search 引用格式异常"
    assert "conflict_register" in str(top.get("source")), "裁决文件应排第一"
    log("== C1 gateway verification PASS (9 tools, kb_search live) ==")
except Exception as e:
    log(f"FAILED: {type(e).__name__}: {e}")
    sys.exit(1)
