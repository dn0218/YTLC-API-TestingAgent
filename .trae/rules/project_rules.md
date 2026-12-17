---
# apifox-agent-bss · Trae 项目规则（C5 团队接入统一行为口径）
# 幂等键: C5.onboarding.v1 | 版本: v1.0 | 日期: 2026-12-18
# 生效方式: alwaysApply=true（始终生效，本文件为项目唯一行为规则入口）
alwaysApply: true
description: apifox-agent-bss 测试项目的行为红线（MCP 工具使用协议、写操作确认协议、环境白名单、黄金规则）
---

# apifox-agent-bss · 项目规则（v1.0）

> **总则**：本规则约束使用 `apifox-agent-bss` MCP 工具（9 Tool）的所有行为。规则与 `kb/` 知识库（`kb_search` 可检索）配合，冲突时以 `kb/rules/` 最新口径为准。
> 服务端治理护栏（环境白名单/10.25 拦截/写确认/审计/脱敏）已部署在服务进程中，任何客户端无法绕过——但规则的目标是**让 Agent 第一次就做对**，而不是依赖服务端拦截。

## 1. 工具使用总协议（9 Tool）

| 工具 | 类型 | 用途 | 红线 |
|---|---|---|--- |
| `kb_search` | 只读 | 检索知识库（铁律/接口契约/排障处方） | **任何任务第一步先 kb_search**，不凭空猜测 |
| `db_query` | 只读 | Oracle 只读查询（单条 SELECT/WITH，FETCH FIRST 限流） | 绝不 DML/DDL；只读复核 |
| `db_schema_discover` | 只读 | 查表结构/kb schema 清单 | — |
| `openapi_lookup` | 只读 | 查接口契约（179 op） | — |
| `crm_auth` | 只读 | CRM 登录/token 校验 | token 会在输出中脱敏 |
| `bss_api_read` | 只读 | 调 BSS TRUNK 只读接口 | **仅 TRUNK**（10.26.128.14） |
| `config_toggle_evict` | 写（低危） | 网点配置开关/清缓存 | 需 confirmed=true；可 env 免确认（低危通道） |
| `stock_mirror_ops` | 写（高危） | 号码库存镜像（三 schema 镜像+台账） | **必须人工复核** confirmed=true |
| `stock_ledger.jsonl` 查询 | — | 台账（永不清理） | 只读；不参与清理轮转 |

## 2. 工具调用前置检查（每次写类调用前自检）

**写类工具三问**：
1. 这个写操作是否在 `kb_search` 查过的排障处方/runbook 里？没查过 → 先查。
2. 预览（before/after 快照）是否已经展示给用户人工复核？未展示 → 不传 confirmed。
3. 用户是否在**对话中显式确认**？未确认 → 只回预览，不落任何 DB/HTTP 写。

**写工具"预览→人工复核→确认"协议**（黄金规则 #8，阶段2/3 固化）：
- 调用写工具时**默认不传 `confirmed=true`** → 工具只返回变更预览（before/after 快照）。
- Agent 必须把预览原文呈给用户，等用户确认后才能带 `confirmed=true` 重调。
- `baseline_restore` **永远强制确认**（无 env 豁免）；`config_toggle_evict` 可经服务端 env `YTLC_AUTOCONFIRM_LOW_RISK=1` 免确认（低危通道，非客户端可设定）。
- 台账（`stock_ledger.jsonl`）只记不删，误操作可追溯还原。

## 2b. 一次性资源纪律（黄金规则 #5）

- 一次性资源（MSISDN/ICCID）执行前必须预检（`db_query` SELECT 查占用态）。
- `setAutoReload` 用后必须恢复基线（N+[] 全关 → settle → Y+基线明细）。
- 任务结束前扫残留（T 状态/C 状态软锁），零残留是交付门槛。

## 3. 环境白名单与网段红线（治理 #1）

- 允许环境 **仅 TRUNK**（默认）与 PREPROD（须 `YTLC_PREPROD_BASE_URL` 已配置）；BETA/PREPROD 白名单外的环境一律 `ok=false` 拒绝。
- **绝不碰 10.25.x.x**（商用/生产网段）——服务端 `guard_commercial_target()` 五层拦截（base_url/参数值/path/CRM 主机/DB 主机），这是底线不是待改项。
- 任务不涉及生产/商用网段时，不尝试构造任何指向 10.25 的请求或参数。
- DB 复核只读（SELECT）为默认；例外见黄金规则 #4：queryMsisdnList 维度验证需受控写库存时，必须走 MCP `stock_mirror_ops`，禁止裸 UPDATE。

## 4. 黄金规则浓缩（全表见 kb_search "global golden rules"）

1. Authorization 用 env `{{token}}`（raw base64，无 Bearer 前缀）；OpenAPI 字面量示例全失效（401 res_code 20313）。
2. `dealerBranchCode` 按接口域分流：write 业务接口（newConnection/changeMsisdn/termination）**省略**（传即 1003）；queryMsisdnList **传叶节点 ORG_CODE**（A77820002MN→63656）。
3. `requestId` 全局唯一（ms 时间戳+进程内序列）。
4. DB 复核只读为默认；受控写库存走 `stock_mirror_ops`（三 schema 镜像+台账+定点还原），禁止裸 UPDATE。
5. 一次性资源预检+基线恢复（见 §2b）。
6. 判定"服务能否看到数据"以**服务实际读取 schema** 为准（V$SQL PARSING_SCHEMA + 同义词链），勿凭连接账号直觉。
7. 凭证不入代码/文档：token/密码一律 env 或 `.secrets_quarantine/`（gitignored）；任何输出先过脱敏。
8. 写类工具必须"预览→人工复核→confirmed=true"（见 §2）。
9. 环境白名单仅 TRUNK+PREPROD；10.25 拦截（见 §3）。
10. 审计日志 30d/200MB×5 轮转；台账永不清理。

## 5. 任务执行顺序（浓缩 SOP）

```
接任务 → ① kb_search 查知识库（铁律/历史/处方）
       → ② openapi_lookup 查接口契约（required/enum/response）
       → ③ 判断历史（history 基线复用，不重造）
       → ④ 只读探查（db_query/db_schema_discover）
       → ⑤ 执行与断言（A→B→C→D→E 组序）
       → ⑥ 写操作走 §2 协议（预览→人工复核→确认）
       → ⑦ 日志沉淀（history.json + task_progress.md）
```

## 5b. 断言与日志纪律

- 断言四级：HTTP 200 / resultCode=="0" / 字段路径 / DB 或 UI 终态。
- 期望值来源必须是 config.json（OpenAPI）或历史基线，**未知项先试探后固化，禁止臆造**。
- 每条用例执行后立即写 history（ts/request/response/verdict/notes 四要素）；新增知识同步 index/kb。

## 6. Agent 行为红线（行为一致性）

- **不凭空编造**接口字段/预期值/错误码；先用 `kb_search`/`openapi_lookup` 查证。
- **不绕过写确认协议**；用户没确认就停。
- **不在对话中回显完整 token/密码**；即使拿到了也只报后4位或脱敏形式。
- **不使用 Trae 云任务**跑本项目（内网资产够不到；见 §7）。
- 失败不重试超过 3 次；失败即沉淀（写入 history/brain），换路先查 kb。
- 每轮结束扫残留（T/C 软锁+测试号码状态），零残留交付。

## 7. 本项目接入形态（Trae 专用）

- 接入方式：**全局 MCP（HTTP 型）**，配置粘贴 docs/DEPLOY_TRAE_TEAM.md §3.3 或 `_tools/C5_TEAM_ONBOARDING.md` §2 模板；项目级 `.trae/mcp.json` 不放 key（随仓库分发会泄漏）。
- 必须使用 **Trae 本地 Agent 模式**；云任务不可用（Trae 云端够不到内网网关）。绝不为此把网关暴露公网。
- 本地 Agent = MCP 面板运行环境选"本地"；云任务列在 Agent 面板的任务环境选择器里，一律不选。
- 项目规则文件 = 本文件（`.trae/rules/project_rules.md`，alwaysApply）。
