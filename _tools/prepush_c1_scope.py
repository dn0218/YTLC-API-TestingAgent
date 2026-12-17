# -*- coding: utf-8 -*-
"""C1 触碰面 prepush 定扫: 对本次交付触碰的文件跑凭据指纹扫描。
对照 _tools/prepush_scan.py 全库命中均为 C0 基线既有(报告/示例/enc:v1 标记)。"""
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
FILES = ["mcp_server/server.py", "tests/test_phase2.py",
         "_tools/mcpo_restart_c1.py", "_tools/mcpo_e2e.py",
         "kb/README.md", "DEPLOY_STATUS_LEDGER.md"]
PATTERNS = [
    (re.compile(r"[A-Za-z0-9+/]{30,}={0,2}"), "base64-like-token"),
    (re.compile(r"(?i)\bpassword\b\s*[:=]\s*(?!<)[^\s]+"), "password-assign"),
    (re.compile(r"enc:v1:"), "enc-v1-ciphertext"),
    (re.compile(r"(?i)(secret|token)\s*[:=]\s*['\"][A-Za-z0-9]{16,}"), "secret-literal"),
]

bad = 0
for f in FILES:
    text = open(f, encoding="utf-8").read()
    for pat, kind in PATTERNS:
        for m in pat.finditer(text):
            line = text[:m.start()].count("\n") + 1
            print(f"[{kind}] {f}:{line}: {m.group(0)[:60]}")
            bad += 1
print(f"\nC1 scope scan: {bad} suspicious hits across {len(FILES)} files")
sys.exit(1 if bad else 0)
