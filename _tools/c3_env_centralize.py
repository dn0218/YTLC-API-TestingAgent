# -*- coding: utf-8 -*-
"""C3 · 凭据与环境收敛: 幂等集中器 (LEDGER-C3-CREDENTIALS-CENTRAL)。

职责 (蓝本 docs/DEPLOY_TRAE_TEAM.md §4 P1 + C3 卡):
  1. 环境文件 ".mcp_proxy.env" 按缺键补齐, 绝不覆盖既有值;
     token 只在缺失时生成 (已有 → 仅存在性校验, 绝不轮换)。
  2. 审计保留参数适配多人: MCP_AUDIT_MAX_MB 50→200, ROTATE_KEEP 3→5
     (RETENTION_DAYS 30 保持; 台账 stock_ledger.jsonl 代码级豁免, 不受影响)。
     多人化默认仅在"值 == 出厂默认"时升级 (用户已改过则视为有意, 保留)。
  3. 权限 600 等价: icacls 移除继承, 仅 User/SYSTEM/Administrators。
  4. 仓库/同事端零凭据核验: git ls-files 无凭据文件名。

幂等键: C3.security.v1
重跑语义: env 逐键"保留既有值"; 审计参数仅在出厂默认时升级一次;
ACL 幂等重申; 零新文件产生 (只写既有 .mcp_proxy.env)。

红线:
  - 不碰 8000 (cptr) / 8010 (mcpo);
  - 凭据不落命令行/不回显 (只打印键名与掩码尾 4 位);
  - 本机阶段不放行任何防火墙端口 (那是 c3_firewall_guard.py 的 --apply 域)。
"""
import json
import os
import secrets
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV_PATH = os.path.join(ROOT, ".mcp_proxy.env")
MCP_ENV_PATH = os.path.join(ROOT, ".mcpo.env")
SECRETS = os.path.join(ROOT, ".secrets_quarantine", "env_extract.json")

# C3 目标键清单 (蓝本 §3.2 /etc/apifox-agent/mcp.env 的 16 键本机对应物)
C3_KEYS = [
    "MCP_PROXY_AUTH_TOKEN", "YTLC_TOKEN", "YTLC_ALLOWED_ENVS",
    "YTLC_TRUNK_BASE_URL",
    "ORACLE_HOST", "ORACLE_PORT", "ORACLE_SERVICE", "ORACLE_USER",
    "ORACLE_PASSWORD",
    "CRM_BASE_URL", "CRM_USERNAME", "CRM_PASSWORD",
    "MCP_AUDIT_RETENTION_DAYS", "MCP_AUDIT_MAX_MB", "MCP_AUDIT_ROTATE_KEEP",
    "MCP_DB_MAX_ROWS",
]
SENSITIVE = ("TOKEN", "PASSWORD", "KEY")

# 审计多人化: 出厂默认 -> 多人默认 (蓝本 §4 P3: MAX_MB=200 / KEEP=5)
AUDIT多人 = {
    "MCP_AUDIT_MAX_MB": {"factory": "50", "multi": "200"},
    "MCP_AUDIT_ROTATE_KEEP": {"factory": "3", "multi": "5"},
    # RETENTION_DAYS 30 天不动 (保留窗口语义与治理 #6 文档一致)
}


def _mask(v):
    return ("***" + v[-4:]) if v else "<empty>"


def _log(msg):
    print(msg, flush=True)


def _read_env_file(path):
    out = {}
    if not os.path.exists(path):
        return out
    for line in open(path, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            out[k.strip()] = v
    return out


def _ensure_600(path):
    """icacls 幂等: 移除继承, 只留 User/SYSTEM/Administrators (600 等价)。"""
    r1 = subprocess.run(["icacls", path, "/inheritance:r"],
                        capture_output=True, text=True)
    r2 = subprocess.run(
        ["icacls", path, "/grant:r",
         f"{os.environ.get('USERNAME', 'User')}:F", "SYSTEM:F",
         "Administrators:F"],
        capture_output=True, text=True)
    ok = r1.returncode == 0 and r2.returncode == 0
    if not ok:
        _log(f"  WARN icacls rc=({r1.returncode},{r2.returncode}) 非致命")
    # 校验: 输出不应含 BUILTIN\\Users 或 (I) 继承项
    chk = subprocess.run(["icacls", path], capture_output=True, text=True)
    s = chk.stdout or ""
    clean = "BUILTIN\\Users" not in s and "(I)" not in s
    return ok, clean, s.strip().replace("\n", " | ")


def _oracle_password_from_config():
    """DB 密码 enc:v1 密文只读平移 (不足现明文): 从 config_ocs.json 'db' 节
    取 password (enc:v1: 密文) 供 env 文件集中 — 同盘同用户同加密形态,
    OracleClient 自行解密。凭据绝不回显。"""
    try:
        cfg_path = os.path.join(ROOT, "config_ocs.json")
        if not os.path.exists(cfg_path):
            return ""
        data = json.load(open(cfg_path, encoding="utf-8"))
        pw = (data.get("db", data) or {}).get("password", "")
        return pw if isinstance(pw, str) and pw else ""
    except Exception:
        return ""


def main():
    _log("== C3 凭据与环境收敛 (C3.security.v1) ==")
    report = {"idempotency_key": "C3.security.v1", "steps": []}

    # ---------- 1) env 文件: 缺键补齐, 绝不覆盖 ----------
    env = _read_env_file(ENV_PATH)
    mcpo = _read_env_file(MCP_ENV_PATH)
    sq = {}
    if os.path.exists(SECRETS):
        try:
            sq = json.load(open(SECRETS, encoding="utf-8"))
        except Exception:
            sq = {}

    def fill(key, value, source):
        if key in env and env[key]:
            _log(f"  env = {key} 保留既有值 (不覆盖) [{_mask(env[key]) if any(s in key for s in SENSITIVE) else env[key]}]")
            return "kept"
        if value:
            env[key] = value
            _log(f"  env + {key} <- {source}")
            return "filled"
        _log(f"  env ? {key} 无来源 (留空, 不虚构)")
        return "missing"

    fill("MCP_PROXY_AUTH_TOKEN",
         env.get("MCP_PROXY_AUTH_TOKEN") or mcpo.get("MCPO_API_KEY") or "",
         "MCPO_API_KEY (既有共享, 绝不轮换)")
    fill("YTLC_TOKEN", mcpo.get("YTLC_TOKEN") or sq.get("YTLC_TOKEN", ""),
         ".mcpo.env")
    fill("YTLC_ALLOWED_ENVS", "TRUNK,PREPROD", "治理 #1 默认")
    fill("YTLC_TRUNK_BASE_URL",
         mcpo.get("YTLC_TRUNK_BASE_URL",
                  "http://10.26.128.14:9097/api/transferRest"), ".mcpo.env")
    fill("ORACLE_HOST", mcpo.get("ORACLE_HOST", "10.26.128.2"), ".mcpo.env")
    fill("ORACLE_PORT", mcpo.get("ORACLE_PORT", "11521"), ".mcpo.env")
    fill("ORACLE_SERVICE", mcpo.get("ORACLE_SERVICE", "cc"), ".mcpo.env")
    fill("ORACLE_USER", mcpo.get("ORACLE_USER", "cc"), ".mcpo.env")
    fill("ORACLE_PASSWORD",
         mcpo.get("ORACLE_PASSWORD")
         or _oracle_password_from_config(),
         "config_ocs.json db.password (enc:v1 密文平移, 不回显)")
    fill("CRM_BASE_URL", mcpo.get("CRM_BASE_URL",
                                  "http://10.26.128.13:9110"), ".mcpo.env")
    fill("CRM_USERNAME", mcpo.get("CRM_USERNAME", ""), ".mcpo.env")
    fill("CRM_PASSWORD", mcpo.get("CRM_PASSWORD", ""), ".mcpo.env")

    # token 缺失时才生成 (幂等: 已有则只校验存在性)
    if not env.get("MCP_PROXY_AUTH_TOKEN"):
        env["MCP_PROXY_AUTH_TOKEN"] = secrets.token_urlsafe(32)
        _log("  env + MCP_PROXY_AUTH_TOKEN <- 新生成 (缺失时才生成)")
        report["steps"].append("token_generated")
    else:
        report["steps"].append("token_kept")

    # ---------- 2) 审计保留参数: 多人化 (仅出厂默认时升级) ----------
    for key, spec in AUDIT多人.items():
        cur = env.get(key, "")
        if cur == spec["factory"]:
            env[key] = spec["multi"]
            _log(f"  env ↑ {key}: {spec['factory']} -> {spec['multi']} "
                 "(多人量级; 出厂默认才升级)")
            report["steps"].append(f"{key}_upgraded")
        elif cur == spec["multi"]:
            _log(f"  env = {key} 已是多人值 {cur}")
        elif cur:
            _log(f"  env = {key} 用户自定义 {cur} (保留, 不覆盖)")
        else:
            env[key] = spec["multi"]
            _log(f"  env + {key} <- {spec['multi']} (多人默认)")
            report["steps"].append(f"{key}_set")

    fill("MCP_AUDIT_RETENTION_DAYS", "30", "治理 #6 默认")
    fill("MCP_DB_MAX_ROWS", "100", "治理默认")

    # ---------- 3) 写盘 + 600 权限 ----------
    missing_keys = [k for k in C3_KEYS if k not in env]
    with open(ENV_PATH, "w", encoding="utf-8") as f:
        for k, v in env.items():
            f.write(f"{k}={v}\n")
    acl_ok, acl_clean, acl_show = _ensure_600(ENV_PATH)
    _log(f"env file: {ENV_PATH} [keys={len(env)}/{len(C3_KEYS)} 目标形]")
    if missing_keys:
        _log(f"  NOTE 缺键 (来源无值, 未虚构): {missing_keys}")
    _log(f"  ACL(600等价): ok={acl_ok} clean={acl_clean}")
    report["env_keys"] = len(env)
    report["env_missing_keys"] = missing_keys
    report["acl_600"] = bool(acl_ok and acl_clean)
    report["acl_detail"] = acl_show

    # ---------- 4) 仓库零凭据核验 ----------
    r = subprocess.run(["git", "ls-files"], capture_output=True, text=True,
                       cwd=ROOT)
    tracked = set((r.stdout or "").split())
    cred_names = {".mcpo.env", ".mcp_proxy.env", "config_ocs.json",
                  "config_preprod.json", "apifox_credential.txt"}
    leaked = cred_names & tracked
    _log(f"git ls-files 凭据命中: {sorted(leaked) if leaked else '无 ✅'}")
    report["repo_zero_credentials"] = not leaked
    report["leaked_files"] = sorted(leaked)

    out_path = os.path.join(ROOT, "_tools", "c3_centralize_result.json")
    json.dump(report, open(out_path, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    _log(f"result -> {out_path}")

    rc = 0 if (report["repo_zero_credentials"] and acl_ok) else 1
    _log(f"== C3 集中器完成 rc={rc} ==")
    return rc


if __name__ == "__main__":
    sys.exit(main())
