# -*- coding: utf-8 -*-
"""读 mcpo main.py 的 run() 前段: config_path 分支 / 快速路径 / api_key 逻辑。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
cands = sorted(glob.glob(cache + "/archive-v0/*/site-packages/mcpo/main.py")) \
    or sorted(glob.glob(cache + "/archive-v0/*/mcpo/main.py"))
src = open(cands[0], encoding="utf-8").read()

m = re.search(r"async def run\(.*?(?=\nasync def |\n@)", src, re.S)
print("=== run() head (3000 chars) ===")
print(m.group(0)[:3000] if m else "n/a")
