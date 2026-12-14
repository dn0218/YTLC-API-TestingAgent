# -*- coding: utf-8 -*-
"""主应用 openapi 检查: 是否聚合子应用 paths。"""
import json
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
spec = json.loads(urllib.request.urlopen("http://127.0.0.1:8010/openapi.json",
                                         timeout=10).read().decode())
print("main openapi paths:", sorted(spec.get("paths", {}).keys()))
print("title:", spec.get("info", {}).get("title"))
print("servers:", spec.get("servers"))
