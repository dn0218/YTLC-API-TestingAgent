# -*- coding: utf-8 -*-
"""读 mcpo __init__.py 全文（CLI 尾段：config/name/server_type 分支与 launch 调用）。"""
import glob
import os
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
cands = sorted(glob.glob(cache + "/archive-v0/*/mcpo/__init__.py"))
src = open(cands[-1], encoding="utf-8").read()
print(src[3000:])
