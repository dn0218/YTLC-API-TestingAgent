# -*- coding: utf-8 -*-
"""读 mount_config_servers + create_sub_app: URL 结构与 env/cwd 传递。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
cands = sorted(glob.glob(cache + "/archive-v0/*/site-packages/mcpo/main.py")) \
    or sorted(glob.glob(cache + "/archive-v0/*/mcpo/main.py"))
src = open(cands[0], encoding="utf-8").read()

for fn in ("def create_sub_app", "def mount_config_servers"):
    idx = src.find(fn)
    print(f"=== {fn} @ {idx} ===")
    print(src[idx:idx + 2400])
    print()
