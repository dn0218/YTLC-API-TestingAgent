# -*- coding: utf-8 -*-
"""Dump raw setAutoReload response body on TRUNK to find real business code."""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from kit import api as kit_api
from common.runner import call_api

kit_api.BASE_URL = "http://10.26.128.14:9097/api/transferRest"
M = "011480007902"

rec = call_api("setAutoReload", {"msisdn": M, "enableFlag": "N"})
print("== raw body of setAutoReload N ==")
print(json.dumps(rec.get("body"), ensure_ascii=False, indent=1)[:1500])
print("http:", rec.get("http_status"), "elapsed:", rec.get("elapsed_ms"))
