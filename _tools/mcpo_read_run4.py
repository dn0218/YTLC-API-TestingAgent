# -*- coding: utf-8 -*-
"""读 run() 后段: server_command 快速路径 / config_path 分支。"""
import glob
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
cands = sorted(glob.glob(cache + "/archive-v0/*/site-packages/mcpo/main.py")) \
    or sorted(glob.glob(cache + "/archive-v0/*/mcpo/main.py"))
src = open(cands[0], encoding="utf-8").read()
print(src[35000:41000])
