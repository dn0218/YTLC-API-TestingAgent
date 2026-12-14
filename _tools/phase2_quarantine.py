# -*- coding: utf-8 -*-
"""Phase 2 Step 1.2 — credential quarantine.

Actions (move-only / in-place with verified round-trip):
1. config_ocs.json / config_preprod.json : db.password plaintext -> enc:v1:
   (verified encrypt->decrypt round-trip before writing; algorithm reuses
   oracle_conn_kit's own crypto so kit.db keeps working unchanged).
2. apifocredential + Apifox env export (YTLC-BETA.json, embedded live token)
   -> moved to .secrets_quarantine/ (gitignored, outside normal scan paths).
3. Extracted secrets collected into .secrets_quarantine/env_extract.json
   (single restricted local config source for env-var loading).
4. kit/api.py : hardcoded TOKEN literal removed (patched separately); auth
   now = env var YTLC_TOKEN, fallback to restricted env_extract.json.

Nothing is deleted. Every move is logged to
.secrets_quarantine/QUARANTINE_MANIFEST.md
"""
import io
import json
import os
import shutil
import sys
from datetime import datetime

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
QDIR = os.path.join(ROOT, ".secrets_quarantine")
sys.path.insert(0, ROOT)

from oracle_conn_kit.oracle_conn import decrypt_value, encrypt_value  # noqa: E402

LOG = []


def log(msg):
    print(msg)
    LOG.append(msg)


def encrypt_config(path):
    """Replace plaintext db.password with enc:v1: (round-trip verified)."""
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for section in ("db", "crm_db"):
        pw = data.get(section, {}).get("password")
        if pw and not pw.startswith("enc:v1:"):
            enc = encrypt_value(pw)
            assert decrypt_value(enc) == pw, "round-trip failed"
            data[section]["password"] = enc
            log(f"[enc] {os.path.basename(path)}:{section}.password -> enc:v1: "
                f"(round-trip OK, {len(pw)} chars)")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=4)


def read_apifox_creds():
    txt = open(os.path.join(ROOT, "apifox_credential.txt"),
               encoding="utf-8", errors="replace").read()
    token = projid = None
    for line in txt.splitlines():
        if line.lower().startswith("token"):
            token = line.split(":", 1)[1].strip()
        elif line.lower().startswith("projectid"):
            projid = line.split(":", 1)[1].strip()
    return token, projid


def main():
    os.makedirs(QDIR, exist_ok=True)

    # ---- 1. encrypt DB passwords in both configs ------------------------
    for name in ("config_ocs.json", "config_preprod.json"):
        encrypt_config(os.path.join(ROOT, name))

    # ---- 2. collect extracted secrets into restricted env file ----------
    ytlc_token = None
    try:
        apifox_env = json.load(open(os.path.join(ROOT, "YTLC-BETA.json"),
                                    encoding="utf-8"))
        for var in apifox_env["environments"][0]["variables"]:
            if var["name"] == "token":
                ytlc_token = var["value"]
    except Exception as e:  # file may already be moved (idempotent rerun)
        log(f"[info] YTLC-BETA.json not readable here ({e}); skip token re-extract")
    apifox_token, apifox_proj = None, None
    if os.path.exists(os.path.join(ROOT, "apifox_credential.txt")):
        apifox_token, apifox_proj = read_apifox_creds()

    env_extract_path = os.path.join(QDIR, "env_extract.json")
    env_extract = {}
    if os.path.exists(env_extract_path):
        env_extract = json.load(open(env_extract_path, encoding="utf-8"))
    if ytlc_token:
        env_extract["YTLC_TOKEN"] = ytlc_token
    if apifox_token:
        env_extract["APIFOX_TOKEN"] = apifox_token
    if apifox_proj:
        env_extract["APIFOX_PROJECT_ID"] = apifox_proj
    db_pw = json.load(open(os.path.join(ROOT, "config_ocs.json"),
                           encoding="utf-8")).get("db", {}).get("password")
    if db_pw and not db_pw.startswith("enc:v1:"):
        env_extract["ORACLE_PASSWORD"] = db_pw
    env_extract["_NOTE"] = ("RESTRICTED: gitignored secrets extracted in Phase 2 "
                            "quarantine. Load via env vars (see .env.example). "
                            "Do NOT copy back into code/config. Rotate if leaked.")
    with open(env_extract_path, "w", encoding="utf-8") as f:
        json.dump(env_extract, f, ensure_ascii=False, indent=2)
    log(f"[env] .secrets_quarantine/env_extract.json keys: "
        f"{[k for k in env_extract if not k.startswith('_')]}")

    # ---- 3. move credential files out of normal scan paths ---------------
    moves = [
        ("apifox_credential.txt", "apifox_credential.txt"),
        ("YTLC-BETA.json", "YTLC-BETA.apifox_env_export.json"),
    ]
    for src_rel, dst_rel in moves:
        src = os.path.join(ROOT, src_rel)
        dst = os.path.join(QDIR, dst_rel)
        if os.path.exists(src):
            shutil.move(src, dst)
            log(f"[move] {src_rel} -> .secrets_quarantine/{dst_rel}")
        else:
            log(f"[skip] {src_rel} (already moved)")

    # ---- 4. manifest ------------------------------------------------------
    with open(os.path.join(QDIR, "QUARANTINE_MANIFEST.md"), "w",
              encoding="utf-8") as f:
        f.write("# .secrets_quarantine/ — Phase 2 凭证隔离清单\n\n")
        f.write(f"- 生成时间: {datetime.now().isoformat(timespec='seconds')}\n")
        f.write("- 本目录已列入 `.gitignore`，禁止提交/进入常规索引扫描。\n")
        f.write("- 恢复方式：将 `env_extract.json` 的键加载为环境变量"
                "（见根目录 `.env.example`），或在密钥库重建后删除本目录。\n\n")
        f.write("## 处置记录\n\n| 动作 | 对象 | 去向 |\n|---|---|---|\n")
        f.write("| 加密 | config_ocs.json db/crm_db password | enc:v1: 就地替换（往返验证） |\n")
        f.write("| 加密 | config_preprod.json db/crm_db password | enc:v1: 就地替换（往返验证） |\n")
        f.write("| 迁移 | apifox_credential.txt | .secrets_quarantine/apifox_credential.txt |\n")
        f.write("| 迁移 | YTLC-BETA.json（内嵌活 token） | .secrets_quarantine/YTLC-BETA.apifox_env_export.json |\n")
        f.write("| 剥离 | kit/api.py 硬编码 TOKEN | 改为 env YTLC_TOKEN（受限回退 env_extract.json） |\n")
        f.write("| 归档 | 39.7MB HAR + token 抓包 | _archive_phase1/10_har_captures/（gitignored） |\n")
        f.write("\n## 执行日志\n\n```\n")
        f.write("\n".join(LOG))
        f.write("\n```\n")
        f.write("\n## 待人工确认\n\n- APIFOX_TOKEN 建议轮换（已长期落盘明文）。\n")
        f.write("- CRM_PASSWORD 从未落盘（仅存在于运行环境变量），无需迁移。\n")
        f.write("- 39.7MB HAR 的最终销毁（含登录流量）需数据负责人批准。\n")
    print("[done] quarantine complete")


if __name__ == "__main__":
    main()
