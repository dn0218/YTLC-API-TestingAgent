# -*- coding: utf-8 -*-
"""找 mcpo CLI 中 --env / --env-path 的解析实现。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
cands = sorted(glob.glob(cache + "/archive-v0/*/site-packages/mcpo")) + \
    sorted(glob.glob(cache + "/archive-v0/*/mcpo"))
if not cands:
    sys.exit("mcpo package dir not found")
base = os.path.dirname(cands[0]) if "site-packages" not in cands[0] \
    else cands[0]
if not os.path.isdir(os.path.join(base, "main.py")):
    base = os.path.dirname(cands[0])
print("pkg:", base)
for f in sorted(glob.glob(base + "/**/*.py", recursive=True)):
    src = open(f, encoding="utf-8", errors="replace").read()
    if "env_path" in src or "env-path" in src:
        print("== file with env_path:", os.path.relpath(f, base))
        for m in re.finditer(r".{0,80}env_path.{0,200}", src, re.S):
            print("   ", m.group(0).replace("\n", " ⏎ ")[:260])
            print()
