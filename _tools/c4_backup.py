# -*- coding: utf-8 -*-
"""C4 · 每日备份 (幂等键 C4.ops.v1)。

形态: schtasks 每日 03:30 调 `python -X utf8 _tools\\c4_backup.py --run`
     (任务注册器: _tools/c4_register_tasks.py; 参数: _tools/c4_ops_config.json)

备份集 (卡片验收: 知识库 / 写台账 / 依赖锁文件 / 环境文件加密备份):
  1) kb/ + INDEX.md            → zip        (RAG 知识库)
  2) stock_ledger.jsonl        → zip        (写台账, 永不清理的问责依据)
  3) DEPLOY_STATUS_LEDGER.md / DEPLOY_BASELINE_INVENTORY.md → zip (冻结快照)
  4) pip freeze 快照           → 文本       (依赖锁等价物; 本机无 uv.lock/pyproject)
  5) .mcp_proxy.env            → DPAPI 加密 (CurrentUser 作用域, 仅本机本用户可解)
     ※ DPAPI 等价物: 环境文件本体已 600 ACL(仅 User/SYSTEM/Admins); 加密件同口径。
  6) mcp_audit.jsonl 若存在    → zip        (当期审计, 轮转代一并带走)

产物: _backup/apifox_backup_YYYYMMDD.zip (+ 同名 .env.dpapi)
      manifest.jsonl 记录每日本份清单 (文件/大小/sha256)

治理红线:
  - 备份目录 _backup/ 加入 .gitignore (绝不入 git; 加密件除外也不入);
  - keep_days 保留期 + disk_cap_mb 磁盘上限 (超限先删最旧);
  - 幂等: 当日 zip 已存在且完整 → SKIP 不重做 (不重复创建备份任务产物)。
"""
import base64
import ctypes
import ctypes.wintypes
import hashlib
import json
import os
import subprocess
import sys
import time
import zipfile

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONFIG_PATH = os.path.join(ROOT, "_tools", "c4_ops_config.json")


def load_cfg():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _dpapi_encrypt(path):
    """DPAPI CurrentUser 加密 → 同目录 .env.dpapi。失败则跳过并明示。"""
    class DATA_BLOB(ctypes.Structure):
        _fields_ = [("cbData", ctypes.wintypes.DWORD),
                    ("pbData", ctypes.POINTER(ctypes.c_char))]
    buf = open(path, "rb").read()
    blob_in = DATA_BLOB(len(buf),
                        ctypes.cast(ctypes.create_string_buffer(buf),
                                    ctypes.POINTER(ctypes.c_char)))
    blob_out = DATA_BLOB()
    if not ctypes.windll.crypt32.CryptProtectData(
            ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
        return None, "CryptProtectData failed"
    out = ctypes.string_at(blob_out.pbData, blob_out.cbData)
    ctypes.windll.kernel32.LocalFree(blob_out.pbData)
    return out, None


def _dir_size_mb(path):
    total = 0
    if os.path.isfile(path):
        return os.path.getsize(path) / (1024 * 1024)
    for dirpath, _dirs, files in os.walk(path):
        for fn in files:
            try:
                total += os.path.getsize(os.path.join(dirpath, fn))
            except OSError:
                pass
    return total / (1024 * 1024)


def _enforce_limits(cfg, backup_dir):
    """keep_days 保留 + disk_cap_mb 磁盘上限 (超限删最旧, 但当日份不删)。"""
    actions = []
    if not os.path.isdir(backup_dir):
        return actions
    entries = sorted(
        [f for f in os.listdir(backup_dir) if f.startswith("apifox_backup_")],
        key=lambda fn: fn)
    today = time.strftime("%Y%m%d")
    # 1) 按保留期删旧
    cutoff = time.time() - cfg["backup"]["keep_days"] * 86400
    for fn in entries:
        if fn[14:22].isdigit() and fn[14:22] != today:
            full = os.path.join(backup_dir, fn)
            if os.path.getmtime(full) < cutoff:
                os.remove(full)
                actions.append(f"pruned(keep_days): {fn}")
    # 2) 磁盘上限 (含 .env.dpapi 伴生物一起算)
    while _dir_size_mb(backup_dir) > cfg["disk_cap_mb"]:
        dated = [f for f in sorted(os.listdir(backup_dir))
                 if f.startswith("apifox_backup_") and f[14:22] != today]
        if not dated:
            break
        victim = dated[0]
        os.remove(os.path.join(backup_dir, victim))
        actions.append(f"pruned(disk_cap): {victim}")
    return actions


def run_backup():
    cfg = load_cfg()
    bcfg = cfg["backup"]
    backup_dir = os.path.join(ROOT, bcfg["backup_dir"])
    os.makedirs(backup_dir, exist_ok=True)

    date = time.strftime("%Y%m%d")
    zip_path = os.path.join(backup_dir, f"apifox_backup_{date}.zip")
    manifest = os.path.join(backup_dir, "manifest.jsonl")

    # 幂等: 当日份已存在且非空 → SKIP
    if os.path.exists(zip_path) and os.path.getsize(zip_path) > 0:
        print(f"SKIP: backup for {date} already exists "
              f"({os.path.getsize(zip_path)} bytes) — not recreated.")
        return 0

    included = []

    # 1) 知识库 kb/ + INDEX.md
    kb_dir = os.path.join(ROOT, bcfg["kb_dir"])
    for extra in bcfg.get("kb_index_extra", []):
        p = os.path.join(ROOT, extra)
        if os.path.exists(p):
            included.append((p, extra))

    # 2) 台账 (核心问责件)
    ledger = os.path.join(ROOT, bcfg["ledger_path"])
    if os.path.exists(ledger):
        included.append((ledger, bcfg["ledger_path"]))
    # 3) 冻结快照
    for snap in bcfg.get("retention_freeze_snapshot", []):
        p = os.path.join(ROOT, snap)
        if os.path.exists(p):
            included.append((p, snap))
    # 4) 审计日志 (当期+轮转代, 存在才收)
    audit = os.path.join(ROOT, bcfg["audit_path"])
    audit_extras = []
    if os.path.exists(audit):
        audit_dir = os.path.dirname(audit)
        for fn in os.listdir(audit_dir):
            if fn.startswith("mcp_audit.jsonl"):
                full = os.path.join(audit_dir, fn)
                rel = os.path.relpath(full, ROOT)
                audit_extras.append((full, rel))

    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for dirpath, _dirs, files in os.walk(kb_dir):
            for fn in files:
                full = os.path.join(dirpath, fn)
                zf.write(full, os.path.relpath(full, ROOT))
        for full, rel in included:
            zf.write(full, rel)
        for full, rel in audit_extras:
            zf.write(full, rel)

    # 4) 依赖锁快照 (freeze 等价物)
    freeze_path = os.path.join(backup_dir, f"deps_freeze_{date}.txt")
    r = subprocess.run([sys.executable, "-m", "pip", "freeze"],
                       capture_output=True, text=True)
    with open(freeze_path, "w", encoding="utf-8") as f:
        f.write(r.stdout or "")
    with zipfile.ZipFile(zip_path, "a", zipfile.ZIP_DEFLATED) as zf:
        zf.write(freeze_path, os.path.basename(freeze_path))
    os.remove(freeze_path)

    # 5) env 加密 (DPAPI CurrentUser)
    env_path = os.path.join(ROOT, bcfg["env_file"])
    enc_path = os.path.join(backup_dir, f"apifox_backup_{date}.env.dpapi")
    enc_err = None
    if os.path.exists(env_path):
        cipher, enc_err = _dpapi_encrypt(env_path)
        if cipher is not None:
            with open(enc_path, "wb") as f:
                f.write(base64.b64encode(cipher))
        else:
            print(f"WARN: env DPAPI encrypt failed: {enc_err} "
                  f"(env 未备份; 原文件仍受 600 ACL 保护)")

    # manifest
    entry = {
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "date": date,
        "zip": os.path.basename(zip_path),
        "zip_bytes": os.path.getsize(zip_path),
        "zip_sha256": _sha256(zip_path),
        "ledger_backed_up": os.path.exists(ledger),
        "env_encrypted": os.path.exists(enc_path),
        "kb_dir": bcfg["kb_dir"],
        "freeze": "pip freeze snapshot inside zip",
    }
    with open(manifest, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")

    actions = _enforce_limits(cfg, backup_dir)
    for a in actions:
        print(a)
    print(f"backup OK: {zip_path} ({entry['zip_bytes']} bytes) "
          f"+ env.dpapi={'yes' if entry['env_encrypted'] else 'NO'}")
    return 0


def status():
    cfg = load_cfg()
    backup_dir = os.path.join(ROOT, cfg["backup"]["backup_dir"])
    print(json.dumps({
        "backup_dir": backup_dir,
        "exists": os.path.isdir(backup_dir),
        "total_mb": round(_dir_size_mb(backup_dir), 2) if os.path.isdir(backup_dir) else 0,
        "disk_cap_mb": cfg["disk_cap_mb"],
        "keep_days": cfg["backup"]["keep_days"],
        "files": sorted(os.listdir(backup_dir)) if os.path.isdir(backup_dir) else [],
    }, ensure_ascii=False, indent=1))
    return 0


def main():
    if "--status" in sys.argv:
        return status()
    if "--run" in sys.argv or len(sys.argv) == 1:
        return run_backup()
    print("usage: c4_backup.py --run | --status")
    return 1


if __name__ == "__main__":
    sys.exit(main())
