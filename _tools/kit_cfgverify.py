# -*- coding: utf-8 -*-
"""Verify config_ocs.json parses + enc:v1: values decrypt (integrity-checked)."""
import io
import json
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.path.insert(0, r"C:\Users\User\Downloads\Apifox agent")
sys.path.insert(0, r"C:\Users\User\Downloads\Apifox agent\oracle_conn_kit")

from oracle_conn import decrypt_value

with open(r"C:\Users\User\Downloads\Apifox agent\config_ocs.json", encoding="utf-8") as f:
    cfg = json.load(f)
print("[OK] config_ocs.json parses as valid JSON; sections:", sorted(cfg.keys()))

for sec in ("redis", "crm_db"):
    v = cfg[sec]["password"]
    print("[OK] %s decrypts to: %s" % (sec, decrypt_value(v)))
