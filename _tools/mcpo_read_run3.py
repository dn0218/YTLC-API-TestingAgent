# -*- coding: utf-8 -*-
"""找 mcpo main.py 中真正的 run() 顶层函数（含 config_path 分支）。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
cands = sorted(glob.glob(cache + "/archive-v0/*/site-packages/mcpo/main.py")) \
    or sorted(glob.glob(cache + "/archive-v0/*/mcpo/main.py"))
src = open(cands[0], encoding="utf-8").read()

# 所有顶层 async def
for m in re.finditer(r"^async def (\w+)|^def (\w+)", src, re.M):
    print("top-level fn:", m.group(1) or m.group(2))

idx = src.find("async def run(")
print("\nrun( at", idx)
if idx >= 0:
    print(src[idx:idx + 3800])
