# PHASE3_ROLLOUT_REPORT — 治理落地、日志配置核查与真实链路联调

> 执行时间：2026-12-11 ｜ 权威治理口径：`PHASE3_GOVERNANCE_DECISIONS.md`
> 回归门禁（决策 #7）：`pytest tests/test_phase2.py` = **34 passed / 0 failed**（含 MCP_LIVE=1 全量）
> 端到端冒烟：**11/11 PASS**（真实 stdio 子进程链路）

---

## 1. 任务一：治理落盘与日志配置核查

### 1.1 治理拍板 → 代码级强制（非文档约定）

| 拍板 | 落点 | 验证 |
|---|---|---|
| #1 白名单仅 TRUNK/PREPROD | `server.ALLOWED_ENVS` 默认 `TRUNK,PREPROD`；BETA 请求显式拒绝；PREPROD 未配 `YTLC_PREPROD_BASE_URL` 显式拒绝 | 测试 `test_env_whitelist_beta_removed` / `test_preprod_unconfigured_rejected` ✅ |
| #1 `10.25.x.x` 商用网段拦截 | `guard_commercial_target()` 五层边界：HTTP base_url / bss_api_read 参数值 / path / CRM 主机 / DB 主机（`_guard_db_host` 防配置漂移）；命中**不发起任何网络请求** | 测试 `test_commercial_target_detection`（含 `10.256.1.1` 不误判、域名不误判）/ `test_commercial_target_blocked_via_params` ✅；端到端冒烟步骤 7 ✅ |
| #2 写分级 | `mcp_server/config.py`：免确认白名单仅 `config_toggle_evict`，且需 env `YTLC_AUTOCONFIRM_LOW_RISK=1`；`baseline_restore`/`stock_mirror_ops` 永不豁免；另加金额>1000000 分硬闸 | 测试 `test_autoconfirm_gate` ✅；冒烟步骤 8~10 未确认=预览 ✅ |
| #3 凭证/HAR | 无新增暴露；`crm_auth` 在无凭据环境优雅报错（token 绝不回显）；HAR 在归档区且不在检索语料 | `kb/search.py` 语料仅 `kb/`+`INDEX.md`+`agent_sop.md`（代码核查）✅ |
| #4 brain append-only | 未触碰 `shared_brain.md` / `kit/brain.py` | — |
| #5 冲突口径 | `kb/rules/conflict_register.md` C3 已按 summary.json 口径；本报告 §3 实测再次印证 | ✅ |
| #6 固定 stdio + 日志保留 | `main()` 移除 `--http` 分叉（`test_stdio_transport_fixed` 扫描源码断言 ✅）；**审计日志保留策略从"无（无限增长）"补齐为可配置**：`MCP_AUDIT_RETENTION_DAYS=30` / `MCP_AUDIT_MAX_MB=50` / `MCP_AUDIT_ROTATE_KEEP=3`，append 懒执行（大小每查、按龄每 100 条）；**台账 stock_ledger.jsonl 豁免清理** | 测试 `test_audit_retention_rotation_and_age`（轮转+过期清理+台账豁免）✅ |
| #7 回归门禁 | 本报告开头数字；改动后每轮执行 | ✅ |

治理文本落盘：`PHASE3_GOVERNANCE_DECISIONS.md`（7 条+实现映射）、`kb/rules/phase3_governance.md`（检索层可命中）、`env.example` 全量同步（含新 env 位与注释）。

**核查结论（改前状态）**：`mcp_server/audit.py` 原实现为纯 append、无任何保留/轮转参数 → 已按上表补齐；`mcp_audit.jsonl` 历史文件（Phase 2 联调产生）默认 30 天后自动回收，台账不受影响。

### 1.2 兼容性修复（改动带出的回归）

- `_get_kit_api` 类作用域 NameError（`base_url = base_url` RHS 解析类局部）→ 别名捕获修复，TRUNK live 请求恢复 200。
- 默认环境兜底 BETA→**TRUNK**（BETA 移出白名单后原兜底必报错）：`_check_env` 与 `bss_api_read` 签名默认值，`test_default_env_is_trunk` 锁定。
- Phase 2 的 `test_live_crm_auth` 改为环境自适应（有 `CRM_*` 凭据→验真 token；无→验优雅报错）——本会话 shell 无 CRM 凭据，符合治理 #3。

## 2. 任务二：OpenWebUI 接入形态端到端冒烟

**环境事实**：本机无 Docker/浏览器 OpenWebUI 实例（8000 端口进程为用户自有负载，**全程未触碰**）。因此以 **MCP 官方 ClientSession + stdio_client 真实子进程**复现 OpenWebUI(≤0.5)/MCPO/Cline 的接入协议路径（`_tools/phase3_openwebui_smoke.py`，可重复执行）。

**结果 11/11 PASS（总耗时 11.6s，单工具往返 <2s）**：

| # | 验证项 | 结果 | 关键证据 |
|---|---|---|---|
| 1 | stdio `initialize` 握手 | ✅ | server=`apifox-agent-bss` v2.0.0，协议 2025-11-25 |
| 2 | `tools/list` 8 工具 | ✅ | 名称+注解齐备 |
| 3 | `db_schema_discover` ACC_NBR@CRM | ✅ | owners=['CRM']，26 列 |
| 4 | `db_query` SELECT 1 | ✅ | rows=[[1]]（enc:v1 凭证链路） |
| 5 | `openapi_lookup` | ✅ | access_mode=read + auth_type=env_token_header |
| 6 | `crm_auth`（无凭据环境） | ✅ | 优雅报错 `CRM_BASE_URL is not set`，无泄密 |
| 7 | `bss_api_read` @TRUNK | ✅ | HTTP 200，resultCode=2035（链路+token 正常） |
| 8 | **10.25.x.x 商用目标拦截** | ✅ | 参数含 `http://10.25.3.1:9097/x` → 拦截，零网络请求 |
| 9 | `config_toggle_evict` 未确认 | ✅ | `stage=preview_only`，would_change 完整 |
| 10 | `baseline_restore` 未确认 | ✅ | 三步计划预览，零 HTTP |
| 11 | `stock_mirror_ops release_t` 未确认 | ✅ | T 态计数预览 |

**OpenWebUI 真机接入步骤**（治理 #6 固定 stdio 后的推荐形态）：

```bash
# 方式 A（OpenWebUI 通用）: mcpo 代理包壳（mcpo 以 stdio 拉起本服务器，不改变服务端形态）
pip install mcpo
set YTLC_TOKEN=...& set YTLC_ALLOWED_ENVS=TRUNK,PREPROD
mcpo --port 8010 -- python -m mcp_server.server
# OpenWebUI → 管理面板 → Tools → Add Connection → http://127.0.0.1:8010
```
（本机已验证 stdio 服务器可被 MCP 客户端正常拉起与调用，即 mcpo/OpenWebUI 所依赖的同一协议面；待有浏览器实例时按上两行即可接入。）

## 3. 任务三：典型场景实测对比

**场景选择依据**：「queryMsisdnList 渠道/网点维度测试的前置库存就绪判定」——Phase 1 R1 在此**整轮误判**（划拨只写 CC、未核对服务读取侧 CRM.ACC_NBR），并催生 18 个 `db_discover*.txt` 快照脚本（耗 Token 之首）。执行脚本：`_tools/phase3_scenario_walkthrough.py`（可重复）。

**执行链与实测数据（2026-12-11）**：

1. **查 kb（1.18s）**：检索"三 schema 镜像 CRM.ACC_NBR 划拨 铁律" → Top3 带引用命中：
   `kb/schema/README.md#L1-8`（score 22.3）、`kb/playbooks/queryMsisdnList_defects.md#L24-26`（R1 误判纠正）、`kb/schema/acc_nbr.md#L1-5`
2. **MCP 实时核对（2.13s，2 次只读调用零副作用）**：
   - `db_schema_discover(ACC_NBR@CRM)`：ok，26 列（0.82s）
   - `db_query` 单条 UNION 画像 SQL（1.31s）：CRM 公共池=42011 / CC 公共池=552 / org 63656=5 / org 41668=5 / org 41670=0 / 软锁 T(011 段)=580.7 万
3. **结论**：`READY`——公共池充足；CC↔CRM 数据**实时不同步（552 vs 42011）当场复现 R1 误判根因**，判定一律以 CRM 为准；网点腿 org 63656 有 5 个就绪号；渠道腿 41668 有 5 个残留（上轮还原不完全，复测 DEF-1 前无需再划拨）；41670 空（ch24 场景需先划拨）；CRM 存量 T≈580 万为业务状态禁批量释放（与 kb/playbooks 口径一致）。

**对比量化**：

| 维度 | Phase 1 方式 | Phase 3 方式 |
|---|---|---|
| 知识获取 | 18 个快照脚本逐个跑 + 通读 724 行 brain（曾因列名勘误藏在中段而 ORA-00904 白查） | kb 检索 1.18s，Top3 带行号引用可溯源 |
| 状态核对 | 手写划拨+多轮 V$SQL 归因（还写错 schema 误判一轮） | 2 次 MCP 只读调用 2.13s，零副作用 |
| 准确性 | R1 结论被 R2 推翻 | 服务读取侧/映射组织/禁批量释放铁律全部与 kb 实证一致，实时数据自证 |
| Token 成本 | 每轮上下文重建 60~120KB（brain 全文） | 检索片段<2KB + 结构化 JSON |

## 4. 遗留与移交

1. **OpenWebUI 真机回归**：待浏览器实例可用后按 §2 两行命令接入，跑同一 `phase3_openwebui_smoke.py` 期望 11/11。
2. `YTLC_PREPROD_BASE_URL` 尚未配置 → PREPROD 工具调用显式拒绝（按拍板 #1）；地址确认后填入即启用。
3. `config_toggle_evict` 免确认开关默认关闭；如启用需 env `YTLC_AUTOCONFIRM_LOW_RISK=1`（审计日志照记）。
4. 审计日志 30 天保留从下次 append 起懒生效；如需立即回收历史文件：`python -c "from mcp_server import audit; print(audit.enforce_retention())"`。
