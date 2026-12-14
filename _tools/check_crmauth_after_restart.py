# -*- coding: utf-8 -*-
"""验证重启后的 mcpo: crm_auth get_token (完整响应)。"""
import json
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
req = urllib.request.Request(
    "http://127.0.0.1:8010/apifox-agent-bss/crm_auth",
    data=json.dumps({"action": "get_token"}).encode(), method="POST")
import os
req.add_header("Authorization", "Bearer " + os.environ.get("MCPO_API_KEY", ""))
req.add_header("Content-Type", "application/json")
with urllib.request.urlopen(req, timeout=90) as resp:
    body = json.loads(resp.read().decode("utf-8"))
print(json.dumps(body, ensure_ascii=False)[:600])
