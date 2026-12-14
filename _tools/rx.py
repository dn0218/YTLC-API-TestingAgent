# -*- coding: utf-8 -*-
"""Encoding-adaptive file reader for cmd console (Phase 2 recon helper)."""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


def read_any(path):
    data = open(path, "rb").read()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16")
    for enc in ("utf-8", "gbk", "latin-1"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


if __name__ == "__main__":
    start = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    end = int(sys.argv[3]) if len(sys.argv) > 3 else 10 ** 9
    txt = read_any(sys.argv[1])
    lines = txt.splitlines()
    print(f"### {sys.argv[1]}  lines={len(lines)}")
    for i, l in enumerate(lines[start:end], start=start + 1):
        print(f"{i:4d}| {l}")
