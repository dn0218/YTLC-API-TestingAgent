# 部署优化 · 现状基线清单（DEPLOY BASELINE INVENTORY）

> **性质**：C0 冻结快照，**覆盖更新式**——每次 C0 重扫整体重生成本文件，不追加、不产生第二份同名清单。
> **冻结戳**：2026-12-16｜branch `main`｜HEAD `f460a76`（2026-12-14 11:14 +0800 "docs+infra: MCP & RAG architecture standard deployment docs (Phase 3 governed)"）
> **远程**：`git@github.com:dn0218/YTLC-API-TestingAgent.git`｜tracked 323
> **配套账本**：`DEPLOY_STATUS_LEDGER.md`（C0~C6 状态唯一事实源）
> **采集方式**：全部只读探测（git/netstat/netsh/schtasks/源码 grep/网关 openapi），零代码改动、零系统配置注册。

---

## 1. MCP 工具面（8 Tool，源码 + 网关双验）

| 类别 | 工具 | 注册位置 |
|---|---|---|
| 只读 5（readOnlyHint=True） | `db_schema_discover` / `db_query` / `openapi_lookup` / `crm_auth` / `bss_api_read` | mcp_server/server.py#L223~395 |
| 写 3（destructiveHint=True，未确认一律 preview_only） | `config_toggle_evict` / `stock_mirror_ops` / `baseline_restore` | mcp_server/server.py#L434~605 |

- 横切面（8 Tool 全量强制）：`audit_wrap`→mcp_audit.jsonl；`redact_obj` 出口脱敏；统一信封 `{ok, data|error}`；环境白名单 `YTLC_ALLOWED_ENVS=TRUNK,PREPROD`；10.25.0.0/16 五层硬拦截；SQL 单条 SELECT 防呆 + `MCP_DB_MAX_ROWS=100`。
- **缺口（C1 证据）**：`kb_search` 不存在——server.py 全文无 `name="kb_search"`（实码 grep 0 命中）；网关 openapi 恰 8 paths。
- 网关活性双验：`http://127.0.0.1:8010/apifox-agent-bss/openapi.json` = 8 paths，title `apifox-agent-bss 2.0.0`。

## 2. 传输形态

| 项 | 现状 | 证据 |
|---|---|---|
| 服务端传输 | **stdio 唯一**（治理 #6）：`server.run(transport="stdio")`；main() 无 argparse/`--http` 分叉（has_http_fork=False） | mcp_server/server.py 实码 |
| HTTP 形态 | 外层网关代理：**mcpo**（uvx）127.0.0.1:8010 活跃，OpenAPI/REST 性质（面向 OpenWebUI，17/17 e2e PASS）；Tool 端点 401/403 鉴权，/docs 公开为上游默认 | netstat LISTENING PID 18168；`_tools/mcpo_e2e_result.json` |
| mcp-proxy | **未安装**（where/uv tool list 均无）→ C2 目标 | 本机探测 |
| 禁触项 | **8000 端口 = cptr.exe 自身后端**（PID 随次变化），绝禁触碰 | netstat + 记忆铁律 |

## 3. 依赖版本（实测本机）

| 组件 | 版本 |
|---|---|
| OS | Windows 11（10.0.26300.10251） |
| Python | 3.14（`C:\Python314\python.exe`，主用）+ 3.12 备 |
| mcp / mcp-types | 2.2.0 / 2.2.0 |
| oracledb | 1.4.2（thin，免 Oracle Client） |
| requests / pytest | 2.34.2 / 9.1.1 |
| uv | 0.12.7 |
| 启动命令 | `python -X utf8 -m mcp_server.server`（UTF-8 铁律） |

## 4. 服务器现状（当前 = 本机 Windows 暂代）

| 项 | 现状 | 证据 |
|---|---|---|
| 服务化 | **无**：无 systemd 概念对应物、无 NSSM、无 Windows 服务注册；mcpo 由 `start_mcpo.bat`/`_tools/mcpo_start.py` 手动拉起 | tasklist/schtasks |
| 定时任务 | **无项目相关**（schtasks 仅 `\cptr-server`、`\cptr-watchdog` 属 cptr 自身；cptr automations 0 条） | schtasks /query + list_automations |
| 端口暴露 | 8010 仅 `127.0.0.1` 监听（不对外）；8000 = cptr 后端 | netstat -ano |
| 防火墙 | Domain/Private/Public 三 profile **全 ON**；**无任何 8010/8000/9097/9110/11521 入站放行规则** = 零公网暴露 ✅ | netsh advfirewall show rule 全量 grep |
| 备份 | **无机制**（唯一不丢保障 = stock_ledger.jsonl 永不清理） | 探测无备份脚本/任务 |
| 审计日志 | 轮转活跃：30 天 / 50MB / 留 3 代（env 与代码默认一致）；mcp_audit.jsonl 2.0MB；stock_ledger.jsonl 56.8KB **永不清理** | `.mcpo.env` + `docs/GOVERNANCE.md` #6 |
| 内网依赖可达面 | TRUNK BSS `10.26.128.14:9097`、Oracle OCS `10.26.128.2:11521`、CRM Portal `10.26.128.13:9110`（e2e 17/17 佐证连通） | e2e 记录 |

## 5. 凭据位置（git ls-files 零凭据 ✅）

| 位置 | 内容 | 状态 |
|---|---|---|
| `.mcpo.env` | 11 键：MCPO_API_KEY / YTLC_TOKEN / YTLC_ALLOWED_ENVS / YTLC_TRUNK_BASE_URL / MCP_AUDIT_×3 / MCP_DB_MAX_ROWS / CRM_BASE_URL / CRM_USERNAME / CRM_PASSWORD | gitignored，仅键名入档 |
| `.secrets_quarantine/` | apifox_credential.txt、env_extract.json（YTLC_TOKEN/APIFOX_TOKEN/APIFOX_PROJECT_ID）、YTLC-BETA.apifox_env_export.json + QUARANTINE_MANIFEST.md 处置记录 | gitignored |
| `config_ocs.json` / `config_preprod.json` | enc:v1 密文；键结构 db/ssh/api/redis/crm_db/ssh2/ssh3/ssh4 | gitignored，仅 example 模板入库 |
| 运行 env | CRM_PASSWORD 从未落盘 | 隔离区记录 |
| 待办 | APIFOX_TOKEN 建议轮换；39.7MB HAR 销毁待数据负责人批准 | QUARANTINE_MANIFEST.md |

## 6. kb/ 检索入口（RAG）

- **CLI 统一入口**：`python kb/search.py <query> [--domain db-schema|api|rules|playbook] [--schema CC|CC2|CRM] [--access-mode] [--source-file] [--top N] [--json]`
- **关键函数**（kb/search.py）：`load_corpus()`#L71、`tokenize()`#L94、`ghost_rewrite()`#L100、`BM25`#L107、`score()`#L132、`chunk_matches_filters()`#L146、`main()`#L168
- 算法 BM25-lite（k1=1.5, b=0.75）零依赖；8 行分块；结果一律带 `文件#L起-止` 溯源；同 hash 去重 + 幽灵路径改写
- **MCP 消费点**：`openapi_lookup` 直读 kb/apis/index.json（179 op）；`db_schema_discover(knowledgebase=true)` 附 kb/schema 清单；**无 kb_search 工具**（→ C1）
- 语料边界：仅 `kb/**.md` + `INDEX.md` + `agent_sop.md`；HAR 与 `_archive_phase1/` 绝不入索引
- 性能现状：每次调用现建索引（无缓存），38 篇 md 约 1~2s

## 7. 测试门禁

| 门禁 | 命令 | 最新实测 |
|---|---|---|
| 离线回归（治理 #7） | `python -m pytest tests/test_phase2.py tests/test_phase3.py -q` | **52 passed, 2 skipped**（2026-12-16，11.53s）✅ |
| live 冒烟 | `MCP_LIVE=1` + `-m live`（pytest.ini markers: scenario/live） | 门控未开 |
| stdio 链路冒烟 | `_tools/phase3_openwebui_smoke.py` | 11/11 PASS（2026-12-11） |
| mcpo e2e | `_tools/mcpo_e2e.py` | 17/17 PASS（2026-12-13） |
| 推送前扫描 | `_tools/prepush_scan.py` | 零命中要求 |

## 8. 工作区现状（如实记录，C0 未动任何代码）

- dirty：`INDEX.md`、`apis/queryMsisdnList/history.json` 2 处修改——均为历史测试轮 SOP 第 5 步日志沉淀写回，**非业务代码**。
- untracked 156：测试证据碎屑（Test_7036/、_tools 脚本、v26_* 报告目录等），均已 gitignore 或待推送。
- 业务代码（mcp_server/ kit/ common/ apis/ scenarios/）与 HEAD 一致，C0 零触碰。

## 9. C1~C6 缺口映射（蓝本 docs/DEPLOY_TRAE_TEAM.md §2.2 六项差距）

| 卡 | 缺口 | 基线证据 |
|---|---|---|
| C1 | RAG 工具面断裂：无 kb_search Tool | §1 工具面 8 个实码+网关双验 |
| C2 | 传输：mcp-proxy 网关未立（Trae 唯一兼容路径） | §2 mcp-proxy 未装；mcpo 非 MCP 协议传输 |
| C3 | 凭据集中：尚未上服务器（现全在本机 env/隔离区） | §5 凭据三处本机落位 →（C3 已落地本机形态：`.mcp_proxy.env` 16 键 600 ACL + kit/db.py env 桥，见 C3 报告） |
| C4 | 并发：单实例单 stdio 子进程串行 | §4 无 nginx、单实例 |
| C5 | 审计归因：单一共享 MCPO_API_KEY | §5 键清单 |
| C6 | kb/契约更新 runbook + .trae/rules 不存在 | 无该二文件；缓存清理语义未演练 |

## 10. 固定约束（C0 冻结，全卡片生效）

1. **治理 #6**：服务端固定 stdio 不改；HTTP 形态一律外层网关代理实现。
2. **不公网暴露**：Trae 云任务不接入；防火墙不放行公网。
3. **不碰 10.25.x.x** 商用网段（五层拦截是底线不是待改项）。
4. **凭据不入库**：仅 env / gitignored 隔离区 / enc:v1 本地密文文件。
5. **8000 端口 = cptr.exe 后端，绝禁触碰**。
6. **每卡交付前** `pytest tests/` 全绿（治理 #7）。
