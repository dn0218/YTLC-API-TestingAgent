# -*- coding: utf-8 -*-
"""Pre-push credential scan (public-repo gate).

Scans staged-trackable text files for secrets: enc:v1 ciphertexts, hardcoded
cipher keys, base64-ish tokens, password-ish assignments, private IP hosts.
Honors .gitignore (via `git check-ignore` is too slow per-file; instead we
replicate the ignore rules for the big buckets and scan the rest).
"""
import io
import os
import re
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

PATTERNS = [
    ("enc-v1-ciphertext", re.compile(r"enc:v1:[A-Za-z0-9+/=]{16,}")),
    ("hardcoded-key-hex", re.compile(
        r"bytes\.fromhex\(\s*[\"'][0-9a-fA-F]{32,}[\"']\s*\)")),
    ("bearer-token", re.compile(
        r"(?i)(?:api[_-]?key|bearer)\s*[\"'=:\s]\s*[A-Za-z0-9_\-\.]{16,}")),
    ("password-assign", re.compile(
        r"(?i)(?:password|passwd|pwd)\s*[\"'=:\s]\s*[\"']?([^\"'\s,}]{6,})")),
    ("base64-token-bare", re.compile(r"^[A-Za-z0-9+/]{40,}={0,2}$")),
    ("base64-token-inline", re.compile(r"[\"'][A-Za-z0-9+/]{40,}={0,2}[\"']")),
    ("private-ip", re.compile(r"\b(?:10\.|172\.(?:1[6-9]|2\d|3[01])\.|192\.168\.)"
                              r"\d{1,3}\.\d{1,3}\b")),
]

# Directories never scanned (gitignored or binary).
SKIP_DIRS = {"_archive_phase1", ".secrets_quarantine", ".git", ".pytest_cache",
             "__pycache__", "_tools", "v26_prerollback", "v26_postrollback",
             "v26_postrollback2", "Test_7193", ".cptr", "audit_logs"}
SKIP_FILES = {".mcpo.env", "env.local", ".gitignore", "TA_template.docx",
              "ZTPD-2776_Test_Report.docx", "Default module.openapi.json",
              "rx.py"}
TEXT_EXT = (".py", ".md", ".json", ".bat", ".ps1", ".txt", ".ini", ".cfg",
            ".example", ".yml", ".yaml", ".toml")

# IP allowlist: internal lab IPs documented in env.example / reports.
IP_OK = {"10.26.128.2", "10.26.128.7", "10.26.128.13", "10.26.128.14",
         "10.25.0.0", "10.256.1.1", "127.0.0.1", "0.0.0.0", "10.26.128.32",
         "10.26.128.47", "10.26.128.48", "10.26.128.49"}


def read_text(path):
    data = open(path, "rb").read()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return None  # utf-16 binary-ish, skip
    for enc in ("utf-8-sig", "utf-8", "gbk"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return None


def iter_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for fn in filenames:
            if fn in SKIP_FILES:
                continue
            ext = os.path.splitext(fn)[1].lower()
            if ext and ext not in TEXT_EXT:
                continue
            yield os.path.join(dirpath, fn)


def main():
    hits = 0
    for path in iter_files():
        rel = os.path.relpath(path, ROOT)
        text = read_text(path)
        if not text:
            continue
        for name, pat in PATTERNS:
            for m in pat.finditer(text):
                frag = m.group(0)[:80]
                if name == "private-ip" and frag in IP_OK:
                    continue
                if name == "password-assign":
                    val = m.group(1)
                    # placeholders / examples are fine
                    if val.strip().lower() in ("", "changeme", "your-password",
                                               "***", "<password>", "...",
                                               "xxxx", "secret"):
                        continue
                    if val.startswith(("enc:v1:", "$", "{", "%")):
                        continue
                if name in ("bearer-token",):
                    if "your" in frag.lower() or "xxx" in frag.lower():
                        continue
                # locate line number
                line_no = text.count("\n", 0, m.start()) + 1
                print(f"[{name}] {rel}:{line_no}: {frag}")
                hits += 1
    print(f"\n=== scan done: {hits} suspicious fragment(s) ===")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())
