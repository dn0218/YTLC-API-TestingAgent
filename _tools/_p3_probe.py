# -*- coding: utf-8 -*-
"""Diag: run mcpo in foreground, capture startup output."""
import subprocess, sys, tempfile, time, os
ROOT = r"C:\Users\User\Desktop\Enabling\Apifox agent"
MCPO_PY = rf"{tempfile.gettempdir()}\mcpo_venv\Scripts\python.exe"
p = subprocess.Popen(
    [MCPO_PY, "-m", "mcpo", "--port", "8007", "--api-key", "sk-p3-smoke",
     "--", sys.executable, "-m", "mcp_server.server"],
    cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
    text=True, encoding="utf-8", errors="replace")
deadline = time.time() + 25
while time.time() < deadline:
    line = p.stdout.readline()
    if not line:
        break
    print("MCPO|", line.rstrip()[:200])
p.kill()
