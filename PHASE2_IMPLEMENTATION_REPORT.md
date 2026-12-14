# PHASE2_IMPLEMENTATION_REPORT — Apifox agent MCP & RAG 落地交付

> 执行人：MCP & RAG 实施工程师 ｜ 基准：`PHASE1_AUDIT_REPORT.md` + 技术经理 Phase 2 架构方案
> 完成时间：2026-12-11 ｜ 原则：先归档再重构、零删除、凭证隔离、收敛不分叉
> 自检结论：**23 passed / 2 skipped（live 门控）**；在线联调 `db_query`（真库）、`bss_api_read`（真接口）PASS

---

## 1. 交付目录总览

```
Apifox agent/
├── _archive_phase1/                 ← Step 1.1 归档区（68 文件 / 40.12MB，仅移动零删除）
│   ├── MANIFEST.md                  ← 全量清单（原路径/体积/md5/状态）
│   ├── 10_har_captures/             ← 39.7MB HAR + token 抓包（敏感，gitignored）
│   ├── 20_encoding_fossils/…95_recon_scripts/   ← 按成因分 10 组
├── .secrets_quarantine/             ← Step 1.2 凭证隔离区（gitignored，禁入索引）
│   ├── QUARANTINE_MANIFEST.md       ← 处置记录 + 待人工确认项
│   ├── env_extract.json             ← 受限密钥源（env 变量加载用）
│   ├── apifox_credential.txt        ← 迁出根目录（token 建议轮换）
│   └── YTLC-BETA.apifox_env_export.json
├── kb/                              ← Step 2 分层知识库（RAG 检索层）
│   ├── search.py                    ← BM25-lite 检索（元数据过滤+引用+去重+幽灵路径改写）
│   ├── schema/                      ← 6 篇：归属铁律/ACC_NBR/状态字典/关联链/配置表/套餐字典
│   ├── apis/                        ← index.json(179 op) + 16 个已测接口富档案
│   ├── rules/                       ← 黄金规则 v2.0 + 冲突登记表 C1~C7
│   └── playbooks/                   ← 6 篇排障处方（开户/换号/销户/7193/号码缺陷/环境卡）
├── mcp_server/                      ← Step 3 MCP Server（8 原子 Tool）
│   ├── server.py                    ← MCPServer(mcp 2.2.0) + Tool 定义
│   ├── redact.py                    ← 统一脱敏（键/裸token/内嵌kv）
│   ├── audit.py                     ← 审计 JSONL + 划拨台账
│   └── audit_logs/                  ← mcp_audit.jsonl + stock_ledger.jsonl（gitignored）
├── tests/test_phase2.py             ← Step 4.1 自检套件（25 用例）
├── _tools/phase2_archive.py         ← 归档再生成器（dry-run 支持）
├── _tools/phase2_quarantine.py      ← 凭证隔离再生成器（幂等）
├── _tools/phase2_build_kb_apis.py   ← kb/apis 再生成器（契约变更后重跑）
├── .gitignore                       ← 敏感/归档/HAR/.cptr 全覆盖
├── env.example                      ← 环境变量模板
└── kit/api.py                       ← 已改造：token 走 env（YTLC_TOKEN→受限文件回退）
```

## 2. Step 1 结果：归档与凭证隔离

### 2.1 归档（61 疑似 → 68 实际归档）

审计 §4.1 列 61 个；执行时按清单精确核对为 **68 个**（含 `_recon_phase1/` 9 个前次会话遗留、2 个 .lock、`TRUNC(SYSDATE)` 空文件等），全部 `shutil.move` 进 `_archive_phase1/<分组>/`，**未删除任何文件**；`MANIFEST.md` 记录原路径/大小/md5（>8MB 大文件跳过 md5）供回滚。

### 2.2 凭证（4 处暴露 → 0 明文残留）

| 原暴露点 | 处置 | 验证 |
|---|---|---|
| `config_ocs.json` / `config_preprod.json` db.password 明文 | 就地替换为 `enc:v1:`（复用 oracle_conn_kit 自带加密，**加密→解密往返验证后才写盘**） | `kit.db` 无改动照常工作（live 联调 SELECT 1 FROM DUAL PASS）；全库 grep 明文密码指纹（已脱敏表示）仅剩审计报告/聊天记录（见 §5） |
| `apifox_credential.txt`（活 token） | 迁入 `.secrets_quarantine/` | 根目录已不存在 |
| `YTLC-BETA.json` 内嵌活 token | 迁入 `.secrets_quarantine/`（重命名 `*.apifox_env_export.json`） | 同上 |
| `kit/api.py:20` 硬编码 BSS token | 删除字面量；`get_token()` 改为 env `YTLC_TOKEN` → 受限 `env_extract.json` 回退 | `bss_api_read` live 联调业务码 2035（非 401）——**隔离后 token 仍有效** |
| 39.7MB HAR（含登录流量） | 归档至 `_archive_phase1/10_har_captures/` + gitignore；**最终销毁待数据负责人批准** | MANIFEST 有 md5 溯源 |

配套：`.gitignore` 覆盖 `.secrets_quarantine/`、`_archive_phase1/`、`*.har`、`10.26.128.13_*.txt`、`env.local`、`Default module.openapi.json`、`.cptr/`、docx/zip；`env.example` 给出全部变量位（`CRM_PASSWORD` 从未落盘，无需迁移）。

## 3. Step 2 结果：分层知识库（kb/）

| 层 | 条目 | 知识来源（可追溯） |
|---|---|---|
| `kb/schema/` | 归属模型（三 schema 铁律+列名勘误）、ACC_NBR、状态字典（ACC/PROD/SIM 全码表）、核心关联链（订户/订单/SIM/渠道+37 渠道字典）、CONFIG_ITEM_PARAM（V$SQL 归因表）、套餐字典 | db_discover*.txt 萃取 + brain 勘误节 + db_helper 模块头；每篇 YAML front matter 标注 `schema/access_mode/source_files/freshness` |
| `kb/apis/` | **179 op** 清洗索引（GET 59/POST 118/PUT 1/DELETE 1；read 59/write 120）+ **16 个已测接口富档案**（preconditions/related_tables/v26 血统） | `Default module.openapi.json` 解析 + INDEX/brain/v26 报告回填；**151 处失效示例 token 未复制**，`auth_type=env_token_header` 统一标注 |
| `kb/rules/` | 黄金规则 v2.0（8 条，含 2 条 Phase 2 新增；生命周期列取代删除线）；**冲突登记表 C1~C7**：dealerBranchCode 分流裁决、`v27_retest_7193→Test_7193` 改写、7193 口径（以 summary.json 为准，max_repro=2000ms）、brain 双份去重、task_progress 双位置、INDEX 大小写、TRUNK 权威环境 | agent_sop/INDEX/shared_brain 三方比对裁决 |
| `kb/playbooks/` | newConnection 六偏差处方、changeMsisdn 1011→0 排障链、termination eligibleCheck 双语义、setAutoReload 7193（错误码目录+基线恢复铁律）、queryMsisdnList DEF-1/2/3(+4) 档案+验收流程、环境事实卡 | brain 处方节（去重后）+ v26 报告 + Retest_Guide |

**剥离原则执行**：稳定规范→静态索引；高时效资源池（号码/客户）→不进索引走 `db_query` 实时查；单轮流水→归档不检索。原文 `shared_brain.md`/`INDEX.md` 冻结为审计底稿（Phase 1 §6-Q4 的建议方案已落地）。

## 4. Step 3 结果：MCP Server（8 Tool）

实现：`mcp_server/server.py`，基于 **mcp 2.2.0 `MCPServer`**（v2 已将 FastMCP 更名，本实现按 2.x API 编码）。

### 4.1 Tool 清单（list_tools 实测注解）

| Tool | 注解 | 关键防呆 |
|---|---|---|
| `db_schema_discover` | `readOnlyHint=True` | schema 限 CC/CC2/CRM/YTLC_MIG；可附 kb 知识块 |
| `db_query` | `readOnlyHint=True` | 单条 SELECT 强制（关键字黑名单+开头白名单+多语句拒绝+`(SELECT(INSERT…))` 伪装拒绝）；`FETCH FIRST` 限流（默认 100 行）；datetime 序列化；输出过脱敏 |
| `openapi_lookup` | `readOnlyHint=True` | 读 kb/apis/index.json；auth_warning 常驻；path/关键词/access_mode 过滤 |
| `crm_auth` | `readOnlyHint=True` | `get_token/force_refresh/evict` 三 action；evict 走 `authed_post` 唯一合法通道；token 只回掩码 |
| `bss_api_read` | `readOnlyHint=True` | **写接口名单正则拒绝**；env 白名单校验；自动注入 Authorization/requestId；errorMsg 截 50 字符（kit.errwin 铁律） |
| `config_toggle_evict` | `destructiveHint=True` | 值约束 Y/N；**confirmed!=true 仅返回 current→target 预览**；执行后强制 evictNode |
| `stock_mirror_ops` | `destructiveHint=True` | 收编 `test_scenarios.allocate_org_stock/release_t_state/restore_allocations` **原函数**（零平行实现）；release_t 必须显式号码清单（**禁批量释放 CRM 存量 T≈580 万**）、上限 50/次；allocate 上限 20；台账 `stock_ledger.jsonl` |
| `baseline_restore` | `destructiveHint=True` | day 1-28 前置校验（1011 陷阱）；未确认仅三步计划预览（不发任何 HTTP）；执行后终态复核 queryAutoPaymentStatus |

### 4.2 统一横切面（全部 8 Tool）

- **输出**：`{"ok", "data"/"error"}` 结构化 JSON，UTF-8（服务器不重包 stdout，SDK 2.x 自管 fd0/1 编码——修复了双重 TextIOWrapper 导致的协议通道损坏）。
- **脱敏**：出口统一过 `redact.py`（敏感键/裸 base64/内嵌 Authorization·password kv）。
- **审计**：`mcp_server/audit_logs/mcp_audit.jsonl`（ts/tool/args(脱敏)/ok/duration/摘要）。
- **环境白名单**：`YTLC_ALLOWED_ENVS`（默认 BETA,TRUNK）；写类仅 BETA 落地；未知/越权环境直接拒绝（测试覆盖）。
- **不新增平行实现**：DB=kit.db(oracle_conn_kit)；HTTP=kit.api（env 作用域包装，不再 monkey-patch 全局 BASE_URL）；CRM=crm_auth.manager；划拨=原 scenario 函数。

### 4.3 联调结果（2026-12-11 实测）

| 项 | 结果 |
|---|---|
| stdio 端到端握手+list_tools（stdio_client 客户端） | ✅ 8 工具+注解正确 |
| `openapi_lookup` 协议往返 | ✅ 结构化 JSON |
| `db_query "SELECT 1"`（真 Oracle，enc:v1 解密链路） | ✅ rows=[[1]] |
| `db_query` 三 schema 表计数 | ✅ CC2:4256 / CRM:2425 / CC:4244 |
| `bss_api_read queryOrderHis`（真 BETA） | ✅ HTTP 200，业务码 2035（token 有效），errorMsg 已截断 |
| `crm_auth`（无凭据环境） | ✅ 优雅报错 `CRM_BASE_URL is not set`（凭据仅 env，符合设计） |
| 写 3 Tool 确认拦截 | ✅ 5 个拦截用例全过（见 §6） |

## 5. Step 4 结果：自检套件（tests/test_phase2.py）

**25 用例：23 passed / 2 skipped（live 需 `MCP_LIVE=1`+凭据）**，全部离线可跑（不依赖内网/DB）：

- **A 检索（3）**：来源引用格式、冲突裁决排名第一、幽灵路径改写、domain/schema 过滤。
- **B 脱敏（5）**：敏感键/内嵌 kv/裸 token 掩码；config 无明文+enc:v1 存在；kit/api.py 无硬编码 token；.gitignore 覆盖面。
- **C 只读工具（6）**：openapi_lookup 真调用+四元数据字段；DML/多语句/GRANT/EXEC/伪装函数全拒绝；写接口名单拒绝；白名单拒绝；注解断言。
- **D 写确认拦截（6）**：config_toggle 预览模式 **monkeypatch 证明 UPDATE/evictNode 未被调用**；非法值拒绝；release_t 无清单拒绝+上限拒绝；baseline_restore 预览零 HTTP+day 越界拒绝。
- **E 产物（2）**：归档/隔离/kb/mcp 文件存在性；MANIFEST 68 计数。
- **live（2，门控）**：真库 db_query ✅；crm_auth 需运行环境注入 `CRM_*`（本会话 shell 无凭据，按设计跳过/优雅报错）。

> 注：审计报告正文与宿主聊天记录（`.cptr/`）中历史性提及的密码字符串属**底稿与日志证据**，未在任何新增代码/配置/知识文件中出现；`updated: 2026-12-11` 的 kb 文档均无敏感值。

## 6. MCP 配置接入方式

### 6.1 运行

```bash
cd "C:\Users\User\Desktop\Enabling\Apifox agent"
# 先注入环境变量（见 env.example；至少 YTLC_TOKEN；写类/CRM 需 ORACLE_*/CRM_*）
python -m mcp_server.server              # stdio（Claude Desktop / Cline / 通用 MCP 客户端）
python -m mcp_server.server --http --port 8000   # streamable-http → http://127.0.0.1:8000/mcp
```

### 6.2 Claude Desktop / Cline（stdio）

```json
{
  "mcpServers": {
    "apifox-agent-bss": {
      "command": "python",
      "args": ["-m", "mcp_server.server"],
      "cwd": "C:\\Users\\User\\Desktop\\Enabling\\Apifox agent",
      "env": { "YTLC_TOKEN": "<env-token>", "YTLC_ALLOWED_ENVS": "BETA,TRUNK",
               "CRM_BASE_URL": "http://10.26.128.13:9110",
               "CRM_USERNAME": "<user>", "CRM_PASSWORD": "<pwd>" }
    }
  }
}
```

### 6.3 OpenWebUI

- **原生（推荐，OpenWebUI ≥ 0.6.x 支持 Streamable HTTP MCP）**：先以 `--http --port 8000` 启动，然后在 Settings → Admin Settings → Tools → Add Connection 填 `http://127.0.0.1:8000/mcp`（无需鉴权，仅限本机回环）。
- **旧版走 mcpo 代理**：`pip install mcpo && mcpo --port 8001 -- python -m mcp_server.server`，OpenWebUI 以 OpenAPI 连接 `http://127.0.0.1:8001`。
- 工具即出现在对话的"工具"区；**写类工具首次调用只会返回变更预览**，需在参数里显式 `"confirmed": true` 才执行。

### 6.4 RAG 检索使用方式（kb/search.py）

```bash
python kb/search.py "dealerBranchCode 冲突 废止"            # 关键词 BM25
python kb/search.py "ACC_NBR" --domain db-schema --schema CRM
python kb/search.py "换号" --source-file TC-10 --top 5 --json
```

返回片段带 `来源=文件#行号` 引用；同文片段自动去重（brain 双份问题）；`v27_retest_7193` 自动改写 `Test_7193`。MCP 侧 `openapi_lookup`/`db_schema_discover(knowledgebase=true)` 直接消费 kb/。

## 7. 剩余待确认项（需人类技术负责人）

| # | 事项 | 建议 |
|---|---|---|
| 1 | `APIFOX_TOKEN` 轮换 | 已隔离但曾长期明文落盘，建议作废重发 |
| 2 | 39.7MB HAR 最终销毁 | 证据提取已完成（crm_auth 代码化），批准后可粉碎 `_archive_phase1/10_har_captures/10.26.128.13_login.txt` |
| 3 | `YTLC_ALLOWED_ENVS` 生产白名单 | 当前默认 BETA,TRUNK；preprod 是否纳入由负责人定 |
| 4 | 写工具自动执行策略 | `stock_mirror_ops.allocate`/`baseline_restore` 是否允许"快照+台账"下免人工确认（现为强制 confirmed=true） |
| 5 | 7193 灰区口径产品裁定 | 已按结构化证据取 `max_repro=2000ms`（C3），产品最终定性后回写 kb |
| 6 | CRM 凭据投放方式 | crm_auth 只读 env；MCP 常驻进程（OpenWebUI 场景）需在服务层注入 `CRM_*` |
| 7 | 修复版本部署通知 | 部署后先 ch2 金丝雀 30s 再跑 Retest_Guide §5 全套；完成后更新 DEF-1/2 状态 |

## 8. 回滚指引

- 归档回滚：按 `_archive_phase1/MANIFEST.md` 的原路径逐条 move 回根目录（脚本 `_tools/phase2_archive.py` 的分组清单即映射表）。
- 凭证回滚：`.secrets_quarantine/env_extract.json` 内含原值（受限文件）；config 的 `enc:v1:` 由 oracle_conn_kit 透明解密，无需回滚。
- kb 重生成：契约变更后 `python _tools/phase2_build_kb_apis.py`（KNOWN 富知识在脚本内维护）。
