# 治理规则（Phase 3，7 条拍板）

> 权威出处：`PHASE3_GOVERNANCE_DECISIONS.md`（2026-12-11 生效）
> 全部已落地为**代码级强制**（非文档约定）；与 Phase 2 文档冲突处以本规则为准。

## #1 环境白名单 + 商用网段硬拦截

- 白名单 `YTLC_ALLOWED_ENVS` 默认 **TRUNK,PREPROD**；未知/越权环境显式拒绝。
- **`10.25.0.0/16` 商用/生产网段五层拦截**：HTTP base_url / 工具参数值 / path / CRM 主机 / DB 主机（`_guard_db_host` 防配置漂移）。命中即 `ok=false`，**零网络请求**。
- 识别逻辑（`is_commercial_target`）：接受裸 IPv4 或 URL；四段整型校验 0–255（`10.256.1.1` 不误判）；域名不误判。
- `YTLC_PREPROD_BASE_URL` 未配置 → 显式拒绝（不静默回退）。
- 默认环境兜底 = TRUNK。

## #2 写操作分级确认

| 级别 | 工具 | 规则 |
|---|---|---|
| 强制二次确认（不可免） | `baseline_restore` / `stock_mirror_ops` 高影响动作 / 金额 >1000000 分 | 永远 `confirmed=true` 才执行 |
| 按需免确认 | `config_toggle_evict`（幂等可逆开关） | 需 env `YTLC_AUTOCONFIRM_LOW_RISK=1` 显式开启 |

预览机制全量保留：未确认只返回 before/after 快照与三步计划，不触 DB/HTTP。

## #3 凭据与 HAR

- 凭据仅两来源：**环境变量** 或 gitignored `.secrets_quarantine/`；禁止明文硬编码或回显（`redact.py` 出口强制）。
- 39.7MB HAR 不入检索语料、不进常规脚本；`.gitignore` 全覆盖。
- 连接配置真实文件（enc:v1 密文）不入库——密文与解密密钥（`oracle_conn_kit` 内置）同库等于明文；只入库 example 模板。

## #4 shared_brain append-only

原文冻结为审计底稿；稳定知识以 `kb/` 派生层为准（Phase 2 已落地）。

## #5 冲突口径

以最新通过的回归断言/实证为准；冲突登记 `kb/rules/conflict_register.md`（C1~C7 已裁决，续记 C8+）。

## #6 固定 stdio + 日志保留

- `main()` 不提供 `--http` 分叉；stdio 协议通道 stdout 零非协议输出（mcp 2.x SDK 自管 fd0/1）。
- 审计保留策略：`MCP_AUDIT_RETENTION_DAYS=30` / `MCP_AUDIT_MAX_MB=50` / `MCP_AUDIT_ROTATE_KEEP=3`；append 懒执行（大小每查、按龄每 100 条）。
- **`stock_ledger.jsonl` 台账永不清理/轮转**（问责还原依据）。

## #7 回归门禁

任何改动后 `python -m pytest tests/test_phase2.py tests/test_phase3.py` 全绿方可交付；工具行为变更另跑 live 冒烟（`MCP_LIVE=1`）。

## 推送纪律（公开仓库追加）

推送前 `_tools/prepush_scan.py` 零命中：enc:v1 密文 / 硬编码密钥 / base64 token / 明文密码 / 未知私网 IP。测试夹具一律用虚构样例值（如 `SamplePassw0rd`），真实值指纹以碎片化字面量（`"Jsm" + "art.868"`）形式仅作反向断言。
