# -*- coding: utf-8 -*-
"""mcpo 挂载预检: 路径/签名/网络可达性/mcpo 源码配置格式。"""
import glob
import os
import re
import socket
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- 1. kit.db CONFIG_PATH (cwd 独立性) --------------------------------
db = open(os.path.join(ROOT, "kit", "db.py"), encoding="utf-8").read()
m = re.search(r"CONFIG_PATH\s*=.*", db)
print("kit.db CONFIG_PATH:", m.group(0) if m else "?")

# --- 2. crm_auth env 依赖 -------------------------------------------------
cm = open(os.path.join(ROOT, "crm_auth", "manager.py"), encoding="utf-8").read()
for pat in ("CRM_BASE_URL", "CRM_USERNAME", "CRM_PASSWORD", "def get_token",
            "def login"):
    hits = [ln.strip()[:90] for ln in cm.splitlines() if pat in ln][:3]
    print(f"crm_auth[{pat}]:", hits)

# --- 3. bss_api_read / crm_auth tool 签名 --------------------------------
srv = open(os.path.join(ROOT, "mcp_server", "server.py"), encoding="utf-8").read()
for tool in ("bss_api_read", "crm_auth", "db_query", "openapi_lookup",
             "config_toggle_evict", "stock_mirror_ops", "baseline_restore"):
    m = re.search(rf'def {tool}\(([^)]*)\)', srv)
    print(f"sig {tool}:", (m.group(1)[:160] if m else "?").replace("\n", " "))

# --- 4. 网络可达性 (只读 TCP 探测, 不发业务请求) ---------------------------
for host, port, tag in [
    ("10.26.128.14", 9097, "TRUNK BSS"),
    ("10.26.128.2", 11521, "Oracle OCS"),
    ("10.26.128.13", 9110, "CRM portal"),
    ("10.25.1.1", 9097, "COMMERCIAL (should be blocked by tool, not by us)"),
]:
    try:
        s = socket.create_connection((host, port), timeout=3)
        s.close()
        print(f"NET {tag} {host}:{port} -> reachable")
    except Exception as e:
        print(f"NET {tag} {host}:{port} -> {type(e).__name__}: {e}")

# --- 5. mcpo 源码位置与 config 格式 ---------------------------------------
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
hits = glob.glob(cache + "/archive-v0/*/site-packages/mcpo/__init__.py",
                 recursive=True)
print("mcpo src:", hits[:2])
if hits:
    pkg = os.path.dirname(hits[0])
    ver = open(hits[0], encoding="utf-8").read(400)
    mv = re.search(r'__version__\s*=\s*"([^"]+)"', ver)
    print("mcpo version:", mv.group(1) if mv else "?")
    mainf = os.path.join(pkg, "__main__.py")
    if os.path.exists(mainf):
        src = open(mainf, encoding="utf-8").read()
        print("mcpo __main__ len:", len(src))
        for pat in ("def load_config", "servers", "command", "args", "env",
                    "url_prefix", "--"):
            cnt = src.count(pat)
            print(f"  '{pat}' occurrences: {cnt}")
        mm = re.search(r"def load_config.*?(?=\ndef |\Z)", src, re.S)
        print("--- load_config excerpt ---")
        print(mm.group(0)[:1500] if mm else "n/a")
