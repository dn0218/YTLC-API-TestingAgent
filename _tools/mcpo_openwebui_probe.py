# -*- coding: utf-8 -*-
"""OpenWebUI 形态探测: 本机/常见端口/远端配置痕迹。"""
import glob
import os
import re
import socket
import sys
import urllib.request

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 1. 端口探测（本机常见 OpenWebUI 端口）
for port in (3000, 8080, 8081, 3001, 5173):
    s = socket.socket()
    s.settimeout(0.5)
    try:
        s.connect(("127.0.0.1", port))
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/config",
                                        timeout=3) as r:
                body = r.read()[:200]
                print(f"port {port}: HTTP {r.status} {body[:120]}")
        except Exception as e:
            print(f"port {port}: open but {type(e).__name__}")
    except OSError:
        pass
    finally:
        s.close()
print("port scan done (3000/8080/8081/3001/5173)")

# 2. 配置痕迹: openwebui 相关文件
pats = [
    os.path.expanduser("~/.config/openwebui/**"),
    os.path.expanduser("~/open-webui/**"),
    ROOT + "/**/openwebui*",
    ROOT + "/**/open_webui*",
]
for p in pats:
    for f in glob.glob(p, recursive=True)[:5]:
        print("found:", f)

# 3. pip 包
try:
    import importlib.util
    print("open-webui pkg:", importlib.util.find_spec("open_webui") is not None)
except Exception as e:
    print("pkg check fail:", e)

# 4. docker CLI
import subprocess
r = subprocess.run(["where", "docker"], capture_output=True, text=True)
print("docker CLI:", r.stdout.strip() or "not installed")
