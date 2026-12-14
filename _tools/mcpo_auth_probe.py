# -*- coding: utf-8 -*-
"""auth 生效性探测: mcpo /apifox-agent-bss/* 的 key 保护行为。"""
import json
import sys
import urllib.error
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
B = "http://127.0.0.1:8010"
import os
K = {"Authorization": "Bearer " + os.environ.get("MCPO_API_KEY", "")}


def probe(url, headers=None, data=None):
    req = urllib.request.Request(
        url, data=json.dumps(data).encode() if data else None,
        headers=headers or {})
    if data:
        req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, r.read()[:150]
    except urllib.error.HTTPError as e:
        return e.code, e.read()[:150]
    except Exception as e:
        return 0, str(e)[:120].encode()


print("sub /docs  +key  :", probe(B + "/apifox-agent-bss/docs", K))
print("sub /docs  nokey :", probe(B + "/apifox-agent-bss/docs"))
print("tool POST  nokey :", probe(B + "/apifox-agent-bss/db_query", None,
                                  {"sql": "SELECT 1 FROM DUAL"}))
print("tool POST  badkey:", probe(B + "/apifox-agent-bss/db_query",
                                  {"Authorization": "Bearer wrong"},
                                  {"sql": "SELECT 1 FROM DUAL"}))
print("openapi    nokey :", probe(B + "/apifox-agent-bss/openapi.json"))
