# -*- coding: utf-8 -*-
"""db_query 测试号状态核查（诊断 scenario 2b 失败原因）。"""
import json
import sys
import os
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
BASE = "http://127.0.0.1:8010/apifox-agent-bss"
K = {"Authorization": "Bearer " + os.environ.get("MCPO_API_KEY", ""),
     "Content-Type": "application/json"}

SQLS = [
    "SELECT ACC_NBR, ACC_NBR_STATE, ORG_ID FROM CRM.ACC_NBR "
    "WHERE ACC_NBR = '011480007902'",
    "SELECT * FROM CRM.ACC_NBR WHERE ACC_NBR = '011480007902'",
]
for sql in SQLS:
    req = urllib.request.Request(BASE + "/db_query",
                                 data=json.dumps({"sql": sql}).encode(), headers=K)
    try:
        r = json.loads(urllib.request.urlopen(req, timeout=60).read().decode())
        print("ok:", r.get("ok"))
        if not r.get("ok"):
            print("error:", r.get("error"))
        else:
            print("rows:", r["data"]["rows"], "cols:", r["data"].get("columns"))
    except Exception as e:
        print("HTTP fail:", e)
    print("-" * 50)
