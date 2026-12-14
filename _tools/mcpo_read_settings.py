# -*- coding: utf-8 -*-
"""CRM 凭据来源核查: verify_auth.py 期望的 env 注入方式。"""
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

va = open(os.path.join(ROOT, "crm_auth", "verify_auth.py"), encoding="utf-8").read()
for pat in ("CRM_BASE_URL", "CRM_USERNAME", "CRM_PASSWORD", "env", "input("):
    hits = [ln.strip()[:110] for ln in va.splitlines() if pat in ln][:6]
    print(f"[{pat}]")
    for h in hits:
        print("   ", h)

cm = open(os.path.join(ROOT, "crm_auth", "manager.py"), encoding="utf-8").read()
print("manager 10.25 guard:", "found" if ("10.25" in cm or
                                          "guard_commercial" in cm) else "none")

pp = open(os.path.join(ROOT, "crm_auth", "_probe_pwd_111111.py"),
          encoding="utf-8").read(600)
print("--- _probe_pwd_111111.py head ---")
print(pp)
