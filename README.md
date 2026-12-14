# YTLC-API-TestingAgent

> YTLC BSS（ZSmart transferRest）接口测试 Agent —— **MCP 工具层 + RAG 知识库 + 治理护栏** 三位一体的测试基础设施。
> 本仓库为该项目 **MCP & RAG 架构部署的标准文档 + 参考实现**。

[![status](https://img.shields.io/badge/phase-3_governed-2ea44f)](PHASE3_GOVERNANCE_DECISIONS.md)
[![tests](https://img.shields.io/badge/pytest-33_passed_2_skipped-brightgreen)](tests/test_phase2.py)
[![transport](https://img.shields.io/badge/MCP-stdio-blue)](mcp_server/server.py)

---

## 一分钟了解

```
                        ┌─────────────────────────────────────────────┐
                        │              MCP Client / Host              │
                        │   (Claude / Cline / OpenWebUI / mcpo网关)   │
                        └───────────────┬─────────────────────────────┘
                                        │ stdio (JSON-RPC, mcp 2.x)
                                        ▼
┌───────────────────────────────────────────────────────────────────────────┐
│  mcp_server/server.py  —  apifox-agent-bss  (8 原子 Tool, 治理落地)       │
│  ─────────────────────────────────────────────────────────────────────    │
│  只读 5:  db_schema_discover / db_query / openapi_lookup /                │
│           crm_auth / bss_api_read                                         │
│  写 3:    config_toggle_evict / stock_mirror_ops / baseline_restore       │
│           (confirmed!=true 时仅返回变更预览, 不落库不发请求)               │
│  ─────────────────────────────────────────────────────────────────────    │
│  横切面: 审计 JSONL · 出口脱敏 · 环境白名单(TRUNK/PREPROD) ·               │
│          10.25.x.x 商用网段五层硬拦截 · 日志保留/轮转                      │
└──────┬──────────────────────┬───────────────────────┬────────────────────┘
       │                      │                       │
       ▼                      ▼                       ▼
┌───────────────┐   ┌───────────────────┐   ┌────────────────────┐
│ kb/  (RAG)    │   │ Oracle OCS        │   │ BSS transferRest   │
│ BM25-lite     │   │ CC / CC2 / CRM    │   │ TRUNK (白名单环境) │
│ schema/apis/  │   │ (kit.db →         │   │ CRM Portal         │
│ rules/plays   │   │  oracle_conn_kit) │   │ (crm_auth)         │
└───────────────┘   └───────────────────┘   └────────────────────┘
```

## 文档导航（本仓库的主要产出）

| 文档 | 内容 |
|---|---|
| **[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)** | ⭐ MCP + RAG 架构与部署标准文档（本文档是部署入口） |
| [docs/MCP_TOOLS.md](docs/MCP_TOOLS.md) | 8 个 Tool 的入参/返回/防呆细节 |
| [docs/RAG_KB.md](docs/RAG_KB.md) | 知识库分层设计、检索算法、冲突裁决机制 |
| [docs/GOVERNANCE.md](docs/GOVERNANCE.md) | 7 条治理拍板（环境白名单/写分级/审计保留…） |
| [PHASE1_AUDIT_REPORT.md](PHASE1_AUDIT_REPORT.md) | Phase 1 只读盘点（架构考古） |
| [PHASE2_IMPLEMENTATION_REPORT.md](PHASE2_IMPLEMENTATION_REPORT.md) | MCP & RAG 落地交付报告 |
| [PHASE3_GOVERNANCE_DECISIONS.md](PHASE3_GOVERNANCE_DECISIONS.md) | Phase 3 治理拍板记录 |
| [PHASE3_MCPO_OPENWEBUI_REPORT.md](PHASE3_MCPO_OPENWEBUI_REPORT.md) | mcpo 挂载 + OpenWebUI 联调报告（17/17 PASS） |
| [agent_sop.md](agent_sop.md) | AI 测试六步 SOP |

## 快速开始

```bash
# 0) 依赖
pip install mcp requests oracledb pytest

# 1) 凭据: 复制模板, 填入内网凭据（绝不提交）
copy env.example env.local          # Windows
cp env.example env.local            # *nix
copy config_ocs.example.json config_ocs.json
python -X utf8 _tools\encrypt_config_entry.py   # 生成本地 enc:v1: 密文

# 2) 自检（离线可跑, 不依赖内网）
python -m pytest tests/test_phase2.py -q         # 33 passed / 2 skipped

# 3) 启动 MCP Server（stdio, 治理决策 #6 固定形态）
python -X utf8 -m mcp_server.server
```

接入客户端（Claude Desktop / Cline / OpenWebUI via mcpo）的完整步骤见
**[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md)**。

## 仓库结构

```
YTLC-API-TestingAgent/
├── docs/                    ← 标准文档（部署/工具/知识库/治理）
├── mcp_server/              ← MCP Server：8 Tool + 审计 + 脱敏 + 治理
│   ├── server.py            ← Tool 定义与横切面（核心, ~700 行）
│   ├── audit.py             ← JSONL 审计 + 保留/轮转 + 台账
│   ├── redact.py            ← 出口统一脱敏
│   └── config.py            ← 低风险免确认白名单（env 门控）
├── kb/                      ← RAG 知识库（分层, BM25-lite, 来源引用）
│   ├── search.py            ← 检索入口（CLI / 供 MCP 调用）
│   ├── schema/              ← 三 schema 铁律 / 状态字典 / 关联链
│   ├── apis/                ← 179 op 清洗索引 + 16 接口富档案
│   ├── rules/               ← 黄金规则 v2.0 + 冲突登记表 C1~C7
│   └── playbooks/           ← 排障处方（开户/换号/销户/7193/环境卡）
├── apis/                    ← 单接口测试资产（config/cases/history）
├── scenarios/               ← 业务场景编排（并发/终态）
├── common/                  ← 执行层（runner/asserts/concurrent/history）
├── kit/                     ← 基建套件（api/db/brain/schema/errwin）
├── crm_auth/                ← CRM Portal 登录链 + CSRF（env 凭据）
├── oracle_conn_kit/         ← 独立 Oracle 连接套件（thin 模式）
├── tests/                   ← pytest 自检套件（离线优先）
├── _tools/                  ← 运维脚本（mcpo 启动/加密器/预推送扫描）
├── env.example              ← 环境变量模板（零凭据）
├── config_ocs.example.json  ← DB 连接配置模板（零凭据）
└── mcpo.config.json         ← mcpo 网关挂载配置（零凭据）
```

## 安全与治理（红线）

1. **凭据只走环境变量**（`YTLC_TOKEN` / `ORACLE_*` / `CRM_*`）或 gitignored 隔离区；所有 Tool 出口过 `redact_obj()` 脱敏。
2. **环境白名单仅 TRUNK + PREPROD**；`10.25.x.x` 商用网段在 base_url / 参数值 / path / CRM 主机 / DB 主机五层边界硬拦截，命中即拒且零网络请求。
3. **写类 Tool 必须二次确认**（`confirmed=true` 才落库）；`baseline_restore` / `stock_mirror_ops` 永不豁免。
4. **每次调用写审计 JSONL**；`stock_ledger.jsonl` 台账永不清理（问责还原依据）。
5. 推送前跑 `python -X utf8 _tools/prepush_scan.py` 做凭据扫描门禁。

## 测试门禁（治理决策 #7）

```bash
python -m pytest tests/test_phase2.py tests/test_phase3.py -q
# 离线全部可跑；MCP_LIVE=1 时追加真实内网冒烟
```

---
*Phase 3 治理口径生效（2026-12-11）。历史报告与审计底稿随库保留以供溯源。*
