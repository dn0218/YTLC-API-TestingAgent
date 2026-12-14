# -*- coding: utf-8 -*-
"""_probe_pwd_111111.py - one-shot control: does plaintext '111111' log in?

Answers the user's Phase-1 question definitively: the wire value captured in
the HAR decoded to a 6-char password (value redacted/rotated) which was NOT
'111111'. Single failed attempt only (no lockout risk).
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import requests  # noqa: E402

BASE = os.environ.get("CRM_BASE_URL", "http://10.26.128.13:9110").rstrip("/")
USER = os.environ.get("CRM_USERNAME", "admin")
import base64  # noqa: E402

r = requests.post(
    f"{BASE}/portal/login",
    data={"username": USER, "password": base64.b64encode(b"111111").decode()},
    headers={"X-Requested-With": "XMLHttpRequest",
             "Content-Type": "application/x-www-form-urlencoded"},
    timeout=30,
)
print("HTTP", r.status_code, "body:", r.text[:200])
ok = r.status_code == 200 and '"isSuccess":1' in r.text
print("plaintext 111111 login:", "SUCCESS (unexpected!)" if ok else "REJECTED as expected")
sys.exit(0)
