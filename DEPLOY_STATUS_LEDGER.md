# 部署优化 · 状态账本（DEPLOY STATUS LEDGER）

> **性质**：C0~C6 部署优化卡的**唯一状态事实源**（幂等账本）。每卡一条目：唯一幂等键 + 状态 + 产物指针 + 验收记录。
> **更新纪律**：只更新对应卡的行（状态/时间/验收栏），不重复建档、不改历史验收记录（append 语义仅限验收栏内追加一行）。
> **蓝本**：`docs/DEPLOY_TRAE_TEAM.md`（方案权威）；**基线**：`DEPLOY_BASELINE_INVENTORY.md`（C0 冻结快照）。
> **生效**：2026-12-16｜每卡交付前 `pytest tests/` 全绿（治理 #7）。

---

## 0. 账本与卡图

| 卡 | 主题 | 幂等键 | 状态 | 产物指针 |
|---|---|---|---|---|
| C0 | 基线冻结与状态账本 | `LEDGER-C0-BASELINE` | ✅ DONE（2026-12-16） | `DEPLOY_BASELINE_INVENTORY.md` + 本账本 |
| C1 | 新增第 9 个只读 Tool `kb_search`（RAG 通道接通，含进程内索引缓存） | `LEDGER-C1-KB-SEARCH-TOOL` | ✅ DONE（2026-12-16） | server.py 第 9 Tool + `_KB_INDEX_CACHE` + tests A2 组×5 + mcpo 9 paths e2e 18/18 |
| C2 | 传输网关 mcp-proxy（Trae 兼容 Streamable HTTP；mcpo 保留并存） | `LEDGER-C2-MCP-PROXY-GATEWAY` | ✅ DONE（2026-12-17） | 4 脚本 + e2e 22/22 + 自愈闭环实测 + 门禁 57p2s，详见 `_tools/C2_MCP_PROXY_GATEWAY_REPORT.md` |
| C3 | 凭据集中到服务器 env（600 权限）+ 同事仅持 Bearer key | `LEDGER-C3-CREDENTIALS-CENTRAL` | ✅ DONE（2026-12-17） | env 案 + 4 脚本 + 验收 8/8，详见 `_tools/C3_CREDENTIALS_SECURITY_REPORT.md` |
| C4 | 24/7 运维闭环：健康探针/自愈/每日备份/日志查询/告警 | `LEDGER-C4-OPS-CLOSEDLOOP`（卡片幂等键 `C4.ops.v1`） | ✅ DONE（2026-12-17） | 验收 19/19 + 门禁 77p2s，详见 `_tools/C4_OPS_CLOSEDLOOP_REPORT.md` |
| C5 | 同事接入与行为一致性（接入模板/项目规则/token 分发与轮换） | `LEDGER-C5-AUDIT-PERSONA`（卡片幂等键 `C5.onboarding.v1`） | ✅ DONE（2026-12-18） | 模板+规则+接入文档+登记表+验收 7/7，详见 `_tools/C5_TEAM_ONBOARDING.md` |
| C7 | 并发扩展：N 实例 + nginx 按 Mcp-Session-Id 粘性（原 C4 编号顺延，键不变） | `LEDGER-C4-CONCURRENCY-NINSTANCES` | ⬜ NOT_STARTED | 计划：docs/DEPLOY_TRAE_TEAM.md §4 P1 |
| C6 | kb/契约更新 runbook + `.trae/rules/project_rules.md`（扩展为收尾卡：全量回归+治理核对+Runbook+遗留决策+残留核查） | `LEDGER-C6-RUNBOOK-TRAERULES`（卡片幂等键 `C6.final.v1`） | ✅ DONE（2026-12-18） | `docs/RUNBOOK_OPS.md` v1.0 + `_tools/C6_FINAL_ACCEPTANCE_REPORT.md`，详见本账本 C6 条目 |

**回答"哪些卡已完成"**：C0~C6 全部完成（C6 收尾卡 2026-12-18 DONE）；C7 = 明确跳过（当前阶段，触发条件=出现排队）。

---

## 1. 逐卡条目

### C0 — 基线冻结与状态账本 `LEDGER-C0-BASELINE` ✅

- **状态**：DONE（2026-12-16）
- **产物**：
  - `DEPLOY_BASELINE_INVENTORY.md`（覆盖更新式基线，冻结戳 2026-12-16 / main / f460a76）
  - `DEPLOY_STATUS_LEDGER.md`（本文件）
- **验收记录**：
  1. ✅ 状态账本存在，C0~C6 每卡唯一幂等键（见 §0 表）。
  2. ✅ 基线清单覆盖验收要求全维度：工具面（8 Tool 实码+网关双验）／传输（stdio 唯一、无 --http 分叉）／凭据位置（.mcpo.env / 隔离区 / config_ocs enc:v1 三处）／服务器服务（无服务化、无项目定时任务）／端口（8010 仅 127.0.0.1；8000=cptr 禁触）／防火墙（三 profile ON、无内网端口放行规则）／备份（无机制、台账兜底）／日志（审计轮转 30d/50MB/3 代）／测试门禁（52 passed 2 skipped 实跑 + smoke 11/11 + e2e 17/17 历史档）。
  3. ✅ 零业务代码改动：git dirty 仅既有 2 处历史沉淀（INDEX.md / apis/queryMsisdnList/history.json，HEAD 前已存在）；C0 全程只读探测。
  4. ✅ 零系统配置注册：未动服务/端口/防火墙/定时任务/automations。
  5. ✅ 治理红线冻结入档：#6 固定 stdio；不公网暴露；不碰 10.25；凭据不入库；8000 禁触；每卡门禁 pytest 全绿。
- **重跑判据（幂等防重）**：本账本存在且 C0 行 = DONE → 重跑 C0 时**SKIP**，直接回答"账本在、基线戳为 X"；仅当用户显式要求**重新扫基线**时覆盖重生 `DEPLOY_BASELINE_INVENTORY.md`（不产生第二份同名文件），账本 C0 验收栏追加一行新冻结戳，不改历史行。

### C1 — kb_search Tool `LEDGER-C1-KB-SEARCH-TOOL` ✅

- **状态**：DONE（2026-12-16）
- **幂等键判据**：`mcp_server/server.py` 出现 `name="kb_search"` ✅；tests 出现 kb_search 用例 ✅；验收 PASS ✅。
- **重跑判据（幂等防重）**：工具已注册（`name="kb_search"` 存在）+ `_KB_INDEX_CACHE` 存在 + tests A2 组存在且全绿 → 重跑 C1 时 **SKIP**，直接回答"工具在、验收记录见下"；不重复注册工具、不重复加同名测试、不覆盖已有工具定义。
- **基线证据**（开工前）：8 Tool 无 kb_search（源码 grep 0 命中；网关 openapi 恰 8 paths）；CLI 入口 `kb/search.py`（load_corpus/BM25/chunk_matches_filters 可复用）；每次现建索引无缓存。
- **产物**（已回填）：
  - `mcp_server/server.py` 第 9 Tool `kb_search`（readOnlyHint=True）+ `_kb_index_sig`/`_get_kb_index` 进程内缓存（语料 mtime/size 指纹失效重建）+ `_kb_search_impl` 与 CLI 同构实现（评分/过滤/去重/幽灵改写零平行实现）
  - `tests/test_phase2.py` A2 组 ×5 用例（注册注解 / 引用格式 / domain+schema 过滤 / 去重+幽灵改写 / 缓存复用 monkeypatch 证明）+ `test_tool_annotations` 增补 kb_search
  - `_tools/mcpo_e2e.py` 更新为 9 Tool 预期 + kb_search 引用格式检查 + crm_auth 双合规口径（有凭据→掩码 token 亦合规）
  - `_tools/mcpo_restart_c1.py`（安全重启+验证：kill 白名单绝不匹配 8000/cptr；`.mcpo.env` 既有值先回灌防凭据清空）
- **验收记录**（2026-12-16 实跑）：
  1. ✅ 现有 8 工具名称/入参/出参不变：`git diff mcp_server/server.py` 纯增量（新增 kb_search 块 + docstring 文案），无任何既有函数签名改动；A/B 测试对照不变。
  2. ✅ 治理 #6 固定 stdio 不变：`main()` 未动，无 `--http` 分叉（test_no_http_flags_in_main PASS）。
  3. ✅ 引用格式：`kb_search("dealerBranchCode 冲突 废止")` top1=`kb/rules/conflict_register.md#L1-5`（tests + HTTP 双验）。
  4. ✅ 过滤生效：`domain=db-schema&schema=CRM` 命中收敛（6 hits vs 无过滤 16 hits）；未知 domain 零命中。
  5. ✅ 去重：语料内真实重复对（8 份 kb/apis/*.md 同 hash Authorization 参数表）命中唯一，无重复 snippet。
  6. ✅ 幽灵路径改写：输出零 `v27_retest_7193` 残留，`Test_7193` 出现（conflict_register C2）。
  7. ✅ 缓存：第二次调用 `load_corpus` 0 重建（monkeypatch 计数证明）；语料变更自动失效重建（指纹机制）。
  8. ✅ 门禁：`pytest tests/test_phase2.py tests/test_phase3.py` → **57 passed, 2 skipped**（基线 52+2，新增 5 全绿，原 52 全绿）。
  9. ✅ 网关：mcpo 重启后 openapi **9 paths** 含 `/kb_search`；e2e **18/18 PASS**（含 kb_search 真调用）；杀进程白名单模式，8000/cptr 未触碰（重启日志留痕 `_tools/mcpo_restart.log`）。
  10. ✅ 审计：每次 kb_search 调用入 `mcp_audit.jsonl`（audit_wrap 统一包裹，输出过 redact_obj）。

### C2 — mcp-proxy 网关 `LEDGER-C2-MCP-PROXY-GATEWAY` ✅

- **状态**：DONE（2026-12-17）
- **幂等键判据**：本机出现 mcp-proxy 可执行（`uv tool install mcp-proxy` 或 pip）即 IN_PROGRESS；`/healthz` + `/mcp` 端点验通即 DONE。
- **基线证据**：mcp-proxy 未安装（where/uv tool list 均无）；mcpo 127.0.0.1:8010 活跃（保留并存）；服务端 stdio 形态唯一不动。
- **产物**：`_tools/mcp_proxy_start.py`（幂等启动器：SKIP 不杀不重建/env 只补缺失键/marker=监听者真实 PID）+ `_tools/mcp_proxy_e2e.py`（22 项验收）+ `_tools/mcp_proxy_watchdog.py`（--once/--loop 自愈）+ `.mcp_proxy.env`（gitignored，ACL 600 等价，16 键 C3 目标形）+ `C2_MCP_PROXY_GATEWAY_REPORT.md`（验收报告）。
- **验收记录**（2026-12-17 实跑）：
  1. ✅ 依赖锁定：uv tool mcp-proxy **v0.15.2**（`uv tool list`）。
  2. ✅ `/healthz`+Bearer→204；无/错 Bearer→401；`/mcp` 无鉴权 POST→401（Bearer 鉴权全生效）。
  3. ✅ `/mcp` initialize→200+Mcp-Session-Id（Streamable HTTP 握手成立，Trae HTTP 型可用）；`/sse` 401 可达（兜底端点在位）。
  4. ✅ 9 Tool 全可见（tools/list 9/9）+ 只读 6 真调用全通（kb_search 带#L 引用/db_query Oracle live 7621766/bss_api_read TRUNK 200/crm_auth token_masked）。
  5. ✅ 治理 #1：BETA 白名单拒/PREPROD 显式拒/10.25 双路（params+path）拦截——网关后仍强制。
  6. ✅ 治理 #2：写三工具未确认全部 `stage=preview_only`。
  7. ✅ 治理 #6：进程树实证 proxy→`python -X utf8 -m mcp_server.server` stdio 子进程，服务端形态唯一不变。
  8. ✅ 自动重启闭环实测：杀 stdio 子进程→proxy 共生死退出（0 孤儿）→watchdog --once 检出→respawn 6.3s→healthz 204→e2e 二次 22/22。
  9. ✅ 幂等重跑：启动器 SKIP（healthy already running）；env 16 键全部"保留既有值"；token 未轮换（共享既有 MCPO_API_KEY）。
  10. ✅ 审计：每轮 e2e mcp_audit.jsonl +13 行（audit_wrap 横切在网关后有效）。
  11. ✅ 门禁：`pytest tests/test_phase2.py tests/test_phase3.py` → **57 passed, 2 skipped**（8.73s）。
- **差异披露**（详见报告 §4）：systemd 不可用（无 WSL/NSSM）→ 蓝本 §3.2 Windows 备选（watchdog）；schtasks 常驻注册需管理员权限属系统级管理动作**缓行待用户批准**；Trae UI 侧挂载留人工（模板在报告 §5）。
- **事故与修复**：首版 netstat 解析按列位取 PID，中文 locale 下 LISTENING 后移致 ValueError（异常即退出，未误杀进程）；已改 LISTENING 索引口径并复测通过。
- **重跑判据（幂等防重）**：启动器遇健康网关（/healthz 204）→ SKIP 不杀不重建；env 文件只补缺失键；端口被外部占用者占用 → 中止不抢占；重跑 e2e 即复验 22 项。

### C3 — 凭据集中 `LEDGER-C3-CREDENTIALS-CENTRAL` ✅

- **状态**：DONE（2026-12-17）
- **幂等键判据**：`_tools/c3_centralize_result.json` 存在（幂等键 C3.security.v1 落盘）即 IN_PROGRESS；验收 8/8 PASS 即 DONE。
- **基线证据**：凭据三处本机落位（.mcpo.env / .secrets_quarantine/ / config_ocs.json enc:v1）；`.mcp_proxy.env` 16 键 C3 目标形但 **ORACLE_* 对 DB 工具是惰性键**（kit/db.py 无 env 桥）。
- **关键发现与修复**：`kit/db.py` 直读 config_ocs.json、无 ORACLE_* env 桥 → "config_ocs.json 不上服务器"不成立。本卡修复：`_env_overrides()` 逐键覆盖（ORACLE_SERVICE→service_name 映射）+ `_load_config()` 文件缺席/env 全量 env-only 成立 + enc:v1 密文只读平移入 env 文件 + `_guard_db_host()` 联动 env 优先（env ORACLE_HOST=10.25 → 启动守卫拦截）。
- **产物**：`_tools/c3_env_centralize.py`（env 集中器：16 键缺补齐/审计参数多人化 200MB×5/ACL 600/仓库零凭据核验，幂等=保留既有值+仅出厂默认升级+token 缺失才生成）+ `_tools/c3_firewall_guard.py`（--status/--plan/--apply，规则先查询存在即 SKIP）+ `_tools/c3_gateway_restart.py`（安全重启使 env 生效，只杀 mcp-proxy 三重校验）+ `_tools/c3_verify.py`（8 项验收）+ `kit/db.py` env 桥 + tests +3 + `.gitignore` C3 产物忽略 + `_tools/C3_CREDENTIALS_SECURITY_REPORT.md`。
- **验收记录**（2026-12-17 实跑）：
  1. ✅ 仓库零凭据：git ls-files 零凭据文件 + 三文件逐一 gitignored + prepush 零真实命中 + mcpo.config.json env={} + 无 .trae/mcp.json（同事仅持 Bearer key，全局配置不入仓库）。
  2. ✅ env 文件 600：icacls 仅 User/SYSTEM/Administrators(F)，Users 组与继承已移除。
  3. ✅ 非办公网段拒绝：绑定面纯回环 127.0.0.1:8081；实测 10.24.5.104/192.168.56.1 connect 8081 → ConnectionRefusedError；防火墙三 profile ON、无项目 8081 放行（零放行=强于办公网段收敛）。
  4. ✅ 10.25 拦截/白名单仍生效：网关后实测 10.25 参数路拦截 + BETA 白名单拒。
  5. ✅ 审计参数生效+台账豁免：env 200/5 → reload 验证 env→audit 链路；enforce_retention 实跑 ledger 56766→56766 bytes 不变。
  6. ✅ config_ocs.json 缺席演练：改名 → 网关 db_query SELECT 1 → ok:true rows=[[1]]（env 桥供全量参）→ finally 复还。
  7. ✅ 幂等重跑：集中器保留既有值×14/升级×0/新生成×0；启动器 SKIP。
  8. ✅ 门禁：`pytest tests/test_phase2.py tests/test_phase3.py` → **60 passed, 2 skipped**（+3 新增全绿）；网关 e2e **22/22 PASS**。
- **差异披露**（详见报告 §4）：防火墙"办公网段放行"以本机零放行+回环绑定代替（更强姿态）；真服务器时 `c3_firewall_guard.py --apply`（清单已出，需管理员+批准）；ORACLE_PASSWORD 以 enc:v1 密文形态平移（不落明文）；跨机真实探测无第二台机器，以回环外接口实测拒绝代替。
- **重跑判据（幂等防重）**：账本 C3 行 = DONE → 重跑 C3 时 **SKIP**；集中器/env 重跑全"保留既有值"；防火墙规则先查询存在即 SKIP；token 绝不轮换。
- **真服务器迁移清单**（届时执行）：env 文件平移+chmod 600 → c3_firewall_guard --apply（网段按实际改）→ MCP_PROXY_BIND 改服务器 IP → config_ocs.json 不复制 → 重启器跑一遍。

### C4 — 24/7 运维闭环 `LEDGER-C4-OPS-CLOSEDLOOP`（卡片幂等键 `C4.ops.v1`）✅

- **状态**：DONE（2026-12-17）
- **卡源**：阶段4 卡（健康探针/自愈/备份/日志/告警）。本行与旧"并发扩展"卡无关——后者编号顺延为 C7（键 `LEDGER-C4-CONCURRENCY-NINSTANCES` 不变，见 §0 表）。
- **产物**：`c4_ops_config.json`（权威配置）+ `c4_probe.py`（探针+即刻自愈+事件流）+ `c4_backup.py`（每日备份：kb/台账/冻结快照/pip freeze/DPAPI 加密 env+manifest+双上限）+ `c4_register_tasks.py`（schtasks 幂等注册，探针 1min+备份 03:30）+ `c4_logs.py`（8 源查询）+ `c4_selfheal_test.py`（一次性破坏性验证）+ `c4_ops_verify.py`（19 项验收）+ `tests/test_phase4_ops.py`（17 用例）+ cptr 日检告警 automation（每天 09:30）。
- **验收记录**（2026-12-17 实跑）：
  1. ✅ 杀整树实测 68.7s 恢复（探针检出→respawn 6.3s→healthz 204）≤ SLA 300s，`gateway_rescue` 事件入流。
  2. ✅ 备份当日份 234KB：kb/38 + **台账在 zip 内** + 冻结快照×2 + pip freeze + 审计；env DPAPI 加密件回验 16 键。
  3. ✅ 日志 8 源可查；audit 实载 200MB/5代/30d；disk_cap=512 双重上限（keep_days 14+cap，当日豁免）。
  4. ✅ 幂等三重实测：注册器 SKIP（TR 一致）/备份 SKIP（当日份存在）/自愈 SKIP（留痕不重杀）。
  5. ✅ 探针任务每分钟真实心跳（`c4_task_probe.log` 连续 healthy）。
  6. ✅ 门禁：`pytest tests/test_phase2.py tests/test_phase3.py tests/test_phase4_ops.py` → **77 passed, 2 skipped**。
- **差异披露**（详见报告 §4）：systemd 不可用→schtasks（关键解锁：非管理员可注册普通任务）；eventcreate 需管理员→结构化事件流 JSONL+轮转（语义等价）；无 uv.lock→pip freeze 快照等价；告警走 cptr 日检 automation（真服务器换 webhook 一行事）。
- **事故与修复**：备份首版漏台账（补 append+重验）；schtasks /XML 声明 UTF-16 实际 UTF-8（BOM 判定+剥声明行，幂等 SKIP 恢复）；/ST 时间格式修正。
- **重跑判据（幂等防重）**：账本 C4 行 = DONE → 重跑 C4 时 **SKIP**；注册器遇同名 schtasks 且 TR 一致 → SKIP；备份当日文件已存在 → 跳过重做；自愈破坏性验证只做一次（marker 记录后不再杀进程）。

### C7 — 并发扩展 `LEDGER-C4-CONCURRENCY-NINSTANCES` ⬜

- **状态**：NOT_STARTED（原账本 C4 编号顺延）
- **幂等键判据**：出现 ≥2 个 mcp-proxy 实例端口（8081/8082/...）+ nginx upstream 配置即 IN_PROGRESS；压测或实测多人无串行阻塞即 DONE。
- **基线证据**：单实例；无 nginx；触发条件 = 出现排队再扩（≤10 人低频不启用）。

### C5 — 同事接入与行为一致性 `LEDGER-C5-AUDIT-PERSONA`（卡片幂等键 `C5.onboarding.v1`）✅

- **状态**：DONE（2026-12-18）
- **卡源**：阶段 5 卡（Trae 接入模板/项目规则/Token 分发；蓝本 docs/DEPLOY_TRAE_TEAM.md §3.3 + §4 P2）。旧"审计归因到人"主题不在本卡验收内——共享 key 起步即本卡明确口径（按人发 key 待 nginx，需归因时另立卡）。
- **基线证据**：无 `.trae/` 目录；无接入模板/规则/分发文档；本机 Trae IDE 已装（`%USERPROFILE%\.trae` 存在无 mcp.json，可作协议层验收缩位）；Trae 官方文档核验完成（HTTP 型字段/超时头走 headers/`${workspaceFolder}` 唯一变量引用/项目规则目录 `.trae/rules/`/规则总量≤32KB）。
- **产物**：
  - `_tools/trae_global_mcp_template.json`（HTTP 型全局配置模板：Bearer 占位符+双超时头+SSE 兜底+allowed-host+禁公网说明，零真实 key）
  - `.trae/rules/project_rules.md`（v1.0，alwaysApply=true：9 Tool 协议表/写工具三问与预览→人工复核→确认协议/环境白名单与 10.25 红线/黄金规则 10 条浓缩/SOP 七步/行为红线/接入形态；与 kb/rules 权威口径对接）
  - `_tools/C5_TEAM_ONBOARDING.md`（团队接入指南：30 秒前知/模板粘贴步骤/超时说明/SSE 兜底/本地 Agent 强制/token 分发与轮换/红线/FAQ/验收自查）
  - `_tools/c5_token_registry.json`（gitignored 登记表：mode=shared，只记已分发/未分发状态，零 key 本体）
  - `_tools/c5_verify.py`（7 项验收+幂等防重校验器）+ `.gitignore` 补 1 条
- **验收记录**（2026-12-18 实跑，7/7 PASS）：
  1. ✅ 模板字段完整性：url=/mcp、Authorization Bearer 占位符、双超时头、SSE 兜底、allowed-host、禁公网说明齐备。
  2. ✅ 项目规则结构：front-matter alwaysApply+幂等键+6 章节全在，6.9KB<32KB 限制。
  3. ✅ 仓库零凭据：git ls-files 无 key 载体；无项目级 .trae/mcp.json；模板仅占位符（正则扫真实 key 形态零命中）。
  4. ✅ 文档五要点：接入步骤/超时/SSE 兜底/token 轮换/禁公网。
  5. ✅ 登记表合法：mode=shared 指向 MCP_PROXY_AUTH_TOKEN，不记 key 本体，token 未轮换未重复生成。
  6. ✅ 本地 Agent 强制+云任务禁令：文档与规则双落位。
  7. ✅ 接入链路实测（协议层口径）：网关 healthz 204 + initialize 200（Mcp-Session-Id）+ 9 Tool 可见 + kb_search 真调用带 #L 引用 + db_query 只读真调用 ok:true——同事按模板接入即可复现同等链路。
  - 门禁：`pytest tests/test_phase2.py tests/test_phase3.py tests/test_phase4_ops.py` → **77 passed, 2 skipped**（零业务代码改动，与 C4 基线一致）。
- **差异披露**：
  - "至少一名同事接入成功"以**协议层全链路实测**代替（本机无第二位同事；Trae UI 粘贴涉及人工 key 分发留用户执行；模板与链路已验到工具调用层）。
  - Trae 规则"被识别并生效"受 IDE GUI 不可自动化限制：已按官方文档标准结构落地（alwaysApply front-matter+≤32KB+项目根路径），Trae 侧开新对话即生效属客户端内置行为。
- **增补验收（append，2026-12-17 Tailscale 团队暴露段）**：
  1. ✅ 网关经 `tailscale serve --bg --http 8081 8081` 反代暴露（tailnet only，零公网/零防火墙规则/网关保持只听回环）。
  2. ✅ mcp-proxy allowed-host 白名单叠加 ts.net 域名：`.mcp_proxy.env` 新增 `MCP_PROXY_BIND=127.0.0.1` + `MCP_PROXY_ALLOWED_HOSTS=127.0.0.1:8081,laptop-eabtpqhm.tailfc12b3.ts.net:8081`，启动器 `_tools/mcp_proxy_start.py` 支持多 allowed-host（逗号分隔转多个 `--allowed-host`，追加式信任，回环口径不变）。
  3. ✅ 四态实测（同事视角）：ts.net 带 key 204 / 无 key 401 / 错 key 401 / 回环 204；ts.net 路径完整 MCP 握手 + tools/list 9 Tool + 真实 kb_search 调用带 #L 引用全通（`_tools/_sop_ts_path_check.py`）。
  4. ✅ 重启后复验 e2e **22/22 PASS**（回环口径不变）；C4 探针探活口径（127.0.0.1）不受影响；不做 funnel（红线）。
  5. ✅ SOP 落档 `docs/MCP_TRAE_VERIFY_SOP.md` v1.0（本机验证 5 步验收 + Tailscale 段 + 排障表 + Funnel 禁令）。
- **重跑判据（幂等防重）**：账本 C5 行 = DONE → 重跑 C5 时 **SKIP**；模板/规则/文档已存在且校验通过 → 只校验不覆盖不重建（c5_verify.py A~F 项即校验器）；token 分发只登记状态不重复生成（登记表 recipients append-only）；项目规则文件更新走版本号（v1.0→v1.1），不重复追加相同规则。

### C6 — 全量回归与收尾 `LEDGER-C6-RUNBOOK-TRAERULES`（卡片幂等键 `C6.final.v1`）✅

- **状态**：DONE（2026-12-18）
- **卡源**：阶段 6 收尾卡。账本原始主题“kb/契约更新 runbook + `.trae/rules/project_rules.md`”中，项目规则文件已在 C5 交付（v1.0）；C6 按卡验收标准扩展为收尾卡。
- **产物**：`docs/RUNBOOK_OPS.md` v1.0（§1 健康检查/§2 服务重启/§3 kb与契约更新缓存清理/§4 token 轮换/§5 备份恢复/§6 端口防火墙/§7 故障排查 8 源日志/§8 治理映射核对表/§9 遗留决策记录/§10 幂等防重）+ `_tools/C6_FINAL_ACCEPTANCE_REPORT.md`（验收报告）。
- **验收记录**（2026-12-18 实跑）：
  1. ✅ 全量回归（治理 #7）：`pytest tests/` → **77 passed, 2 skipped**（9.44s，与 C4/C5 基线一致）。
  2. ✅ 治理映射核对（蓝本 §5 七条拍板）：7/7 全部通过、无例外记录——#1 白名单/PREPROD/10.25 双路、#2 写三工具 preview_only、#3 凭据位置、#4 brain append-only、#5 冲突实证、#6 固定 stdio、#7 门禁；#1/#2/#6/#7 以网关后 live 调用复验。
  3. ✅ 治理 live 探针：`mcp_proxy_e2e.py` 重启后新进程实跑 → **22/22 PASS**（9 Tool 可见、kb_search 带 #L 引用、db_query Oracle live、BETA 拒/10.25 双路拦截、写未确认全 preview、审计增长 6261→6274）。
  4. ✅ 缓存清理演练（本卡幂等判据）：安全重启器实测（只杀 mcp-proxy 进程树 40476→61780，8000/8010 未触）→ 冷启动 kb_search 真调用 PASS（= pull→重建索引→重启清缓存→预热验证全链留痕）。
  5. ✅ 残留与重复面核查：DB 三 schema 残留全 0（org 41668/63656 011x + 3 划拨号 T 态；config=Y）；schtasks 恰 2（C4 注册者）/进程各 1/automation 恰 1；git 新增零凭据载体；8000/8010 全程未触。
  6. ✅ 遗留决策记录：Runbook §9 三条显式挂账（共享 key vs 按人 key / 原生 streamable-http 改期 / Trae 云任务不接入）；C7 并发扩展=明确跳过（触发条件=出现排队）。
- **差异披露**：e2e 第 7 项（restart wiring 现场人工演练）按脚本口径留真服务器；主机时钟偏差（日志 2026-12-17T15:12 批次 vs 账本 12-18 锚点）已勘误入报告 §3b；`_tools/` 百余历史取证脚本建议另立归档卡（不阻塞收口）。
- **重跑判据（幂等防重）**：账本 C6 行 = DONE → 重跑 C6 时 **SKIP**，只做 Runbook §1 健康检查；只补未通过门禁不重跑破坏性测试；Runbook 更新走版本号不重复生成；回归可重复执行但写操作只用预览/台账不重复划拨。

---

## 2. 跨卡固定约束（每卡开工前必读）

1. 治理 #6：服务端固定 stdio；HTTP 一律外层网关（mcpo/mcp-proxy），main() 永不加传输分叉。
2. 绝不公网暴露；防火墙不新增内网端口放行（本机开发阶段零放行为正确状态）。
3. 不碰 10.25.x.x；护栏五层拦截是底线不是待改项。
4. 凭据不入库（仅 env/gitignored/enc:v1 本地）；推送前 `_tools/prepush_scan.py` 零命中。
5. 8000 端口 = cptr.exe 后端，绝禁触碰。
6. 每卡交付前 `python -m pytest tests/test_phase2.py tests/test_phase3.py` 全绿。
7. 账本纪律：每卡只更新自己的行；不重复建档；验收记录只追加不删除。

## 3. 变更历史

| 日期 | 变更 |
|---|---|
| 2026-12-16 | C0 冻结：账本建立 + 基线清单 v1（main/f460a76，52 passed 2 skipped） |
| 2026-12-16 | C1 DONE：第 9 只读 Tool kb_search + 进程内索引缓存；门禁 57 passed 2 skipped；网关 9 paths e2e 18/18（验收记录见 C1 条目） |
| 2026-12-16 | C2 IN_PROGRESS：mcp-proxy==0.15.2 已装（uv tool 锁版本）；基线探测三平面可达/8081 空闲/非管理员 shell/无 WSL 无 NSSM；常驻形态定为 schtasks 计划任务 + Python watchdog（管理动作缓行待用户批准） |
| 2026-12-17 | C2 DONE：mcp-proxy 0.15.2 网关 /mcp+/sse+/healthz 验通（e2e 22/22，含 Bearer 鉴权/9 Tool/治理探针/审计）；自愈闭环实测（杀子进程→watchdog respawn 6.3s 恢复）；幂等 SKIP 复验；门禁 57p2s；详见 `_tools/C2_MCP_PROXY_GATEWAY_REPORT.md` |
| 2026-12-17 | C3 DONE：凭据收敛 `.mcp_proxy.env` 16 键 600 ACL + kit/db.py ORACLE_* env 桥（关键修复：ORACLE_* 原为惰性键）+ 审计多人化 200MB×5（台账豁免实测）+ 网络面实测仅回环 + 验收 8/8 + 门禁 60p2s + e2e 22/22；详见 `_tools/C3_CREDENTIALS_SECURITY_REPORT.md` |
| 2026-12-17 | C4 IN_PROGRESS（运维闭环，卡片幂等键 C4.ops.v1）：口径对齐——卡片系列 C0~C6 为实际驱动序列，旧"并发扩展"卡顺延为 C7（键不变）；基线探明：非管理员可注册 schtasks（C2 时的关键制约已解锁）、无备份机制、eventcreate 不可用 → 事件记录走文件 + 依赖 freeze 快照代替锁文件 |
| 2026-12-17 | C4 DONE：探针 schtasks（1min，杀整树实测 68.7s≤300s SLA 自愈）+ 每日备份（台账/kb/冻结快照/freeze/DPAPI env，双上限 14d+512MB）+ 8 源日志查询 + 事件流轮转 + cptr 日检告警 automation + 验收 19/19 + 门禁 77p2s；详见 `_tools/C4_OPS_CLOSEDLOOP_REPORT.md` |
| 2026-12-18 | C5 DONE：同事接入包落地（Trae 全局 MCP 模板/`.trae/rules/project_rules.md` v1.0/接入指南/token 登记表）；验收 7/7（含协议层全链路实测：healthz+initialize+9Tool+kb_search带引用+db_query 只读）；门禁 77p2s；详见 `_tools/C5_TEAM_ONBOARDING.md` |
| 2026-12-18 | C6 DONE（收尾卡，幂等键 C6.final.v1）：全量回归 77p2s + 治理映射 7/7（#1/#2/#6/#7 live 复验 e2e 22/22）+ 缓存清理演练留痕（重启清缓存→冷启动 kb_search）+ Runbook v1.0（`docs/RUNBOOK_OPS.md`）+ 遗留决策 3 条挂账 + 残留/重复面零残留收口；C7=明确跳过（触发=出现排队）；详见 `_tools/C6_FINAL_ACCEPTANCE_REPORT.md`。C0~C6 全部收口 |
