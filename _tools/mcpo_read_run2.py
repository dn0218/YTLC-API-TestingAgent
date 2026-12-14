# -*- coding: utf-8 -*-
"""读 mcpo main.py: 定位 run() 定义与其 config 处理段。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
cands = sorted(glob.glob(cache + "/archive-v0/*/site-packages/mcpo/main.py")) \
    or sorted(glob.glob(cache + "/archive-v0/*/mcpo/main.py"))
src = open(cands[0], encoding="utf-8").read()

idx = src.find("async def run")
print("run() at char", idx)
if idx >= 0:
    print(src[idx:idx + 3500])
