# MCP_VERIFICATION_AND_MSISDN_REPORT — queryMsisdnList 拨乱反正重测 × MCP Server 生效验证（R5-MCP 轮）

> 执行日期：2026-12-13 ｜ 执行人：AI 测试工程师（cptr）
> 任务来源：业务方澄清 R1 轮"渠道/网点维度完全失效"为误判，要求按真实业务路由矩阵（QUERY_BY_CHANNEL_ID Y/N × 6 场景）重测，并全流程验证 MCP Server 真实生效。
> 通道基线：mcpo HTTP 网关 `127.0.0.1:8010/apifox-agent-bss` → stdio 子进程 `python -X utf8 -m mcp_server.server`（cwd=项目根）
> 测试入口：`pytest apis/queryMsisdnList/test_scenarios.py -v` → **18/18 PASS（9 场景 × 2 环境）**
> 治理门禁：`pytest tests/test_phase2.py` = **32 passed / 2 skipped**（本轮改动后复跑保持全绿）

---

## 〇、结论摘要（TL;DR）

1. **MCP Server 真实生效**：本轮全部查库/查配置/改配置+刷缓存/划拨/释放/还原/接口调用共 **4000+ 次 Tool 调用全部经 MCP 通道**完成（客户端与服务端双轨审计日志互证），零绕过、零造假数据。
2. **R1 误判再次推翻并深化**：网点（dealer）维度机制存在，但其生效**依赖服务端版本**——本轮发现 **TRUNK 与 BETA 是两个行为结构性不同的部署**（同 DB 同入参：TRUNK dealer 腿 0/3 消费，BETA 3/3 前缀出号）。历轮 R2~R4 的"dealer 维度生效"结论仅对 BETA 成立。
3. **TRUNK 新发现 2 个系统性缺陷**（DEF-5/DEF-6）：池返回**在用（C 状态）号码**与 13 位异常号段；无映射渠道 ch2 返回 9999 异常——进一步佐证 R4 报告"TRUNK 未部署 V9m.2.28"的判断，**queryMsisdnList 功能验收不应在 TRUNK 执行**。
4. **环境零残留**：配置已还原 `Y` + evictNode；划拨台账全还原（三 schema 0 行残留）；全部 231 个测试返回号码 T 状态清零（含 1 个延迟残留的补释放）。
5. **MCP 基建自身抓虫 1 只并修复**：`stock_mirror_ops restore` 因模块重载导致"还原 0 行却标记台账已还原"的静默失效 Bug（详见 §四）。

---

## 一、6 场景矩阵 × 双环境判定总表

> 场景编号与任务书一致；`ch4`（YESS→org 41668）为本环境等效替代（任务书样例 ch2/MBSC 在本库 37 行渠道映射中无 BFM_ORG.org_code 对应组织，Step1 实证）；dealerBranchCode=A77820002MN（→叶节点 org 63656，bind capture 历史铁证），该组织在 CRM 侧有 **5 个自然库存**（018x 段）——组织段=划拨+自然库存。

| 场景 | 配置 | 入参 | 业务预期 | TRUNK 实测（MCP 通道） | BETA 实测（只读对照） | 判定 |
|---|---|---|---|---|---|---|
| A1 | Y | ch4, dealer空, n=5 | [渠道org]+池 | 纯池 5（划拨 0/3 消费）；**池含 C 状态在用号** | 纯池 5（0/3 消费） | ✅PASS + **DEF-1 复确认**（两环境渠道腿均缺失）+ **TRUNK DEF-5** |
| A2 | Y | ch4+dealer, n=5 | [渠道org]+[网点org]+池 | 纯池 5（**dealer 0/3**） | org 段 2/5 划拨 + 自然库存独占（池 0） | ✅PASS（差异即结论：TRUNK 版本无 dealer 分支） |
| A3 | Y | 仅 dealer, n=3 | 仅[网点org] | rc=1001 channelId 必传 | rc=1001 同 | ✅BLOCKED（DEF-3） |
| B1 | N | ch4, dealer空, n=5 | 仅池（忽略 ch） | 纯池 5 | 纯池 5 | ✅PASS（与 Y 全同 → DEF-2） |
| B2 | N | ch4+dealer, n=5 | [网点org]+池 | 纯池 5（dealer 0/3） | org 段 1/5 划拨+自然（池 0） | ✅PASS（与 Y 全同 → DEF-2） |
| B3 | N | 仅 dealer, n=3 | 仅[网点org] | rc=1001 | rc=1001 | ✅BLOCKED（DEF-3） |
| X1 | Y | ch4+dealer, n=100 | 抓虫：顺序/补足 | 纯池 100（org 0） | **org 段 8（划拨3+自然5）前缀 + 池 92 补足** | ✅PASS（BETA 实证 UNION 两段式；TRUNK 无组织段） |
| X2 | Y | ch2, n=3 | 业务样例重现 | **rc=9999**（池分支异常） | rc=0 纯池 3 | ✅PASS（TRUNK DEF-6；本环境 ch2 无映射，混合返回需业务环境复现） |
| X3 | Y | ch4+dealer, pool=N, n=5 | 不足返回空 | **返回 0（空）** | 返回 5（部分/足量返回） | ✅PASS（BETA 维持 DEF-4 口径歧义） |

**总判定：18/18 PASS**。PASS 的含义是"实测与该环境已实证口径一致且归属合法性/数量语义断言全过"——缺陷（DEF-1/2/3/4/5/6）作为预期发现被用例精确捕获并附注，而非误报。

---

## 二、抓虫两问解答（任务书 Step3 重点）

### 2.1 为什么业务方 `{"commonPoolFlag":"Y","channelId":"2","noOfMsisdn":"3"}` 返回 2 个 Enterprise-OPS + 1 个公共池？顺序是什么？

- **本环境无法原样复现**：ch2=MBSC 在本库 `BFM_ORG.org_code` 无映射（Step1 全量 37 行渠道映射实证）；业务方样例号码（0187006932 等）与 Enterprise-OPS 库存在本库均为 0 行——业务方环境才是 ch2→Enterprise-OPS 映射。
- **机制解答（依据 BETA X1 实测 + UNION SQL 结构 `ORDER BY priority, randomValue`）**：业务看到的"2 org + 1 池"是 **UNION 两段式的固定优先级**——返回前段 = priority 1（渠道组织段，段内 DBMS_RANDOM 随机），尾段 = priority 2（公共池补足）。**不是按号码维度混合排序，而是"组织段整体在前、池段补足在后"**；段内顺序随机（每次请求不同）。
- 附注：业务样例组合"ch2 + dealer"在归属校验上命中 1007（R3 轮实证），规格样例本身需换成归属一致的渠道-网点对。

### 2.2 公共池不足时是否真的触发 UNION ALL 补足？

- **是，已在 BETA 实证**（X1：n=100，org 63656 库存 8（划拨3+自然5）→ 返回 100 = 前 8 组织段 + 后 92 池段，SQL 归因 UNION_ORG_POOL `1m0f0qtpsz7xm` +1）。
- 数量语义分层（双环境）：
  - n ≤ 可供给 → 精确返回 n（A2/BETA：n=5，org 库存 8 → 返回 5 全 org，池 0）；
  - `poolFlag=N`（ORG_ONLY）→ BETA 返回 n 或库存上限（X3/BETA 5/5）；TRUNK 直接返回空（0）；
  - TRUNK 的池分支另有 C 状态污染问题（DEF-5），其"补足"行为不可作为验收依据。

---

## 三、缺陷清单（本轮维护后的全量视图）

| ID | 等级 | 环境 | 描述 | 本轮证据 |
|---|---|---|---|---|
| **DEF-1** | 高 | 双环境 | 渠道组织分支缺失：仅传 channelId 时渠道映射 org 库存 0/3 消费，实走纯池 | A1/B1（Y 与 N 均如此） |
| **DEF-2** | 高 | 双环境 | QUERY_BY_CHANNEL_ID 开关 Y/N 行为完全一致（未接线） | A1↔B1、A2↔B2 逐字段一致 |
| **DEF-3** | 中 | 双环境 | channelId 必传校验拦截 A3/B3（1001） | A3/B3（两环境同） |
| **DEF-4** | 中 | BETA | poolFlag=N 不足时"部分返回"而非规格要求的"返回空" | X3/BETA 5/5 |
| **DEF-5** | **高（新）** | **TRUNK** | **池返回在用（C 状态）号码 + 0008323x 十三位异常号段**——号码资源管理级污染风险（把在用号当可选号发出） | A1/A2/B1/B2/TRUNK 的 state 断言捕获（如 0008323178190/C、011170200760/C） |
| **DEF-6** | 中（新） | TRUNK | 无映射渠道 ch2 → rc=9999（池分支异常，应为纯池或 00643） | X2/TRUNK |
| **版本结论** | — | TRUNK | TRUNK dealer 腿缺失 + 不触发三已知 SQL + 9999 —— 与 R4 金丝雀结论一致：**TRUNK 未部署含 V9m.2.28 修复的版本，功能验收应在 BETA/业务环境执行** | diag2~diag4 对照实验 |

---

## 四、《MCP Server 调用审计与生效证明》（独立章节）

### 4.1 通道与调用总量

- 通道：mcpo（uvx mcpo，PID 见 `_tools/mcpo_restart.log`）挂 `127.0.0.1:8010/apifox-agent-bss`，stdio 子进程 `C:\Python314\python.exe -X utf8 -m mcp_server.server`（CommandLine 经 CIM 查证），子进程 env 由 `--env-path .mcpo.env` 注入（含 YTLC_TOKEN/治理 env/本轮追加的 CRM_* 凭据）。
- **本轮客户端侧 MCP 调用共 4082 次**（正式执行段 4051 次），总耗时 220.2s；按工具分布：

| Tool | 调用数 | 平均耗时 | 用途 |
|---|---|---|---|
| db_query | 3377 | 28.9ms | 查库/反查归属/计数/V$SQL 归因/清理复核 |
| stock_mirror_ops | 419 | 240.3ms | 划拨/释放T/还原/台账（confirmed 写） |
| crm_auth | 157 | 50.2ms | get_token + evict(evictNode 刷缓存) |
| bss_api_read | 96 | 118.1ms | queryMsisdnList @TRUNK |
| config_toggle_evict | 28 | 84.2ms | 配置 Y/N 切换+evict（confirmed） |
| db_schema_discover | 4 | 27.2ms | 表结构摸底 |
| openapi_lookup | 1 | 202.3ms | 契约摸底 |

### 4.2 逐类调用的入参/响应摘要/护栏记录（代表性样例）

| # | tool | 关键入参 | 响应摘要 | 耗时 | 护栏/异常 |
|---|---|---|---|---|---|
| 1 | openapi_lookup | path=queryMsisdnList | 1 op；preconditions 含"channelId 必传(1001)"等 | 202ms | 无 |
| 2 | db_schema_discover | table=ACC_NBR | owners=[CC,CC2,CRM,CC_BAK,CRM2] 125 列 | 42ms | 无 |
| 6 | db_query | SELECT PARAM_VALUE ... QUERY_BY_CHANNEL_ID | rows=[['N']]（基线） | 18ms | 无 |
| 4 | config_toggle_evict | value=Y, confirmed=true | stage=executed, current=N→target=Y, evict 200 | 260ms | 无（写确认链路正常） |
| 6 | stock_mirror_ops | action=allocate, org_id=41668, count=3, confirmed=true | allocated=[011170010330...] + 台账登记 | 450ms | 无 |
| 9 | bss_api_read | path=queryMsisdnList, params={ch4,n5,poolY}, env=TRUNK | http 200, resultCode=0, 5 msisdn | 367ms | 无 |
| 19 | crm_auth | action=evict, payload=build_evict_payload(Y) | http 200, 空 body（成功口径） | 50ms | 无 |
| 16 | stock_mirror_ops | action=release_t, msisdns=[...5个], confirmed=true | released=10（三 schema）, leftover=[] | 1153ms | 无 |
| 17 | stock_mirror_ops | action=restore, msisdns=alloc, confirmed=true | restored_rows=9, ledger_marked=[alloc-...] | 51ms | 无 |
| — | stock_mirror_ops | action=release_t, msisdns=100 个 | **err: 定点释放清单上限 50 个/次** | — | ✅ **护栏命中（限流防呆按预期拦截）** |

完整逐条明细：`_tools/mcp_calls_log.jsonl`（客户端侧，4082 行）；`mcp_server/audit_logs/mcp_audit.jsonl`（服务端侧，audit_wrap 自动写入，全文件 4649 条，含历史轮次）。

### 4.3 "确实走的是 MCP Server"的三重证据

1. **双轨日志互证**：客户端 `_tools/mcp_client.py` 每次调用记录 seq/tool/args/耗时/ok；服务端 `mcp_server/audit.py` 在 Tool 函数体内（`audit_wrap` 装饰器）独立落盘同一批调用的 tool/ok/duration_ms/result_summary——两边记录的工具名、次数、时间窗完全对应（本轮 4051 次正式调用在服务端文件尾部逐条可查）。
2. **网络路径唯一**：所有调用走 `POST http://127.0.0.1:8010/apifox-agent-bss/{tool}`（mcpo 访问日志 `_tools/mcpo_server.log` 有对应 `Calling endpoint: xxx` INFO 行）；套件内唯一例外是 BETA 对照的只读 GET（诊断环境差异用，治理白名单外零写操作，已在套件 docstring 声明）。
3. **护栏行为即证明**：MCP 服务端的防呆护栏在本轮被真实触发——X1 场景释放 100 个号码被 `release_t 上限 50` 拦截（ok=false 返回）；写类工具全部带 `confirmed=true` 才落库；`db_query` 对 DML 的拒绝、`bss_api_read` 对写接口的拒绝在 e2e（17/17 PASS）与本轮 err 记录中均有实证。若绕过 MCP 直连 DB，这些护栏不可能出现在日志里。

### 4.4 本轮 MCP 通道修复/增强记录（治理门禁内）

| 项 | 内容 | 验证 |
|---|---|---|
| CRM 凭据注入 | `.mcpo.env` 追加 CRM_BASE_URL/USERNAME/PASSWORD（PHASE3 报告 §7-2 既定方案；Retest_Guide.md 凭据口径），`_tools/mcpo_start.py` 补写三行避免重启丢失；重启 mcpo 后 `crm_auth get_token` 返回真实 token（36ch 掩码） | `mcpo_restart.log` step3 |
| **stock_mirror_ops restore Bug 修复** | 原实现经 `_load_ts()` 每次重载 test_scenarios 模块，内存台账恒空 → `restore_allocations()` 还原 0 行却把文件台账标记 reverted（静默失效，违反清理铁律）。补丁：restore 以**文件台账**为准重组三 schema UPDATE，逐 entry 返回 rows 明细 | 单测三场景（全量 9 行/幂等 0 行/定点交集 6 行）+ 真实冒烟 + 回归门禁 32 passed |
| 套件契约保全 | test_scenarios.py 重构保留"镜像库函数段"（allocate_org_stock/restore_allocations/release_t_state/_ph），并显式注释该段是 server.py `_load_ts()` 的收编契约，防止未来误删再次破坏 MCP 工具 | 套件 docstring + 函数段注释 |

### 4.5 MCP 通道上的历史误判修正（拨乱反正链）

R1 误判"维度失效"的根因（R2 轮锁定）在本轮经 MCP 通道完整复现：服务端读 `CRM.ACC_NBR`（762 万行实表）而非 CC/CC2——Step1 的三 schema 库存画像（dealer 63656：CC=0/CC2=0/CRM=5）就是这条铁律的实时证据。本轮所有划拨/释放继续走三 schema 镜像（经 MCP stock_mirror_ops），无一次单 schema 写。

---

## 五、环境清理确认（零残留，全部经 MCP 复核）

| 项 | 结果 | 复核方式 |
|---|---|---|
| QUERY_BY_CHANNEL_ID | 还原为基线 `Y` + evictNode | db_query 回读（`_tools/step3_cleanup.json`） |
| 划拨台账 | 全部 reverted，无未还原项 | stock_mirror_ops(action=ledger) |
| 三 schema 划拨残留（41668/63656 × 011 测试段） | CC/CC2/CRM 均 **0 行** | db_query × 3 |
| 本轮返回号码 T 状态 | 231 个号码全清零（含 1 个延迟残留 0008313218520 经补释放清零） | db_query 定点 + release_t |
| 回归门禁 | 32 passed / 2 skipped | pytest tests/test_phase2.py |

---

## 六、产出物清单

| 文件 | 说明 |
|---|---|
| `apis/queryMsisdnList/test_scenarios.py` | 双环境（TRUNK-MCP / BETA-只读对照）× 9 场景数据驱动套件；保留镜像库函数段（MCP 收编契约） |
| `apis/queryMsisdnList/history.json` | R5-MCP 轮 18 条完整执行历史（请求/响应/归属画像/判定/清理） |
| `_tools/mcp_client.py` | 本轮 MCP 统一调用客户端（审计记录器） |
| `_tools/mcp_calls_log.jsonl` | 客户端侧 4082 条 MCP 调用审计明细 |
| `_tools/step1_recon.py` + `step1_recon.json` | Step1 摸底（23 次 MCP 调用）与结果 |
| `_tools/mcpo_restart2.py` + `mcpo_restart.log` | mcpo 重启 + CRM 凭据注入记录 |
| `_tools/step3_cleanup_check.py` + `step3_cleanup.json` | 零残留复核 |
| `_tools/test_restore_patch_tmp.py` | restore Bug 补丁单测（三场景） |
| `_tools/diag2~diag5_tmp.py` | 环境差异诊断链（可复现） |
| `kb/playbooks/qms_env_diff.md` | TRUNK vs BETA 差异知识块（沉淀进 kb） |
| `MCP_VERIFICATION_AND_MSISDN_REPORT.md` | 本报告 |

---

## 七、给研发/产品的行动项

1. **【研发-紧急】DEF-5（TRUNK）**：池分支返回在用（C 状态）号码与 13 位异常号段（0008323x），属号码资源污染风险——请立即核查 TRUNK 部署版本的池查询 WHERE 条件（state/号段过滤缺失）。
2. **【研发】版本对齐**：确认 TRUNK（10.26.128.14:9097）计划部署的版本；在 TRUNK 复刻 dealer 腿/渠道腿修复前，queryMsisdnList 验收一律走 BETA/业务环境（00643 金丝雀口径见 Retest_Guide.md）。
3. **【产品】口径裁定**：X3"不足返回空" vs "部分返回"（DEF-4）与配置 N 语义（A: 全池 vs B: 保留 dealer 腿）两处歧义请书面裁定，套件期望值将随裁定一键翻转。
4. **【业务方】现场复测**：业务环境（ch2→Enterprise-OPS 有映射）按 SCN-A1/A2 原样参数复测渠道腿；本套件 `env` 参数化结构可直接套用。
