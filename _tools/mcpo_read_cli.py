# -*- coding: utf-8 -*-
"""读 mcpo __init__.py 中 --env/--env-path 完整解析段与 launch 逻辑。"""
import glob
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
cache = os.path.expandvars(r"%LOCALAPPDATA%\uv\cache")
cands = sorted(glob.glob(cache + "/archive-v0/*/mcpo/__init__.py"))
src = open(cands[-1], encoding="utf-8").read()
print("file:", cands[-1], "len:", len(src))

# env 解析段
m = re.search(r"if env:.*?env_path.*?load_dotenv.*?\n\n", src, re.S)
print("=== env parse block ===")
print(m.group(0)[:900] if m else "n/a")

# launch: config path 处理
m2 = re.search(r"if config:.*?(?=if name|else:|launch)", src, re.S)
print("=== config handling (excerpt) ===")
print(m2.group(0)[:900] if m2 else "n/a")

# argparse 风格尾部
m3 = re.search(r"def main\(.*?\Z", src, re.S)
print("=== def main tail ===")
print(m3.group(0)[:1200] if m3 else "n/a")
