# -*- coding: utf-8 -*-
"""C2 前置探测: 内网三平面可达性 / 防火墙 8081 状态 / 审计基线行数。
只读, 零改动。结果写 _tools/mcp_proxy_env_probe.json
"""
import json
import os
import socket
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = {}

# --- 1. 内网三平面 TCP 可达 (2s 超时, 纯 connect 不发数据) --------------------
planes = {
    "BSS_TRUNK_10.26.128.14:9097": ("10.26.128.14", 9097),
    "ORACLE_10.26.128.2:11521": ("10.26.128.2", 11521),
    "CRM_10.26.128.13:9110": ("10.26.128.13", 9110),
}
for name, (h, p) in planes.items():
    s = socket.socket()
    s.settimeout(2)
    try:
        s.connect((h, p))
        out[name] = "reachable"
    except Exception as e:
        out[name] = f"unreachable ({type(e).__name__})"
    finally:
        s.close()

# --- 2. 防火墙: 是否存在任何 8081 入站放行规则 (期望=零放行) ------------------
r = subprocess.run(
    ["netsh", "advfirewall", "firewall", "show", "rule", "name=all",
     "dir=in", "status=enabled", "verbose"],
    capture_output=True, text=True, timeout=60)
rules = r.stdout or ""
hits = [ln.strip() for ln in rules.splitlines() if ":8081" in ln or "8081" in ln]
out["firewall_8081_allow_rules"] = hits if hits else "NONE (expected: no allow rule)"
prof = subprocess.run(["netsh", "advfirewall", "show", "allprofiles", "state"],
                      capture_output=True, text=True, timeout=30)
out["firewall_profiles"] = [ln.strip() for ln in (prof.stdout or "").splitlines()
                            if "ON" in ln or "OFF" in ln]

# --- 3. 审计基线行数 (e2e 前后对照用) -----------------------------------------
audit = os.path.join(ROOT, "mcp_server", "audit_logs", "mcp_audit.jsonl")
if os.path.exists(audit):
    with open(audit, encoding="utf-8", errors="replace") as f:
        out["audit_lines_baseline"] = sum(1 for _ in f)
    out["audit_size_bytes"] = os.path.getsize(audit)
else:
    out["audit_lines_baseline"] = 0
    out["audit_size_bytes"] = 0

# --- 4. 端口 8081/8010/8000 现状 ----------------------------------------------
for port in (8081, 8010, 8000):
    s = socket.socket()
    try:
        s.bind(("127.0.0.1", port))
        out[f"port_{port}_local_free"] = True
    except OSError:
        out[f"port_{port}_local_free"] = False
    finally:
        s.close()
    try:
        s2 = socket.socket()
        s2.bind(("0.0.0.0", port))
        out[f"port_{port}_wildcard_free"] = True
    except OSError:
        out[f"port_{port}_wildcard_free"] = False
    finally:
        s2.close()

print(json.dumps(out, ensure_ascii=False, indent=1))
json.dump(out, open(os.path.join(ROOT, "_tools", "mcp_proxy_env_probe.json"),
                    "w", encoding="utf-8"), ensure_ascii=False, indent=1)
