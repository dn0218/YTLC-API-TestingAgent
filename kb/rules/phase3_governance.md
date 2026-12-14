---
id: rules.phase3-governance
domain: rules
access_mode: read
source_files:
  - PHASE3_GOVERNANCE_DECISIONS.md
  - mcp_server/server.py#ALLOWED_ENVS/guard_commercial_target
  - mcp_server/audit.py#RETENTION
keywords: [治理, 白名单, TRUNK, PREPROD, 10.25, 商用网段, 拦截, 免确认, 保留策略, stdio]
freshness: stable
updated: 2026-12-11
---

# Phase 3 治理规则（权威出处：PHASE3_GOVERNANCE_DECISIONS.md）

> 与黄金规则 v2.0 并行生效；冲突处以 Phase 3 拍板为准。

## 环境边界（决策 #1）

| 环境 | 状态 | 地址 |
|---|---|---|
| TRUNK | ✅ 允许（默认环境） | `http://10.26.128.14:9097/api/transferRest` |
| PREPROD | ✅ 允许（未配地址则显式拒绝） | env `YTLC_PREPROD_BASE_URL` |
| BETA | ❌ 移出白名单 | （地址留档，连接被拒） |
| `10.25.x.x` | 🚫 **商用/生产网段，服务端硬拦截** | 任何工具参数/URL/DB 主机命中即拒绝 |

拦截实现：`mcp_server.server.guard_commercial_target`（HTTP base_url / 请求参数值 / path / CRM 主机 / DB 主机五层边界），命中返回 `ok=false` 且**不发起任何网络请求**。

## 写操作分级（决策 #2）

- 永远强制二次确认：`baseline_restore`、`stock_mirror_ops`（高影响）。
- 可按需免确认：仅 `config_toggle_evict`，且必须 env `YTLC_AUTOCONFIRM_LOW_RISK=1` 显式开启（`mcp_server/config.py` 白名单）。
- 预览机制全量保留：未确认只返回 before/after 快照。

## 凭证与 HAR（决策 #3）

凭据仅 env 变量或 `.secrets_quarantine/`；39.7MB HAR 不进检索语料（`kb/search.py` 只索引 `kb/` + `INDEX.md` + `agent_sop.md`）、不进常规脚本路径。

## 知识与冲突（决策 #4/#5）

`shared_brain.md` 保持 append-only 审计用途；稳定知识以 `kb/` 为准；冲突以最新通过的回归断言/实证为准（7193 以 `Test_7193/summary.json` 为准，`max_repro=2000ms`）。

## 传输与日志（决策 #6）

固定 **stdio**（`--http` 模式已移除）；协议通道 stdout 零非协议输出。
审计日志保留策略可配置（此前无保留规则→无限增长）：

| env | 默认 | 行为 |
|---|---|---|
| `MCP_AUDIT_RETENTION_DAYS` | 30 | 按龄清理审计轮转件 |
| `MCP_AUDIT_MAX_MB` | 50 | 单文件超限轮转 `.1/.2/...` |
| `MCP_AUDIT_ROTATE_KEEP` | 3 | 保留代数 |

`stock_ledger.jsonl`（台账）**永不自动清理/轮转删除**。

## 回归门禁（决策 #7）

任何改动后必须 `python -m pytest tests/test_phase2.py` 通过；工具行为变更另跑 live 冒烟（`MCP_LIVE=1`）。
