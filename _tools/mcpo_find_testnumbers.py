# -*- coding: utf-8 -*-
"""baseline_restore msisdn 校验 + 项目内出现的测试号样本。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

srv = open(os.path.join(ROOT, "mcp_server", "server.py"), encoding="utf-8").read()
m = re.search(r"msisdn[^\n]{0,120}", srv)
for mm in re.finditer(r".{0,60}01 \u5f00\u5934.{0,100}", srv):
    print("rule:", mm.group(0).replace("\n", " "))

# 测试号样本: scenarios / kb / common
pats = []
for f in glob.glob(os.path.join(ROOT, "scenarios", "*.py")) + \
        glob.glob(os.path.join(ROOT, "kb", "**", "*.md"), recursive=True):
    src = open(f, encoding="utf-8", errors="replace").read()
    for hit in re.findall(r"\b01\d{9}\b|\b01\d{10}\b", src)[:4]:
        pats.append((os.path.relpath(f, ROOT), hit))
for p in pats[:10]:
    print("sample:", p)

# Test_7193 目录里的号
t7 = os.path.join(ROOT, "Test_7193")
if os.path.isdir(t7):
    for f in glob.glob(t7 + "/*"):
        try:
            src = open(f, encoding="utf-8", errors="replace").read()
            hits = re.findall(r"\b01\d{9,10}\b", src)[:5]
            if hits:
                print("Test_7193:", os.path.basename(f), hits)
        except Exception:
            pass
