---
id: rules.global-golden-rules
domain: rules
access_mode: read
source_files:
  - INDEX.md#全局黄金规则（R2 修订）
  - agent_sop.md#约束提醒
  - shared_brain.md
keywords: [黄金规则, token, dealerBranchCode, requestId, DB只读, 预检, 基线恢复, 服务读取侧]
freshness: stable
updated: 2026-12-11
---

# 全局黄金规则（v2.0，本文件为唯一权威口径）

> 规则生命周期以本表的 `状态` 列为准；SOP/brain 与本表冲突时**以本表覆盖**（冲突溯源见 `kb/rules/conflict_register.md`）。

| # | 规则 | 状态 | 版本溯源 |
|---|---|---|---|
| 1 | Authorization 用 **env `{{token}}`**（raw base64，无 Bearer 前缀）；OpenAPI 字面量示例全失效（401 res_code 20313） | ✅ 生效 | brain 首节教训，2026-10 实测；kit/api.py 已固化为 env 读取 |
| 2 | ~~`dealerBranchCode` 一律省略~~ | ☠️ **已废止** | **v26 范围仍成立**（newConnection/changeMsisdn 传任意值即 1003）；但 **queryMsisdnList 范围被 R2 推翻**——传**叶节点** ORG_CODE（A77820002MN→63656）是激活网点维度的必要入参。按接口域分流：write 业务接口→省略；queryMsisdnList→叶节点码 |
| 3 | `requestId` 全局唯一（`kit.api.gen_request_id()`：ms 时间戳+进程内序列） | ✅ 生效 | |
| 4 | DB 复核只读（SELECT）为默认；**例外**：queryMsisdnList 维度验证需受控写库存——必须走 MCP `stock_mirror_ops`（三 schema 镜像+台账+定点还原），禁止裸 UPDATE | ✅ 生效（R2 修订） | INDEX R2 新增例外 |
| 5 | 一次性资源（MSISDN/ICCID）执行前预检；setAutoReload 用后必须恢复基线（N+[] 全关 → settle → Y+基线明细） | ✅ 生效 | |
| 6 | 判定"服务能否看到数据"以**服务实际读取 schema** 为准（V$SQL PARSING_SCHEMA + 同义词链），勿凭连接账号直觉 | ✅ 生效（R2 新增） | R1 误判根因 |
| 7 | 【Phase 2 新增】凭证不入代码/文档：token/密码一律 env 变量或 `.secrets_quarantine/`（gitignored）；任何输出先过脱敏（`mcp_server/redact.py`） | ✅ 生效 | Phase 2 隔离落地 |
| 8 | 【Phase 2 新增】写类 MCP 工具（config_toggle_evict / stock_mirror_ops / baseline_restore）必须 `requires_confirmation=True`：未确认只返回变更预览（before/after 快照），confirmed=False 不落任何 DB/HTTP 写 | ✅ 生效 | Phase 2 防呆固化；Phase 3 #2 分级：仅 `config_toggle_evict` 可经 `YTLC_AUTOCONFIRM_LOW_RISK=1` 免确认，`baseline_restore` 永远强制确认 |
| 9 | 【Phase 3 新增】环境白名单仅 **TRUNK + PREPROD**（`YTLC_ALLOWED_ENVS` 默认）；`10.25.x.x` 属商用/生产网段，服务端 `guard_commercial_target()` 在 HTTP 构造/参数值/路径/DB·CRM 主机四处硬拦截；`YTLC_PREPROD_BASE_URL` 未配置 → 显式拒绝；默认环境兜底 = TRUNK | ✅ 生效 | PHASE3_GOVERNANCE_DECISIONS.md #1 |
| 10 | 【Phase 3 新增】审计日志保留策略可配置：`MCP_AUDIT_RETENTION_DAYS=30` / `MCP_AUDIT_MAX_MB=50` / `MCP_AUDIT_ROTATE_KEEP=3`；`stock_ledger.jsonl` 台账不参与清理/轮转删除 | ✅ 生效 | PHASE3_GOVERNANCE_DECISIONS.md #6 |

## 分域细则（继承自 brain，去重后）

- **错误截断**：errorMsg 只取前 50 字符（`kit.errwin.extract_err`），绝不全量回显（历史多次撑爆上下文）。
- **异步终态**：订单 G→C，settle 4~5s + 1s 退避；写落库 0.3~2s；Success ≠ 立即可见。
- **编码纪律**：Windows 控制台 GBK vs 文件 UTF-8——脚本必须 `sys.stdout` UTF-8 wrapper；禁止 `type`/重定向转码中文 md（Phase 1 的 `_dec_*` 化石即此事故，MCP 工具统一 UTF-8 输出后此问题源消灭）。
