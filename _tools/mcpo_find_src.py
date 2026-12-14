# -*- coding: utf-8 -*-
"""探查 uv 缓存中 mcpo 包源码: 找 config 格式与 command/args/env 结构。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")

# wide net
pats = [
    cache + "/**/mcpo/__init__.py",
    cache + "/**/mcpo/*.py",
    os.path.expanduser("~/.local/share/uv/**/mcpo/*.py"),
]
seen = set()
for p in pats:
    for f in glob.glob(p, recursive=True)[:20]:
        if f not in seen:
            seen.add(f)
            print("FOUND:", f)

# also: uv tool run env — mcpo could be cached under tools dir
tools_dir = os.path.expanduser("~/.local/share/uv/tools")
if os.path.isdir(tools_dir):
    for d in os.listdir(tools_dir):
        print("uv tool:", d)

if seen:
    pkg_dir = os.path.dirname(sorted(seen)[0])
    init = os.path.join(pkg_dir, "__init__.py")
    src = open(init, encoding="utf-8").read()
    mv = re.search(r'__version__\s*=\s*"([^"]+)"', src)
    print("mcpo version:", mv.group(1) if mv else "?")
    # find the entrypoint python file
    for cand in ("__main__.py", "main.py", "cli.py", "app.py", "run.py",
                 "manager.py", "models.py"):
        fp = os.path.join(pkg_dir, cand)
        if os.path.exists(fp):
            print(f"--- {cand} ({os.path.getsize(fp)}B) head ---")
            print(open(fp, encoding="utf-8").read()[:1200])
            print("......")
