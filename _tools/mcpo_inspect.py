# -*- coding: utf-8 -*-
"""mcpo 挂载前环境探查: 工具清单 / kit.db 配置解密 / cwd 依赖确认。"""
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --- 1. MCP server 8 tools + main() ------------------------------------
src = open(os.path.join(ROOT, "mcp_server", "server.py"), encoding="utf-8").read()
print("== tools ==")
for m in re.finditer(r'@server\.tool\(\s*name="([^"]+)"[^)]*?description="([^"]{0,80})',
                     src, re.S):
    print("TOOL:", m.group(1), "|", m.group(2).replace("\n", " ")[:70])
m2 = re.search(r"def main\(\).{0,700}", src, re.S)
print("--main--")
print(m2.group(0)[:700] if m2 else "not found")

# --- 2. kit.db config resolution (enc:v1 + env override) ---------------
db = open(os.path.join(ROOT, "kit", "db.py"), encoding="utf-8").read()
m3 = re.search(r"def _load_config.{0,800}", db, re.S)
print("--kit._load_config--")
print(m3.group(0)[:800] if m3 else db[:1000])

# --- 3. resolve actual runtime config -----------------------------------
sys.path.insert(0, ROOT)
try:
    from kit.db import _load_config
    cfg = _load_config()
    safe = {k: ("<enc/secret>" if any(s in k.lower() for s in
              ("password", "pwd", "token")) else v)
            for k, v in cfg.items()}
    print("--resolved kit config--")
    print(safe)
except Exception as e:
    print("kit config resolve failed:", type(e).__name__, e)

# --- 4. env vars present in this shell -----------------------------------
interesting = ["YTLC_TOKEN", "YTLC_ALLOWED_ENVS", "YTLC_TRUNK_BASE_URL",
               "YTLC_PREPROD_BASE_URL", "ORACLE_HOST", "ORACLE_PASSWORD",
               "CRM_BASE_URL", "CRM_USERNAME", "CRM_PASSWORD",
               "MCP_AUDIT_RETENTION_DAYS", "MCP_AUDIT_MAX_MB",
               "MCP_AUDIT_ROTATE_KEEP", "MCP_DB_MAX_ROWS",
               "YTLC_AUTOCONFIRM_LOW_RISK"]
print("--env presence--")
for k in interesting:
    v = os.environ.get(k)
    print(k, "=", ("<set>" if v else "<empty>"))

# --- 5. audit dir state ---------------------------------------------------
ad = os.path.join(ROOT, "mcp_server", "audit_logs")
print("--audit dir--", os.path.isdir(ad), os.listdir(ad) if os.path.isdir(ad) else "-")

# --- 6. .gitignore check for env.local -----------------------------------
gi = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8", errors="replace").read()
print("--.gitignore lines--")
for line in gi.splitlines():
    if "env" in line.lower() or "secrets" in line.lower() or "audit" in line.lower():
        print(repr(line))
