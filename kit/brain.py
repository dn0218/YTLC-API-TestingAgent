# -*- coding: utf-8 -*-
"""kit.brain - shared memory appenders (append-ONLY, never overwrite).

shared_brain.md  -> 跨 Agent 的经验库 (避坑/处方/勘误), 只追加不修改
task_progress.md -> 用例状态看板, 只追加不修改

铁律: 必须用 with open(..., 'a', encoding='utf-8') 追加, 绝不能覆盖。
多 Agent 可能同时写入 -> 文件锁; Windows 上无 fcntl, 用 msvcrt 降级实现。
"""
import datetime as _dt
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BRAIN_PATH = os.path.join(ROOT_DIR, "shared_brain.md")
PROGRESS_PATH = os.path.join(ROOT_DIR, "task_progress.md")

# ------------------------------------------------------------ file locking
try:                                            # POSIX
    import fcntl as _fcntl
except ImportError:                             # Windows
    _fcntl = None
    try:
        import msvcrt as _msvcrt
    except ImportError:
        _msvcrt = None


class _FileLock(object):
    """Cross-platform advisory lock on a sidecar `<target>.lock` file.

    Locking the DATA file itself is unsafe on Windows: a byte-range lock at
    EOF makes any other handle's append-write into that region fail with
    PermissionError. A sidecar lock file keeps the data file 100% untouched
    (readers are never blocked either).
    fcntl.flock on POSIX / msvcrt.locking on Windows.
    """

    def __init__(self, target_path):
        self._path = target_path + ".lock"
        self._fh = None

    def __enter__(self):
        self._fh = open(self._path, "a+b")
        if _fcntl is not None:
            _fcntl.flock(self._fh.fileno(), _fcntl.LOCK_EX)
        elif _msvcrt is not None:
            self._fh.seek(0)
            _msvcrt.locking(self._fh.fileno(), _msvcrt.LK_LOCK, 1)
        return self

    def __exit__(self, exc_type, exc, tb):
        try:
            if _fcntl is not None:
                _fcntl.flock(self._fh.fileno(), _fcntl.LOCK_UN)
            elif _msvcrt is not None:
                try:
                    self._fh.seek(0)
                    _msvcrt.locking(self._fh.fileno(), _msvcrt.LK_UNLCK, 1)
                except OSError:
                    pass
        finally:
            self._fh.close()
            self._fh = None
        return False


def _append(path, text):
    """Append text under an exclusive lock; never truncate the file."""
    payload = text if text.endswith("\n") else text + "\n"
    with _FileLock(path):
        # mode "a" is append-only by OS guarantee: the file offset always
        # seeks to EOF before each write -> existing content is never clobbered
        with open(path, "a", encoding="utf-8") as f:
            f.write(payload)
            f.flush()
            os.fsync(f.fileno())
    return os.path.getsize(path)


# ------------------------------------------------------------ public API
def append_brain(title, body):
    """Append a knowledge block to shared_brain.md (append-only).

    Args:
        title: section heading, e.g. "[TC-06] ✅ recharge 成功处方"
        body:  multi-line content (bullet points, request/response 片段...)

    Returns: new file size in bytes.
    """
    ts = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    block = "\n---\n\n## %s\n\n[记录时间 %s]\n\n%s\n" % (title, ts, body)
    return _append(BRAIN_PATH, block)


def update_progress(tc_id, status, notes=""):
    """Append a status line for a test case to task_progress.md (append-only).

    Args:
        tc_id:  test case id, e.g. "TC-05"
        status: e.g. "PASS" / "FAILED" / "BLOCKED-环境数据双缺陷"
        notes:  optional one-line detail (report path, order no, 根因...)

    Returns: new file size in bytes.
    """
    ts = _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    block = "\n- [%s] %s -> %s %s\n" % (ts, tc_id, status,
                                        ("| " + notes) if notes else "")
    return _append(PROGRESS_PATH, block)


def read_brain(limit=None):
    """Read shared_brain.md tail (for agents bootstrapping context)."""
    with open(BRAIN_PATH, encoding="utf-8", errors="replace") as f:
        data = f.read()
    return data if limit is None else data[-limit:]


def read_progress(limit=None):
    """Read task_progress.md tail."""
    with open(PROGRESS_PATH, encoding="utf-8", errors="replace") as f:
        data = f.read()
    return data if limit is None else data[-limit:]
