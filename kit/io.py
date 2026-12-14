# -*- coding: utf-8 -*-
"""kit.io - line viewer + file dumper (收编自 _tools/_sed.py / _dump_reports*.py).

历史痛点: 长 ASCII 报文 / GBK 编码报告 / shared_brain.md 直接整读会把
上下文窗口撑爆。统一走这里: 行号窗口查看 + 一次性转存, 永不整量回显。
"""
import io
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# candidate encodings, first one that decodes wins (project files are
# utf-8 / utf-8-sig / utf-16 / gbk mixed - see _dump_reports.py history)
_ENCODINGS = ("utf-8-sig", "utf-8", "utf-16", "gbk")


def _read_text(filepath):
    raw = open(filepath, "rb").read()
    for enc in _ENCODINGS:
        try:
            return raw.decode(enc), enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return raw.decode("utf-8", errors="replace"), "utf-8(replace)"


# ------------------------------------------------- 行号查看器 (was _sed.py)
def view_lines(filepath, start=1, end=None):
    """Print lines [start, end] of a text file with line numbers.

    Mirrors the CLI:  python _sed.py <file> <start> <end>
    (1-indexed, inclusive; end=None -> start+200).

    Returns the selected lines as a list (so callers can further truncate).
    NOTE: caller is responsible for re-truncating before echoing into chat.
    """
    if filepath and not os.path.isabs(filepath):
        filepath = os.path.join(ROOT_DIR, filepath)
    text, enc = _read_text(filepath)
    lines = text.splitlines()
    start = max(1, int(start))
    end = int(end) if end else start + 200
    sel = lines[start - 1:end]
    print("[kit.io] %s  ENC=%s  showing lines %d-%d of %d"
          % (os.path.basename(filepath), enc, start, min(end, len(lines)),
             len(lines)))
    for i, ln in enumerate(sel, start):
        print("%4d| %s" % (i, ln))
    return sel


# ------------------------------------------------- 文件转存器 (was _dump_reports.py)
def dump_to_file(content, out_path, append=False):
    """Write `content` (str/bytes/iterable-of-lines) to out_path as UTF-8.

    This is the OPPOSITE of view_lines: big payloads go to disk, only a
    short confirmation is printed - never echo the full content to chat.

    Returns (out_path, bytes_written).
    """
    if out_path and not os.path.isabs(out_path):
        out_path = os.path.join(ROOT_DIR, out_path)
    d = os.path.dirname(out_path)
    if d and not os.path.isdir(d):
        os.makedirs(d)
    if isinstance(content, bytes):
        data = content
    elif isinstance(content, str):
        data = content.encode("utf-8")
    else:                                       # iterable of lines
        data = "\n".join(str(x) for x in content).encode("utf-8")
    mode = "ab" if append else "wb"
    with io.open(out_path, mode) as f:
        f.write(data)
    print("[kit.io] dumped %d bytes -> %s" % (len(data), out_path))
    return out_path, len(data)


def dump_reports(files, out_path):
    """Concatenate multiple text files into one UTF-8 dump (legacy flow).

    files: list of paths; each file is prefixed with a === FILE: ... banner.
    """
    chunks = []
    for fp in files:
        if fp and not os.path.isabs(fp):
            fp = os.path.join(ROOT_DIR, fp)
        txt, enc = _read_text(fp)
        chunks.append("=" * 15 + " FILE: %s  ENC=%s  LEN=%d "
                      % (fp, enc, len(txt)) + "=" * 15)
        chunks.append(txt)
        chunks.append("")
    return dump_to_file("\n".join(chunks), out_path)
