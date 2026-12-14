# -*- coding: utf-8 -*-
"""读 mcpo main.py 中 env 处理逻辑: env file 加载与子进程 env 传递。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
hits = sorted(glob.glob(cache + "/archive-v0/*/site-packages/mcpo/main.py")) \
    or sorted(glob.glob(cache + "/archive-v0/*/mcpo/main.py"))
src = open(hits[-1], encoding="utf-8").read()

# env file loading
for pat in (r"def load_env_file.*?(?=\ndef |\Z)",
            r"env_path.*?(?=\n\n)", r"--env-path.*?(?=\n)"):
    for m in re.finditer(pat, src, re.S):
        print(f"=== {pat[:25]} ===")
        print(m.group(0)[:1200])
        print()

# subprocess env passing
m = re.search(r"StdioServerParameters\([^)]{0,400}", src, re.S)
print("=== StdioServerParameters call ===")
print(m.group(0) if m else "not found")
print()
m2 = re.search(r"def get_mcpo_env.{0,800}", src, re.S)
print(m2.group(0) if m2 else "get_mcpo_env not found")
