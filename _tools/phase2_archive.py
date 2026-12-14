# -*- coding: utf-8 -*-
"""Phase 2 Step 1.1 — archive phase-1 process files into _archive_phase1/.

Read-only wrt knowledge: moves (never deletes) files listed in
_tools/phase2_archive_list.json into _archive_phase1/<group>/, then
generates _archive_phase1/MANIFEST.md with per-file metadata.

Sensitive credentials are NOT moved here — they are quarantined by
_tools/phase2_quarantine.py (kept in .secrets_quarantine/).
"""
import hashlib
import io
import json
import os
import shutil
import sys

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARCHIVE = os.path.join(ROOT, "_archive_phase1")
LIST_PATH = os.path.join(ROOT, "_tools", "phase2_archive_list.json")


def md5_of_file(path, chunk=1 << 20):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(chunk), b""):
            h.update(block)
    return h.hexdigest()


def main(dry_run=False):
    spec = json.load(open(LIST_PATH, encoding="utf-8"))
    groups = spec["groups"]
    manifest = {
        "generated_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
        "principle": "move-only archive (no deletion); original paths recorded",
        "groups": [],
    }
    total_bytes = 0
    moved = missing = 0
    for group_name, rel_paths in groups.items():
        dest_dir = os.path.join(ARCHIVE, group_name)
        entries = []
        for rel in rel_paths:
            src = os.path.join(ROOT, rel)
            if not os.path.exists(src):
                missing += 1
                entries.append({"path": rel, "status": "missing"})
                continue
            size = os.path.getsize(src)
            digest = md5_of_file(src) if size < 8 * 1024 * 1024 else "(large-file, md5 skipped)"
            entry = {
                "path": rel,
                "size_bytes": size,
                "md5": digest,
                "status": "dry-run" if dry_run else "moved",
            }
            if dry_run:
                moved += 1
                total_bytes += size
            if not dry_run:
                os.makedirs(dest_dir, exist_ok=True)
                dest = os.path.join(dest_dir, os.path.basename(rel))
                if os.path.exists(dest):
                    # collision-safe: never overwrite existing archive content
                    base, ext = os.path.splitext(os.path.basename(rel))
                    dest = os.path.join(dest_dir, f"{base}__dup{ext}")
                shutil.move(src, dest)
                moved += 1
                total_bytes += size
            entries.append(entry)
        manifest["groups"].append({"group": group_name, "items": entries})
    manifest["totals"] = {"files_processed": moved, "missing": missing,
                          "bytes_moved": total_bytes}
    if not dry_run:
        with open(os.path.join(ARCHIVE, "MANIFEST.md"), "w", encoding="utf-8") as f:
            f.write("# _archive_phase1/MANIFEST.md — Phase 1 过程文件归档清单\n\n")
            f.write(f"- 生成时间: {manifest['generated_at']}\n")
            f.write(f"- 原则: {manifest['principle']}\n")
            f.write(f"- 归档文件数: {moved}  缺失: {missing}  体积: "
                    f"{total_bytes / 1024 / 1024:.2f} MB\n\n")
            f.write("> 敏感凭证文件未入本归档 — 见 `.secrets_quarantine/QUARANTINE_MANIFEST.md`。\n\n")
            for g in manifest["groups"]:
                f.write(f"## 分组 `{g['group']}`\n\n")
                f.write("| 原路径 | 体积(B) | md5 | 状态 |\n|---|---|---|---|\n")
                for e in g["items"]:
                    f.write(f"| `{e['path']}` | {e.get('size_bytes', '-')} | "
                            f"{e.get('md5', '-')} | {e.get('status', '-')} |\n")
                f.write("\n")
    else:
        print("[dry-run] would move", moved, "files;", missing, "missing")
    print("done:", "dry-run" if dry_run else "archived",
          "moved=", moved, "missing=", missing,
          "bytes=", total_bytes)


if __name__ == "__main__":
    main(dry_run="--dry-run" in sys.argv)
