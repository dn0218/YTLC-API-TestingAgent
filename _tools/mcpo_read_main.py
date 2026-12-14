# -*- coding: utf-8 -*-
"""从 uv 缓存读 mcpo main.py 的 config 加载逻辑与 server 配置结构。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
hits = sorted(glob.glob(cache + "/archive-v0/*/site-packages/mcpo/main.py"))
if not hits:
    hits = sorted(glob.glob(cache + "/archive-v0/*/mcpo/main.py"))
print("file:", hits[-1])
src = open(hits[-1], encoding="utf-8").read()

for pat in (r"def load_config.*?(?=\ndef |\Z)", r"MCPServerSettings.*?(?=\nclass |\Z)",
            r'class MCPServerSettings.*?(?=\nclass |\Z)'):
    m = re.search(pat, src, re.S)
    if m:
        print(f"=== {pat[:30]} ===")
        print(m.group(0)[:2600])
        print()

# 找 cwd 支持
for kw in ("cwd", "workdir", "directory"):
    for m in re.finditer(rf".{{0,60}}\b{kw}\b.{{0,60}}", src):
        print(f"[{kw}]", m.group(0).replace("\n", " ")[:130])
