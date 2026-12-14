# -*- coding: utf-8 -*-
"""Verify documented convenience imports work end-to-end."""
import io
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:\Users\User\Downloads\Apifox agent")

from kit.api import BASE_URL, get_token, gen_request_id, send_request, post
from kit.db import get_db, query, query_one

print("BASE_URL:", BASE_URL)
print("rows:", query("SELECT 1 FROM DUAL"))
print("one :", query_one("SELECT USER FROM DUAL"))
r = post("/queryOrderHis", json={})
print("POST wrapper -> HTTP", r.status_code)
get_db().close()
print("[OK] all convenience imports + wrappers functional")
