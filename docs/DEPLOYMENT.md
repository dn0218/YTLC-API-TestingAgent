# MCP & RAG 架构部署标准文档

> 适用对象：测试工程师 / Agent 运维 / 平台接入方
> 权威口径：`PHASE3_GOVERNANCE_DECISIONS.md`（7 条治理拍板，全部已代码级强制）
> 版本：Phase 3（治理落地版）｜ 回归门禁：`pytest tests/` 33+ passed / 2 skipped（live 门控）

---

## 1. 架构总览

```
┌─────────────────────────────────────────────────────────────────────────┐
│                          MCP Host / Client 层                            │
│   Claude Desktop · Cline · OpenWebUI · 自研 Agent · mcpo HTTP 网关      │
└──────────────────────────────┬──────────────────────────────────────────┘
                               │ MCP stdio (JSON-RPC over fd0/1, mcp 2.x)
                               ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                     mcp_server/server.py                                │
│                     服务名: apifox-agent-bss  v2.0.0                    │
│                                                                         │
│  只读 5 Tool (readOnlyHint=True)      写 3 Tool (destructiveHint=True)  │
│  ┌──────────────────────────┐         ┌───────────────────────────────┐ │
│  │ db_schema_discover       │         │ config_toggle_evict           │ │
│  │ db_query                 │         │ stock_mirror_ops (台账制)      │ │
│  │ openapi_lookup           │         │ baseline_restore  (永不豁免)   │ │
│  │ crm_auth                 │         └───────────────────────────────┘ │
│  │ bss_api_read             │                                           │
│  └──────────────────────────┘                                           │
│  横切面（全部 8 Tool 强制经过）:                                         │
│   audit_wrap  → 审计 JSONL (mcp_audit.jsonl) + 耗时记录                 │
│   redact_obj  → 出口递归脱敏 (敏感键/裸 token/内嵌 kv)                  │
│   统一信封    → {"ok": bool, "data"|"error": ...} UTF-8 JSON            │
│   环境白名单  → YTLC_ALLOWED_ENVS (默认 TRUNK,PREPROD)                  │
│   商用网段拦截→ guard_commercial_target() 10.25.0.0/16 五层硬拦         │
└───────┬──────────────┬──────────────────┬──────────────────────────────┘
        │              │                  │
        ▼              ▼                  ▼
   ┌─────────┐  ┌─────────────┐  ┌────────────────────┐
   │ kb/ RAG │  │ Oracle OCS  │  │ BSS transferRest   │
   │ (本地)  │  │ CC/CC2/CRM  │  │ TRUNK :9097        │
   │         │  │ kit.db →    │  │ CRM Portal :9110   │
   │         │  │ oracle_     │  │ (crm_auth 登录链   │
   │         │  │ conn_kit    │  │  + evictNode)      │
   └─────────┘  └─────────────┘  └────────────────────┘
```

**设计原则**（Phase 2 落地、Phase 3 治理固化）：

1. **原子工具，不造平行实现**——DB 复用 `kit.db`（→ `oracle_conn_kit`），HTTP 复用 `kit.api`，CRM 复用 `crm_auth.manager`，划拨/释放收编 `test_scenarios.py` 原函数。MCP 层只是薄封装 + 治理横切面。
2. **知识检索与实时数据分流**——稳定规范进 `kb/` 静态索引（RAG）；高时效资源状态（号码池/余额）绝不入索引，走 `db_query` 实时查。
3. **写操作三保险**——预览制（`confirmed!=true` 只返回 before/after 快照）、台账制（`stock_ledger.jsonl` 可还原）、分级制（低风险动作才可 env 免确认）。
4. **固定 stdio 传输**（治理决策 #6）——不提供 `--http` 分叉；HTTP 形态由 mcpo 等外层网关代理实现，服务端形态唯一。

---

## 2. MCP Server 部署

### 2.1 前置条件

| 项 | 要求 | 验证 |
|---|---|---|
| Python | 3.10+（开发环境 3.14） | `python --version` |
| 依赖 | `pip install mcp requests oracledb pytest` | `python -c "import mcp, requests, oracledb"` |
| 网络 | 可达 TRUNK BSS / Oracle OCS / CRM Portal（内网） | `Test-NetConnection <host> -Port <port>` |
| 凭据 | env 或 `env.local`（见 §2.2） | `python -m crm_auth.verify_auth` |

### 2.2 环境变量（模板 `env.example`，零凭据入库）

```bat
:: —— BSS transferRest 鉴权（必需）
set YTLC_TOKEN=<内网发放的 env token>

:: —— 环境白名单（治理决策 #1：仅 TRUNK/PREPROD）
set YTLC_ALLOWED_ENVS=TRUNK,PREPROD
set YTLC_TRUNK_BASE_URL=http://10.26.128.14:9097/api/transferRest
set YTLC_PREPROD_BASE_URL=          :: 未配置时显式拒绝，不回退默认

:: —— Oracle（或用 config_ocs.json 的 enc:v1: 密文）
set ORACLE_HOST=10.26.128.2
set ORACLE_PORT=11521
set ORACLE_SERVICE=cc
set ORACLE_USER=cc
set ORACLE_PASSWORD=<密码>

:: —— CRM Portal（evictNode 通道用）
set CRM_BASE_URL=http://10.26.128.13:9110
set CRM_USERNAME=<user>
set CRM_PASSWORD=<password>

:: —— 审计日志保留（治理决策 #6）
set MCP_AUDIT_RETENTION_DAYS=30
set MCP_AUDIT_MAX_MB=50
set MCP_AUDIT_ROTATE_KEEP=3

:: —— db_query 行数限流
set MCP_DB_MAX_ROWS=100
```

DB 密码若走配置文件（`config_ocs.json`）：复制 `config_ocs.example.json`，用
`python -X utf8 _tools\encrypt_config_entry.py` 生成本地 `enc:v1:` 密文后粘入。
真实配置文件已 gitignore（密文+解密密钥同库等于明文，只入库 example 模板）。

### 2.3 启动（固定 stdio）

```bat
cd /d <项目根>
python -X utf8 -m mcp_server.server
```

> `-X utf8` 必须带：Windows 控制台默认 GBK，stdio 协议通道必须 UTF-8。
> 服务端**不改写 stdout**（mcp 2.x SDK 的 `stdio_server()` 自管 fd0/1 编码，
> 任何额外 TextIOWrapper 会破坏协议通道——这是实测踩过的坑）。

### 2.4 客户端接入

**Claude Desktop / Cline（stdio 原生）**——`claude_desktop_config.json`：

```json
{
  "mcpServers": {
    "apifox-agent-bss": {
      "command": "python",
      "args": ["-X", "utf8", "-m", "mcp_server.server"],
      "cwd": "<项目根绝对路径>",
      "env": {
        "YTLC_TOKEN": "<token>",
        "YTLC_ALLOWED_ENVS": "TRUNK,PREPROD",
        "ORACLE_HOST": "10.26.128.2",
        "ORACLE_PASSWORD": "<密码>",
        "CRM_BASE_URL": "http://10.26.128.13:9110",
        "CRM_USERNAME": "<user>",
        "CRM_PASSWORD": "<password>"
      }
    }
  }
}
```

**OpenWebUI / 任何 OpenAPI 消费方（mcpo 网关代理）**：

```bat
:: 一键启动（预检 8010 端口 → 加载隔离区凭据 → 拉起 uvx mcpo → 健康等待）
start_mcpo.bat
```

`mcpo.config.json`（零凭据，可入库）：

```json
{
  "mcpServers": {
    "apifox-agent-bss": {
      "command": "C:\\Python314\\python.exe",
      "args": ["-X", "utf8", "-m", "mcp_server.server"],
      "cwd": "<项目根>",
      "env": {}
    }
  }
}
```

OpenWebUI → Admin Panel → Tools → Add Connection：

| 项 | 值 |
|---|---|
| URL | `http://127.0.0.1:8010/apifox-agent-bss` |
| Key | `.mcpo.env` 中的 `MCPO_API_KEY`（Bearer 自动附加） |

> mcpo 机制要点：子进程 env = `{**os.environ, **cfg.env}`；`--env-path` 注入
> dotenv 到网关进程再透传；默认仅保护 Tool 端点（`/docs` 公开是上游默认行为）。
> 端到端联调记录（17/17 PASS）见 `PHASE3_MCPO_OPENWEBUI_REPORT.md`。

### 2.5 验证清单（部署后逐项执行）

```bash
# ① 握手 + 工具清单（真实 stdio 子进程链路）
python -X utf8 _tools/phase3_openwebui_smoke.py     # 期望 11/11 PASS

# ② 离线回归门禁（治理决策 #7）
python -m pytest tests/test_phase2.py tests/test_phase3.py -q

# ③ 在线冒烟（需内网+凭据）
set MCP_LIVE=1 && python -m pytest tests/test_phase2.py -m live -v

# ④ kb 检索冒烟（RAG 通道）
python kb/search.py "dealerBranchCode 冲突 废止" --top 3
```

---

## 3. RAG 知识库（kb/）部署

### 3.1 分层结构

| 层 | 目录 | 内容 | 时效性 |
|---|---|---|---|
| Schema | `kb/schema/` | 三 schema 归属铁律、ACC_NBR、状态字典、核心关联链、配置表、套餐字典 | 稳定 |
| APIs | `kb/apis/` | 179 op 清洗索引（`index.json`）+ 16 个已测接口富档案 | 稳定（契约变更重跑 `_tools/phase2_build_kb_apis.py`） |
| Rules | `kb/rules/` | 黄金规则 v2.0、冲突登记表 C1~C7、Phase 3 治理规则 | 稳定 |
| Playbooks | `kb/playbooks/` | 排障处方（开户/换号/销户/自动充值/号码缺陷/环境卡/双环境差异） | 半稳定 |

**剥离原则**（什么进索引、什么不进）：

- **稳定规范** → 静态知识（本库，可检索）
- **高时效资源状态**（号码池/客户池/余额）→ 不进索引，走 MCP `db_query` 实时查
- **单轮执行流水** → 归档为审计 trail（`_archive_phase1/`），不参与检索

### 3.2 检索机制（`kb/search.py`）

- **算法**：BM25-lite（k1=1.5, b=0.75），零外部依赖；可选向量扩展（numpy + `kb/build_vectors.py` 生成的 `vectors.npz` 存在时叠加余弦相似度）
- **分块**：8 行或标题边界切 chunk，每条结果带 `文件#L起-止` 行号引用
- **元数据过滤**：`--domain`（db-schema/api/rules/playbook）、`--schema`（CC/CC2/CRM）、`--access-mode`、`--source-file`
- **治理特性**：同 hash 片段去重（对应 brain 双份历史）、幽灵路径自动改写（`v27_retest_7193/` → `Test_7193/`）
- **语料边界**：仅 `kb/**.md` + `INDEX.md` + `agent_sop.md`；HAR 与归档区绝不在检索范围

```bash
python kb/search.py "setAutoReload 7193 基线 恢复" --top 4
python kb/search.py "ACC_NBR" --domain db-schema --schema CRM --json
python kb/search.py "换号" --source-file TC-10 --top 5
```

### 3.3 MCP 侧消费

| Tool | 与 kb 的关系 |
|---|---|
| `openapi_lookup` | 直接读 `kb/apis/index.json`（179 op 清洗索引） |
| `db_schema_discover(knowledgebase=true)` | 附带返回 `kb/schema/` 知识块清单 |
| 检索统一入口 | `kb_search` 场景走 `kb/search.py` 同一实现（带来源引用） |

### 3.4 知识维护流程

1. **冲突裁决**：新旧口径冲突 → 记入 `kb/rules/conflict_register.md`（编号 C8 起），以最新通过的回归断言/实证为准（治理决策 #5）。
2. **契约变更**：OpenAPI 更新 → 重跑 `python _tools/phase2_build_kb_apis.py` 重建 `kb/apis/index.json`。
3. **原文冻结**：`shared_brain.md` / `INDEX.md` 为 Phase 1 审计底稿，append-only 不改写；稳定知识以 `kb/` 派生层为准。

---

## 4. 治理护栏（部署时必须核对的 7 条）

| # | 拍板 | 部署核对项 |
|---|---|---|
| 1 | 环境白名单仅 TRUNK+PREPROD；10.25.x.x 商用网段硬拦截 | `YTLC_ALLOWED_ENVS` 值正确；`test_commercial_target_detection` 过 |
| 2 | 写操作分级确认 | 默认全预览；仅 `config_toggle_evict` 可经 `YTLC_AUTOCONFIRM_LOW_RISK=1` 免确认 |
| 3 | 凭据仅 env / gitignored 隔离区 | `git ls-files` 无任何密文/密钥文件；推送前 `_tools/prepush_scan.py` 零命中 |
| 4 | shared_brain append-only | 部署不触碰原文；知识更新走 kb 派生层 |
| 5 | 冲突口径以最新实证为准 | 冲突一律登记 `conflict_register.md` 裁决 |
| 6 | 固定 stdio + 日志保留可配 | main() 无 `--http` 分叉；保留策略三参数按需覆盖；台账永不清理 |
| 7 | 回归门禁 | 任何改动后 `pytest tests/` 全绿才交付 |

---

## 5. 运维

### 5.1 审计与台账

| 文件 | 内容 | 保留策略 |
|---|---|---|
| `mcp_server/audit_logs/mcp_audit.jsonl` | 每次 Tool 调用：ts/tool/args(脱敏)/result摘要/ok/耗时 | 30 天/50MB 轮转/留 3 代（可配） |
| `mcp_server/audit_logs/stock_ledger.jsonl` | 划拨/还原台账（问责依据） | **永不清理**（人工归档） |

立即回收过期审计：`python -c "from mcp_server import audit; print(audit.enforce_retention())"`

### 5.2 常见问题

| 现象 | 原因 | 处置 |
|---|---|---|
| 客户端握手即断 / I/O on closed file | 在 import 期包装了 `sys.stdout` | 删除任何 stdout 重包装；SDK 自管 fd0/1 |
| OpenAPI 示例 token 全 401 | 契约字面量已全部吊销 | 用 env `YTLC_TOKEN`（黄金规则 #1） |
| 查库 ORA-00942 | 裸表名解析到错误 schema | `ALTER SESSION SET CURRENT_SCHEMA` 已内置；检查 `schema=` 参数 |
| 划拨后服务"看不见" | 只写了 CC/CC2 | 必须三 schema 镜像（CC+CC2+CRM），走 `stock_mirror_ops` |
| 改配置不生效 | 缓存未刷新 | UPDATE 后必须 evictNode（`config_toggle_evict` 已内置） |
| 中文输出乱码 | Windows GBK 控制台 | 一律 `python -X utf8`；脚本内 wrapper 仅限 CLI 直跑场景 |

### 5.3 推送前安全门禁（公开仓库必做）

```bash
python -X utf8 _tools/prepush_scan.py    # enc密文/硬编码密钥/base64 token/明文密码扫描
```

扫描器覆盖：enc:v1 密文、`bytes.fromhex` 硬编码密钥、Bearer/裸 base64 token、
password 赋值、私网 IP。命中即退出码 1，处理后复扫至零命中再推送。

---

## 6. 变更历史

| 日期 | 变更 |
|---|---|
| 2026-12-11 | Phase 2 交付：MCP 8 Tool + kb 四层 + 隔离/归档（23 passed） |
| 2026-12-11 | Phase 3 治理：7 条拍板代码级落地（34 passed） |
| 2026-12-13 | mcpo 真实挂载 + OpenWebUI 联调 17/17；R5-MCP 轮 4000+ 次工具调用审计互证 |
| 2026-12-14 | 公开仓库标准化：凭据指纹清理、模板化配置、本文档 |
