# PHASE3_GOVERNANCE_DECISIONS — 治理拍板记录（2026-12-11 生效）

> 本文件是 Phase 3 起的唯一治理权威。7 条拍板全部已落地为**代码级强制**（非文档约定）；
> 与 Phase 2 文档冲突处以本文为准。溯源：`PHASE2_IMPLEMENTATION_REPORT.md` §7 待确认项。

## 决策 #1 环境白名单：仅 TRUNK + PREPROD，10.25.x.x 商用网段硬拦截

| 项 | 拍板 | 实现（代码级） |
|---|---|---|
| 白名单 | `YTLC_ALLOWED_ENVS` 默认 **`TRUNK,PREPROD`** | `mcp_server/server.py` ALLOWED_ENVS 默认值；`_check_env` 未列环境显式拒绝 |
| 商用拦截 | `10.25.x.x` 禁止连接/执行 | `guard_commercial_target()`：①`_get_kit_api` 每次 HTTP 构造前校验 base_url；②`bss_api_read` 的 **params 值与 path** 逐项校验；③`crm_auth` 对 CRM 主机校验；④`db_query/db_schema_discover` 经 `_guard_db_host()` 对 kit.db 配置主机防漂移校验。命中即 `ValueError`（ok=false 返回） |
| PREPROD 地址 | env `YTLC_PREPROD_BASE_URL` 未配置 → **显式拒绝**（不静默回退任何默认） | `_check_env` 第 4 关 |

识别逻辑（`is_commercial_target`）：接受裸 IPv4 或 URL 形式，解析 host 四段整型并校验 0-255（`10.256.1.1` 不误判），`octet[0]==10 and octet[1]==25` 即拦截。预prod DB 主机 10.26.128.32 不受影响。

## 决策 #2 写操作边界：确认机制保留，分风险分级

- **强制二次确认（不可免）**：`baseline_restore`（测试号基线恢复，涉及三步写+异步终态）、`stock_mirror_ops` 高影响动作、任何金额>1000000 分的变更（新加硬闸）。
- **按需免确认**：仅"受控测试低风险动作"，通过 env `YTLC_AUTOCONFIRM_LOW_RISK=1` 显式开启；当前唯一低风险项=`config_toggle_evict`（Y/N 开关切换+缓存刷新，幂等可逆）。未开启时行为与 Phase 2 一致（confirmed!=true 仅预览）。
- 服务端预览机制全量保留：未确认时只返回 before/after 快照与三步计划，不触 DB/HTTP。

## 决策 #3 凭证与 HAR

- 凭据仅两来源：**环境变量**（YTLC_TOKEN / ORACLE_* / CRM_*）或 `.secrets_quarantine/`（gitignored）；禁止明文硬编码或输出回显（`redact.py` 出口强制掩码）。
- 39.7MB HAR（`_archive_phase1/10_har_captures/`）**不得被 kb 检索或常规脚本读取**：`kb/search.py` 语料仅覆盖 `kb/` + `INDEX.md` + `agent_sop.md`，`_archive_phase1/` 不在索引范围；`.gitignore` 已含 `10.26.128.13_*.txt` 与 `_archive_phase1/`。
- `DEFAULT_ENV` 兜底从 `BETA` 改为 **TRUNK**（BETA 不在白名单后，原兜底会必然报错）。

## 决策 #4 shared_brain.md 保持 append-only 审计用途

原文冻结不改；稳定知识以 `kb/` 为准（Phase 2 已落地派生层）。`kit/brain.py` 与 SOP ⑤ 步不变。

## 决策 #5 冲突口径：以最新通过的回归断言/实证为准

- 7193 间隔扫描以 `Test_7193/summary.json` 为准（`max_repro_interval_ms=2000`；brain 的 700ms 是最早复现观测）。
- `kb/rules/conflict_register.md` 的 C1~C7 裁决与本原则一致，后续冲突按本原则续记。

## 决策 #6 传输与日志：固定 stdio + 保留策略可配置

- **固定 `stdio`**：`server.main()` 不再提供 `--http` 分叉（避免 OpenWebUI 接入形态漂移）；stdio 协议通道 **stdout 零非协议输出**（mcp 2.x SDK 自管 fd0/1 并转移 sys.stdout，库内 print 全部随 SDK 转移到 stderr）。
- **审计日志保留策略（Phase 3 新增，此前无任何保留规则→无限增长）**：

| 配置项 | 默认 | 说明 |
|---|---|---|
| `MCP_AUDIT_RETENTION_DAYS` | 30 | 按文件 mtime 删除过期审计轮转件（`enforce_retention`） |
| `MCP_AUDIT_MAX_MB` | 50 | 单文件超限轮转为 `.1/.2/...`（`_rotate_if_oversize`） |
| `MCP_AUDIT_ROTATE_KEEP` | 3 | 保留代数 |

  执行时机：每次 append 检查大小；每 100 条 append 懒执行一次按龄清理。
  **`stock_ledger.jsonl`（划拨/还原台账）不参与保留期清理与轮转删除**——问责还原依据，人工归档。

## 决策 #7 回归门禁

任何改动后必须 `python -m pytest tests/test_phase2.py`（Phase 3 起 26 用例：原 25 + 保留策略新增 1）通过方可交付；涉及工具行为变更时另跑对应 live 冒烟（`MCP_LIVE=1`）。
