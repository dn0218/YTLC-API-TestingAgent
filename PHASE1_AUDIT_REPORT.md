# PHASE1_AUDIT_REPORT — Apifox agent 项目只读盘点与架构测绘

> 侦察员：首席架构侦察员（向 MCP & RAG 技术经理汇报）
> 模式：**只读侦察**（未修改/删除/覆盖任何既有业务代码、配置、知识文件、DB 数据；临时脚本均置于 `_recon_phase1/`）
> 基准时间：2026-12-11（文件 mtime 最新至 2026-12-09 17:50）
> 取证方式：全部结论基于实际文件读取与只读统计脚本（AST/正则/JSON 解析），文中标注具体文件路径与函数/章节名。

---

## 0. 执行摘要（数字速览）

| 维度 | 数字 |
|---|---|
| 根目录文件 | 73 个，共 42.0 MB（其中 **39.7 MB 是 1 个 HAR 登录抓包**） |
| `_tools/` 根层脚本 | 99 个 .py（实测：12 个含写操作，87 个纯只读） |
| `_tools/archive/` | 408 个文件（319 个 .py）——历史过程产物归档区 |
| 根目录 `_tmp_*.py` | 10 个，**全部只含 SELECT**，无一 DML |
| `db_discover*.txt` | 16 个 + `db_final*.txt` 2 个，共 70 KB 零散 DB 侦察输出 |
| OpenAPI 契约 | 177 paths / **179 operations**（GET 59 / POST 118 / PUT 1 / DELETE 1），1.4 MB |
| 契约缺陷 | **171/179 无 operationId**；76 无 description；163 无 tags；**151 处 Authorization 用已失效字面量 token**（仅 15 处 `{{token}}`） |
| `shared_brain.md` | 69 KB / 724 行 / 23 个 H2 + 45 个 H3，**无 H1、无目录、append-only 流水账**，含至少 2 处整段重复 |
| 活跃代码中硬编码内网 IP | 28 个 .py 文件（10.26.128.14 ×19、.7 ×8、.13 ×5、.2 ×1） |
| 明文凭证暴露 | `config_ocs.json` DB 密码明文、`apifox_credential.txt` 活 token、`_login_extract1.txt` base64 密码、39.7 MB 含密码 HAR |

**核心判断**：项目已具备 MCP Server 化的全部"原子能力原料"（kit/ + common/ + crm_auth/ + oracle_conn_kit/ 四套件已模块化），瓶颈在于——①四层之间仍有 2~4 套平行实现（HTTP 层 3 套、Oracle 层 2 套、brain 追加器 18+ 套历史版）；②知识层（shared_brain/INDEX/db_discover）是"稳定规范"与"单次执行日志"混杂的 append-only 流水账，不可精准检索；③环境与凭证靠硬编码与文件级约定传递，无统一配置面。

---

## 1. 核心枢纽文件解剖

### 1.1 `agent_sop.md`（6,124 B，UTF-8，124 行）— Agent 的"操作法"

**骨架**：六步 SOP 流水线
```
接任务 → ①接口解析 → ②参数推导 → ③判断历史 → ④执行与断言 → ⑤日志沉淀 → ⑥场景编排
```
- **①接口解析**：从 `Default module.openapi.json` 读 `paths.{path}.{method}`，固化到 `apis/{接口名}/config.json`（Schema 树/required/enum/响应 Schema）。OpenAPI 缺业务规则字段时标注 `note` 并置 `expect.resultCode="unknown"`，**禁止臆造预期值**。
- **②参数推导**：A(合法主路径)/B(必填缺失)/C(非法值)/D(边界值)/E(组合) 五组矩阵，case_id 规范 `{接口缩写}-{组}{序号}`（如 ARL-A01）。
- **③判断历史**：查 `index.md` 接口历史总表；有历史→载入 `history.json` 最近 10 条作基线，只跑回归+增量；全新→试错模式先跑 A 组 1 条。
- **④执行与断言**：四级断言（HTTP 200 / resultCode=="0" / 字段路径 / DB 只读复核），异步终态用 `verify_final_state`（5 次 1s 退避）。
- **⑤日志沉淀（强制）**：每条用例后写 `history.json`（ts/request/response/verdict/notes 四要素）+ 更新 `test_cases.json` verdict + 新知识同步 `index.md`/`shared_brain.md` + `task_progress.md` 登记。
- **⑥场景编排**：`scenarios/SCN-*.json` + `common.concurrent`（barrier/burst/终态轮询）。

**红线**（§约束提醒）：`{{token}}` 鉴权、requestId 唯一、**DB 只读（SELECT）**、一次性资源每轮预检。

**痛点**：
1. 红线第 2 条"`dealerBranchCode` 一律省略"**已被 INDEX.md 推翻**（R2 实证叶节点网点码是激活网点维度的必要入参，见 §1.2），但 SOP 原文未改——**SOP 与 INDEX 存在规则冲突**，Agent 每次都要靠 INDEX 的勘误覆盖 SOP。
2. SOP 引用 `index.md`（小写）4 次；实际文件名为 `INDEX.md`（Windows 不区分大小写同一文件，`os.path.samefile` 实证 True），**一旦迁到大小写敏感系统（git/Linux）即断链**。
3. 第⑤步要求更新 `task_progress.md`（根目录）——**根目录该文件并不存在**，活文件在 `v26_postrollback2/task_progress.md`（见 §4.4 漂移）。

### 1.2 `INDEX.md`（= `index.md`，12,766 B，96 行）— 知识库索引 / 历史判断入口

**结构**（四大块）：
1. **目录树注释**：`common/`（runner/asserts/concurrent/history/db_helper/cache_refresher/data_builder）、`apis/`（setAutoReload、queryMsisdnList 两目录）、`scenarios/`（SCN-7193-01/02）、kit/_tools/runbooks/shared_brain。
2. **接口历史总表**：setAutoReload 24 用例（10 PASS/1 FAIL，终态口径 R1/R4 缺陷复现）；queryMsisdnList 9 用例（8/1 + 2 BLOCKED，R2 矩阵口径）。
3. **⚠⚠ queryMsisdnList 缺陷索引**：DEF-1（渠道组织查询分支缺失，高）/ DEF-2（QUERY_BY_CHANNEL_ID 开关未接线，高）/ DEF-3（channelId 必传，中）+ 误判纠正声明（R1"维度完全失效"系划拨写错 schema，服务端实读 CRM.ACC_NBR）。
4. **全局黄金规则 6 条**（第 2 条带删除线标注"已废止"）+ 变更日志（R1→R4，含"TRUNK 未见 00643→未部署修复版本"金丝雀结论）。

**痛点**：
- "索引"与"结论"混编：缺陷判定、SQL 归因（V$SQL_ID 16gtg8h6s5wm1/1m0f0qtpsz7xm/ckw084pz96t5m）等深度分析直接内联在索引里，等于又一份 mini-brain。
- 规则生命周期靠删除线+勘误段维持（黄金规则第 2 条废止、第 6 条新增），**没有版本化机制**，Agent 必须通读全文才知道哪条还活着。

### 1.3 `shared_brain.md`（69,232 B，724 行）— 跨 Agent 经验库

**内容类型普查**（脚本统计）：错误码相关 48 处、MSISDN 65 处、PASS/FAIL 68 处、日期戳 45 处、docx/报告 77 处、token 8 处、IP 仅 1 处（环境信息主要在 INDEX）。

**实际混装的 7 类知识**：
1. **错误码目录**（`### [TC-01/TC-02] 报错：OpenAPI literal Authorization 已失效 (401)` 起 10+ 节：401/20313、1003/00036、1071/00422、1012/1011/00106、1020、1065、2064/02357、S-DAT-00020、S-DAT-00021、POST-CUSTOMERCARE-00109…）
2. **黄金 payload 处方**（`### [TC-01✅已解决] newConnection 完整打通路径`：六关键点+完整可复用 Body JSON）
3. **DB 表关系与列名勘误**（CRM.cust_order 主键列是 `cust_order_nbr` 而非 `nbr`；acc_nbr--sim_nbr--sim_card 关联链）
4. **环境事故时间线**（S-DAT-00020 "发作-自愈-再发作"三波记录，21:5x→22:2x→次日 16:4x 自愈）
5. **运维事件**（报告文件消失+并行 Agent 撞车、post-rollback 报告目录归位勘误）
6. **基建变更日志**（kit/ 阶段 3 上线、STAGE-4 runbooks 重构）
7. **单轮执行流水**（各 Agent 每轮 TC-xx PASS/BLOCKED 快报，含订单号）

**重复/过时/混杂实证**：
- **整段重复**：`[TC-01✅已解决] newConnection 完整打通路径`（订单 1220992）在 **行 185-222 与行 224-261 逐字出现两次**；`[STAGE-4] runbooks 提取与 kit 重构`（行 359-380 与 383-404）同样双份（两次记录时间 20:43/21:47，内容 95% 相同）。
- **幽灵路径**：行 719-723 引用证据目录 `v27_retest_7193/`（evidence_scn.json 等）——**该目录不存在**，实际是 `Test_7193/`（`os.path.exists` 实证 False/True）。
- **口径冲突**：行 721-722 记 7193 间隔扫描"1500/2000ms → 灰区（切换成功但改额被 2034 拒）"，而 `Test_7193/summary.json` 将 1500/2000 判为 `DEFECT`，且 `max_repro_interval_ms=2000` 与 brain 的"最长复现间隔=700ms"并存。
- **稳定规范 vs 单次日志混杂**：如"价格 1RM=10000、订单表在 CRM schema 不在 CC"（永久知识）与"22:10:24 本轮余额 8.00→10.00"（一次性流水）紧挨着存放。
- 结构上**无 H1、无目录**，检索只能全文扫描；`kit.brain.read_brain(limit)` 只能从尾部截。

### 1.4 `openapi_index.txt` / `api_details.txt` / `Default module.openapi.json` — 接口索引链

**生成关系**（考古实证）：`openapi_index.txt` 与 `api_details.txt` 由 **已归档** 的 `_tools/archive/r_probes/extract_apis.py` 与 `parse_openapi.py` 生成（全库扫描：提及这两个文件名的活跃 .py 为 0，唯一写入者在 archive）。即：**索引是"一次性快照"，无再生成管线**——OpenAPI 更新后索引会静默过期。

- `openapi_index.txt`（14,361 B，197 行）：`openapi: 3.1.0 | title: Default module | paths: 177` 头 + `---- ALL PATHS ----` 179 行 `方法   /path | summary` 清单 + `---- TARGET MATCH ----` 15 行命中（newConnection/subsPlanConversion/changeSimCard/changeMsisdn/termination/recharge/purchaseAddon/billPayment/querySubsPlanForConversion/queryAvailableAddon/queryEstimateETC——即 v26 回归测试的 11 个目标接口）。
- `api_details.txt`（29,504 B，474 行）：11 个接口的分节详情（`===== summary | METHOD /path | operationId =====` + `PARAM[header]` + BODY properties 树含 req=True/enum/ex）。
- `Default module.openapi.json`（1.4 MB）：OpenAPI 3.1.0，`servers=[http://10.26.128.7:9097/api/transferRest (YTLC-BETA)]`，`components.securitySchemes=[permission]`，143 个 schema。

**索引缺失的关键字段**（RAG/MCP 元数据缺口）：
1. **鉴权依赖不标注**——151 处 Authorization example 是失效字面量（前缀已脱敏，值已吊销），仅 15 处 `{{token}}`，索引层完全不区分；Agent 每次都会踩 401 坑再翻 brain 找答案。
2. **无 operationId**（171/179 缺失）——接口定位只能靠 path/summary 字符串匹配。
3. **无前置条件/关联 DB 表/写读性质标注**——如"changeMsisdn 前必须 reserveMsisdn""订单落 CRM.cust_order"这类知识只存在于 brain 流水账里。
4. 76 个 operation 无 description、163 个无 tags（仅 BankAPI Mock 8/pet 5/SimManageController 3 有标签）——按业务域过滤基本不可行。
5. `servers` 只写了 BETA；TRUNK（10.26.128.14）环境只存在于 `scenarios/run.py` 的运行时改写里（见 §3.2）。

---

## 2. 工具与连接套件盘点（MCP Tool 候选识别）

### 2.1 现有标准入口与重复实现矩阵

| 能力 | 标准入口（现行权威版） | 平行/历史重复实现 |
|---|---|---|
| **Oracle 连接** | `oracle_conn_kit/oracle_conn.py` → `OracleClient`（thin 模式、DSN `host:port/service`、懒连接+ping 自动重连、`ALTER SESSION SET CURRENT_SCHEMA` 防 ORA-00942、DML 自动 commit/rollback、`from_config`/`from_env` 构造器） | `kit/db.py`（对上者的单例封装：`get_db()/query/query_one/execute`）— **这是好的收编**；archive 里 30+ 个脚本各带内联 oracledb 样板（r_legacy_* 系列） |
| **CRM Auth Token** | `crm_auth/manager.py` → `CrmAuthManager._login_chain()`（preLogin{userCode}→login(form, base64 密码)→prod/logged 取 `_csrf.token`），`get_auth_token()` 缓存+强制刷新，`authed_post()` 注入 X-CSRF-TOKEN 且 401/403/302/sessionTimeout 自动重登一次；`_default_manager()` 进程级单例；凭据只读 `CRM_BASE_URL/CRM_USERNAME/CRM_PASSWORD` 环境变量 | `_probe_stale_token.py`/`_probe_pwd_111111.py`（验证探针，属测试非重复实现）；历史 HAR 手工提 token（`10.26.128.13_token.txt`、`_login_extract1/2.txt`） |
| **transferRest API 请求** | `kit/api.py` → `send_request()`（强制覆盖 Authorization、`gen_request_id()` 毫秒时间戳+进程序列防碰撞、打印一行摘要） | **3 套平行**：①`_tools/ytlc_api.py`（老版 `call()`，默认 AUTH_LITERAL 失效 token！）；②`common/runner.py call_api()`（叠加 requestId/channelId 自动注入+biz 信封适配，复用 kit.api 传输——半收编状态）；③archive 内 40+ 脚本内联 requests（STAGE-4 已声明清除，但只清了 runbooks 9 个） |
| **知识追加** | `kit/brain.py` → `append_brain()/update_progress()`（sidecar `.lock` 文件锁 fcntl/msvcrt、append-only、fsync） | **18+ 套历史 appender**（`_tools/archive/r_brain_writers/brain_append_1~5.py`、`a2/a4/a5_append_brain.py`、`_tools/agent3_brain_append.py`、`append_brain_7193.py`、`brain_retest_append.py`、`brain_tc11_*.py`、runbooks/`_append_brain*.py`…全部手写 open('a')，无锁或锁法不一） |

**结论**：连接逻辑不是"没有标准"，而是**标准已经长出来但没有垄断**——kit/ 是收编层（STAGE-4 重构已完成 runbooks 9 脚本），`_tools/` 99 个活跃脚本与 archive 319 个仍是"每次任务现写 probe"模式的产物。

### 2.2 `_tmp_*.py` 与 `db_discover*.txt` 的高频操作归类

对 10 个根目录 `_tmp_*.py` 做导入+SQL 性质扫描：**全部 import kit、全部只含 SELECT、无一 DML**。具体分三类：
- SQL 取证复核（`_tmp_ev_sql.py/ev_sql2/ev_sql3.py`——V$SQL/事件表核验；`_tmp_r1_verify.py`/`r1b.py`——R1 轮结论复核；`_tmp_hunt2.py`——数据追查）
- 侦察探路（`_tmp_recon1/2/3.py`——queryMsisdnList 矩阵前置侦察）
- HAR 解析（`_tmp_har.py`——从登录抓包提取调用链）

`db_discover*.txt`（16 个）+`db_final*.txt`（2 个）= `_tools/archive/r_probes/db_discover1~16.py` 的输出快照，全部围绕 **queryMsisdnList 任务的 DB 侦察**：含 CHANNEL 列普查（159 张表）、CONTACT_CHANNEL 字典（37 渠道）、渠道→组织映射、套餐矩阵分布、prepaid/postpaid 候选号池（db_final.txt 的 UC3/6/8/9 候选清单）。

### 2.3 提炼：8 个最高频原子能力（MCP Tool 候选清单）

| # | 原子能力（拟 MCP Tool） | 现有实现原料 | 读/写性质 |
|---|---|---|---|
| 1 | **`db_query`**：只读 SELECT + schema 上下文（CC/CC2/CRM 三 schema 感知，防 R1"划拨写错 schema"级误判） | `kit/db.py query/query_one` + `oracle_conn_kit` | **纯只读** |
| 2 | **`db_schema_discover`**：表/列/注释/行数普查（all_tab_columns 系） | db_discover1~16 的模式 + `kit.precheck` SQL 模板 | **纯只读** |
| 3 | **`openapi_lookup`**：path→required/enum/description 契约查询（1.4MB JSON 免全量载入，附鉴权风格标注） | `kit/schema.py load_openapi/get_required_fields`（已缓存 177 paths） | **纯只读** |
| 4 | **`bss_api_call`**：transferRest 统一请求（信封适配 `body.result.resultCode`、errwin 50 字符截断、requestId/channelId 自动注入、BETA/TRUNK 环境显式切换） | `kit/api.py send_request` + `common/runner.call_api` + `common/asserts.biz_result` | 查询类只读；**业务 POST = 写** |
| 5 | **`crm_auth`**：CRM Portal 登录链/CSRF token/`authed_post` | `crm_auth/manager.py`（完整成熟） | 读（鉴权）；evictNode 通道触发服务端缓存变更 |
| 6 | **`config_toggle_evict`**：QUERY_BY_CHANNEL_ID Y/N 切换 + evictNode 刷缓存 | `common/db_helper.set_query_by_channel_id` + `common/cache_refresher.evict_config_node` | **写**（DB UPDATE+缓存失效，需二次确认） |
| 7 | **`stock_mirror_ops`**：三 schema 镜像划拨/按号码清单定点释放（含台账） | `apis/queryMsisdnList/test_scenarios.py allocate_org_stock/release_t_state`（`_ALLOC_LEDGER` 台账机制已内置） | **写**（UPDATE ORG_ID / T→A，需二次确认+台账还原） |
| 8 | **`brain_progress_append`** + **`docx_report_gen`**：锁定追加知识/进度 + TA_template 格式报告 | `kit/brain.py`（文件锁已成熟）+ `_tools/gen_*_docx.py`（python-docx 1.2.0，三个生成器 13/16/42 KB） | 写（仅本地文件，不动业务） |

> 写类工具的防呆要点（从 brain 教训提炼）：① 写前强制快照+台账（`_ALLOC_LEDGER` 模式）；② CRM.ACC_NBR 存量 T≈580 万是业务状态，**禁止批量 UPDATE 释放**（db_helper.py 模块头铁律）；③ setAutoReload 用后必须恢复基线（N+[] → settle → Y+基线明细）。

---

## 3. 业务场景与验证资产梳理

### 3.1 典型端到端测试闭环（v26 回归 + 7193 并发两代范式）

**第一代（v26 回归，runbooks 范式）**：
```
CRM/环境 token → kit.api.send_request(POST 业务接口)
  → kit.errwin.extract_err(50 字符窗口) → kit.db.query 落库复核
  → queryOrderHis 终态轮询(C=完成/G=受理中, 异步 4~5s+1s 退避)
  → 报告落盘 v26_*/TC-xx_report.md → kit.brain.append_brain 沉淀
```
铁律实例：newConnection 六项强制偏差（env token/省 dealerBranchCode/不传 msisdn+simICCID 走 dummy 分配/plan 100044/item 级 newBillingAcctInfo/amount=qryFeeTotal）——见 `_tools/runbooks/TC01_prepaid.py` 模块 docstring 的 "Lineage (proven winner, DO NOT regress)"。

**第二代（7193/queryMsisdnList，框架范式）**：
```
pytest apis/queryMsisdnList/test_scenarios.py
  → 改配置(db_helper.set_query_by_channel_id) → evictNode 刷缓存(cache_refresher)
  → 三 schema 镜像划拨(allocate_org_stock) → queryMsisdnList 请求
  → V$SQL 归因(sql_snapshot/sql_delta_label) + DB 反查归属断言
  → release_t_state 定点释放 → 还原配置 → history.json + 缺陷报告
```
```
python -m scenarios.run SCN-7193-01 --msisdn 011480007902
  → common.concurrent.run_barrier/run_burst 并发齐射
  → settle 轮询终态 → asserts.check_detail(漏补充属性核心断言)
  → history.json(case_id=SCN-7193-01.R4.final) → Test_7193/evidence_*.json 证据
```

**资产分布**：`v26_prerollback/`(14 报告) + `v26_postrollback/`(11 报告+docx) + `v26_postrollback2/`(7 报告+2 docx+task_progress.md+test_prompt.txt 17KB) + `Test_7193/`（evidence_scn.json 62KB + evidence_sweep.json 124KB + summary.json + TA_BZ6395_7193.docx）+ 6 个根目录/子目录 docx（TA_template.docx=模板、ZTPD-2776_Test_Report.docx=331KB 正式报告等，zip 结构完整可解析）。

### 3.2 环境管理与安全暴露

**环境矩阵（实测提取）**：

| 环境 | 地址 | 出处 |
|---|---|---|
| BSS API YTLC-BETA | `http://10.26.128.7:9097/api/transferRest` | `kit/api.py:19 BASE_URL`（硬编码）、OpenAPI servers、YTLC-BETA.json |
| BSS API YTLC-TRUNK | `http://10.26.128.14:9097/api/transferRest` | `scenarios/run.py:29` **运行时 monkey-patch** `kit_api.BASE_URL` |
| Oracle OCS | `10.26.128.2:11521/cc`，user=cc，**密码明文（值已脱敏，Phase 2 起加密为 enc:v1:）** | `config_ocs.json:2-8` |
| Oracle preprod | `10.26.128.32:11521/cc`，**密码同明文** | `config_preprod.json` |
| CRM Portal | `10.26.128.13:9110` | `crm_auth/`（环境变量 CRM_BASE_URL） |
| Redis 集群 | 10.26.128.47~49:28001/28002 | 两 config（enc:v1: 加密） |

**问题实证**：
1. **明文凭证四处暴露**：①`config_ocs.json`/`config_preprod.json` 的 db.password 明文（对比：同文件 ssh/redis 密码已 enc:v1: 加密——加密设施现成却没用于 DB）；②`apifox_credential.txt` 明文 Apifox token（已隔离轮换，值脱敏）（ProjectID 5536546）；③`kit/api.py:20 TOKEN` 硬编码 base64 BSS token；④根目录 `10.26.128.13_login.txt`（39.7 MB，503,527 行 HAR，含登录全链路）+ `_login_extract1.txt`（含 base64 编码的明文口令——值已脱敏并轮换，crm_auth/manager.py docstring 记载了同一勘误）。
2. **硬编码 IP 扩散**：28 个活跃 .py 含 `10.26.128.x` 字面量（TRUNK ×19、BETA ×8、CRM ×5、DB ×1）——环境切换靠改代码或运行时补丁（`scenarios/run.py` 的 BASE_URL 突变即是权宜）。
3. **配置双轨**：`config_ocs.json` vs `config_preprod.json` 只有 host 差异却整份复制（redis 节点完全相同）；`YTLC-BETA.json` 是 Apifox 环境导出（含 `{{token}}` 值），与 kit/api.py 内 TOKEN 是两份独立事实源。
4. **失效 token 陷阱制度化**：OpenAPI 151 处字面量 token 全 401（brain 首节教训），`_tools/ytlc_api.py` 的 `call()` **默认参数仍是 AUTH_LITERAL**——误用即 401。

### 3.3 场景资产结构质量（评测集/RAG 元数据打底观察）

- `scenarios/SCN-7193-01_*.json` 结构良好（scenario_id/title/source/defect_summary/target_api/verify_api/error_catalog_trunk/rounds/cleanup/pass_criteria/fail_criteria 21 字段）——**这已经是接近 RAG 元数据标准的知识块**，可直接作为 schema 蓝本。
- `apis/setAutoReload/config.json`：request/response schema + known_traps(10 条实测陷阱) + env_trunk——单接口契约+陷阱的分层范式成熟。
- `apis/setAutoReload/test_cases.json`：25 条（PASS 8/FAIL 2/**15 条 verdict=None 未执行**——增量执行痕迹）。
- history.json：setAutoReload 17 条（6 PASS/11 FAIL）、queryMsisdnList 39 条（27 PASS/6 FAIL/6 BLOCKED）——**天然评测集**，含完整请求/响应/断言明细。
- `pytest.ini`：仅 1 个 marker（scenario）——标记体系极简，扩展空间大。

---

## 4. 历史垃圾与冗余文件识别（清理清单建议）

> 全部为**疑似**一次性过程产物；Phase 1 未做任何删除，以下为归档/清理建议+成因分析+依赖警示。

### 4.1 根目录垃圾普查（实测分组，共 61 个疑似过程文件 / ≈41 MB）

| 分组 | 文件数 | 体积 | 成因 | 归档/清理注意 |
|---|---|---|---|---|
| `10.26.128.13_login.txt` + `_token.txt` | 2 | **39.67 MB** | 浏览器 HAR 抓包落盘（登录链+token 链取证） | **含明文密码流量，优先处理**：提取必要字段后移入密档或粉碎；crm_auth/ 已代码化，HAR 原始件无再引用 |
| `_dec_*.txt`（BRAIN/INDEX/TC01/TC02/api/d8/db） | 7 | 70 KB | Windows 控制台 GBK/UTF-16 转码灾难：`type`/重定向输出 md 时编码错乱，Agent 反复"解码抢救" brain/INDEX/报告 | 纯阅读残渣，无引用；是**编码地狱的化石证据**（MCP 化后应消灭此问题源） |
| `_brain_dump.txt`/`_brain_tc05.txt`/`_read_brain.txt`/`_read_idx.txt`/`_read_map.txt`/`_idx_dump.txt` | 6 | 121 KB | 每次 Agent 上下文丢失后用 python 重新 dump brain/INDEX 全文到 txt 再读 | 内容与 shared_brain.md/INDEX.md 100% 冗余（快照会过期），可整体归档 |
| `_login_extract1/2.txt` | 2 | 33 KB | HAR 手工提链（preLogin/login/logged 参数取证） | 含 base64 密码；crm_auth/_probe_* 已固化结论 |
| `_diag_*.out`（canary/tc10_retry/unreserve） | 3 | 444 B | 探针 stdout 重定向 | 单次诊断残留 |
| `_tc0*_*.txt/log/out`（tc0305/tc03/tc05×4） | 6 | 5.3 KB | TC 执行日志/响应片段落盘 | 结论已入 brain/报告，原件可归档 |
| `_tmp_*.py`（10 个） | 10 | 28.7 KB | 每轮现写的只读取证脚本（§2.2） | **MCP db_query 工具化后此类文件应停止产生**；归档进 _tools/archive |
| `db_discover*.txt`（16+2） | 18 | 70 KB | queryMsisdnList 侦察输出快照 | **知识价值高但载体脆弱**：应转入 RAG 知识块（表关系/渠道字典/候选池），原文归档 |
| `shared_brain.md.lock` / `task_progress.md.lock` | 2 | 0 B | `kit/brain.py _FileLock` 的 sidecar 锁残留（正常机制，进程退出后空文件留下） | 无害；可定期清（kit.brain 每次自动重建） |
| `TRUNC(SYSDATE)` | 1 | 0 B | **Windows cmd 引号事故**：SQL 片段未加引号被当文件名创建 | 直接删（文件名含括号即证据） |
| `_probe_idx.py` / `probe.txt` | 2 | 22 B | 空探针（0B）与 hello-world（`Python 3.14.7`/`hello`） | 直接删 |
| `_tools/` 根层 99 个 .py | 99 | ~600 KB | 各轮 probe/report-writer/brain-appender（87 只读+12 写） | 大部分应被 MCP 工具吸收后归档；**runbooks/ 9 个是活资产勿动** |

### 4.2 归档依赖关系警示（清理前必读）

1. **`_tools/runbooks/` 是唯一"活"资产**（README.md 含 lineage 表，每个脚本头部有 proven-winner 血统注释）——清理 `_tools/` 时白名单保护。
2. **`_tools/evidence_zips/TC03_evidence.zip`（138 KB）**：TC-03 的证据包，报告引用链的一部分，保留。
3. **`_tools/gen_*_docx.py` 三个生成器**：报告生产工具（python-docx），MCP `docx_report_gen` 的直接原料，保留并收编。
4. **`_tools/ytlc_api.py`**：虽然含失效 token 默认值，但可能仍被历史脚本 import——归档前 grep 引用（本次扫描未见活跃引用，风险低）。
5. **db_discover 系列的"知识"必须先萃取再归档**：CONTACT_CHANNEL 字典（37 渠道）、渠道→组织映射、UC 候选号池在 brain/INDEX 中被引用（"db_final.txt 的 UC3/6/8 候选"），直接删除会断知识链。

### 4.3 结构性漂移（比垃圾更危险）

| 漂移 | 实证 |
|---|---|
| brain 引用不存在的目录 | `shared_brain.md:719` 引 `v27_retest_7193/` → 实际为 `Test_7193/` |
| `task_progress.md` 双位置 | `kit/brain.py:15 PROGRESS_PATH=根目录/task_progress.md`（**不存在**）；活文件在 `v26_postrollback2/task_progress.md` |
| INDEX.md 大小写双态 | 文件名 INDEX.md，SOP/自述引 index.md（Windows 同文件；git/Linux 断链风险） |
| summary.json vs brain 口径 | 7193 间隔 1500/2000ms：summary=DEFECT vs brain=灰区；`max_repro_interval_ms=2000` vs "最长复现间隔=700ms" |

---

## 5. 现有工作流瓶颈诊断（Agent 第一视角）

### Q1：找接口/查表结构时，最容易卡壳、耗 Token、产生幻觉的位置

1. **接口定位黑洞**：`Default module.openapi.json` 1.4 MB 每次任务都要载入解析；`openapi_index.txt` 只有 `方法 path summary` 两个字段，**没有鉴权依赖、前置条件、关联 DB 表、读写性质**。找一个"管销户的接口"要靠 summary 关键词碰运气（171/179 无 operationId），然后还得翻 brain 才知道 `termination 的 eligibleCheck=Y 只校验不落单`。最贵的幻觉源：**OpenAPI 的 151 处失效字面量 token**——契约里写的鉴权方式是错的，真实规则（env {{token}}）只在 brain 第一节。
2. **表结构考古**：查"订单表在哪"的答案是分层的——brain 流水账里 10-26 22:24 的勘误节（"CRM.cust_order 主键列是 cust_order_nbr 不是 nbr"）+ db_discover 18 个 txt + kit/precheck.py 的 SQL 常量。**列名勘误藏在 724 行中段**，错过即复现 ORA-00904 白查一轮。schema 归属（CRM vs CC vs CC2）更是 R1 整轮误判的根因（服务实读 CRM.ACC_NBR，762 万行）。
3. **编码地狱**：Windows GBK 控制台 vs UTF-8 文件，每次会话开头都要 `chcp 65001` + stdout wrapper 咒语（runbooks 9 个脚本每个都内置这段防御代码）；read_file 工具对含中文 md/txt 直接报 binary，于是诞生了 `_dec_*/_read_*/_brain_*` 共 15+ 个转存残渣——**每轮上下文重建成本约 60~120 KB Token**，其中大部分是 brain/INDEX 的重复阅读。
4. **知识时效性不可判**：shared_brain 无版本无衰减，"S-DAT-00020 故障"（2026-10-26）与"dummy SIM 处方"（永久有效）混排，Agent 无法区分"这是上个时辰的事故还是永久规则"，只能全信或全弃。

### Q2：最需要封装为固定防呆 MCP Tool 的动作（省掉每次重写 Python）

按 ROI 排序：
1. **`db_query`（只读 SELECT）**——本次普查 `_tools` 87/99 个只读脚本、根目录 10 个 _tmp 全是 SELECT，**一个参数化的只读查询工具能吸收历史脚本的 80%**。
2. **`db_schema_discover`**——db_discover 18 个 txt 的教训：表/列普查应是一条工具调用而非 18 个脚本。
3. **`openapi_lookup`**——契约查询+鉴权风格标注+失效 token 预警，直接消灭 401 陷阱与 1.4MB 全量载入。
4. **`bss_api_call`**——信封适配/resultId 注入/errwin 截断/环境切换四合一，并把 `_tools/ytlc_api.py`（默认失效 token）这类危险旧入口废弃。
5. **`crm_auth`**——CRM 登录链已成熟（crm_auth/manager.py），只差 MCP 化暴露；evictNode 作为唯一合法通道（cache_refresher 的强约定）一并封装。
6. 写类三件套（`config_toggle_evict`/`stock_mirror_ops`/基线恢复）**必须带防呆**：快照前置、台账登记、三 schema 镜像、禁批量释放、二次确认——这些铁律现在散落在 db_helper 模块头注释里，MCP 化后应固化为工具内强制逻辑而非文档约定。

### Q3：最需要从 shared_brain.md / db_discover*.txt 剥离的 RAG 知识块

| 知识块 | 来源 | 检索标签（建议元数据） | 时效性 |
|---|---|---|---|
| **错误码字典**（1001/1003/1011/1012/1014/1015/1016/1020/1065/2034/2064/9999 + POST-API-*/CC-S-*/S-DAT-*） | brain 48 处 + INDEX 缺陷节 | api、resultCode、errorCode、处置处方 | 稳定 |
| **DB 表关系图谱**（acc_nbr↔sim_nbr↔sim_card、subs、used_res、prod、acct、cust_order(cust_order_nbr!)、order_item、EVENT_PAYMENT(1RM=10000)） | db_discover + brain 勘误节 | schema、表、列、关联链 | 稳定 |
| **黄金 payload 处方库**（per-API proven body：newConnection 六偏差/换卡两步法/充值档位规则/加装包两段式…） | brain TC-xx✅ 节 + runbooks docstring | api、场景、前置条件 | 稳定（随版本复验） |
| **环境事实卡**（BETA/TRUNK/DB/CRM 地址、三 schema 镜像铁律、dummy SIM 机制、POST_STATE 字典、D/A 态套餐筛选 SQL） | INDEX + db_discover + config | env、endpoint、schema | 稳定 |
| **一次性资源池**（干净客户池、prepaid/postpaid 候选号、MSISDN 基线） | db_final.txt + brain 流水 | 资源类型、状态、消费记录 | **高时效**（每轮变，需动态查库而非静态索引） |
| **异步终态语义**（订单 G→C、settle 4~5s、写落库 0.3~2s、eligibleCheck Y/N 语义） | brain | api、异步、轮询策略 | 稳定 |
| **缺陷档案**（DEF-1/2/3、7193 并发窗口 700ms/安全间隔 3s） | INDEX + Test_7193 + 报告 | 缺陷号、任务单、复现条件 | 稳定（随修复版本更新） |
| **事故时间线**（S-DAT-00020 三波发作-自愈） | brain | 事故、时间窗、爆炸半径 | **过期衰减**（仅作模式参考） |

剥离原则：**"稳定规范"进静态 RAG 索引；"高时效资源状态"改为 MCP 工具实时查询（db 层），不进索引；"单轮流水"归档为审计 trail 不参与检索**。shared_brain 里的重复段（TC-01×2、STAGE-4×2）与幽灵引用（v27_retest_7193/）应在剥离时去重修正。

---

## 6. 需人类技术负责人确认的业务边界问题

1. **MCP Server 允许连接的环境白名单**：BSS BETA（10.26.128.7:9097）、BSS TRUNK（10.26.128.14:9097）、OCS Oracle（10.26.128.2:11521）、preprod Oracle（10.26.128.32:11521）、CRM Portal（10.26.128.13:9110）——哪些进白名单？是否全部允许直连，还是部分需要跳板/只读账号降权？TRUNK 与 BETA 的用途分工（缺陷复现 vs 回归基线）是否固化为环境元数据？
2. **写操作确认策略**：`config_item_param` 开关切换、三 schema 镜像划拨、T 状态定点释放、测试号基线恢复（N+[]/Y+明细）——哪些允许 MCP 工具在"快照+台账+自动还原"保障下自动执行，哪些必须人工二次确认？CRM.ACC_NBR 存量 T≈580 万禁批量释放这条红线是否升级为工具级硬编码断言？
3. **凭证治理与 HAR 处置**：`config_ocs.json`/`config_preprod.json` 的明文 DB 密码（值已脱敏，现 enc:v1:）、`apifox_credential.txt` 的活 token（已隔离）、`kit/api.py` 硬编码 BSS token、根目录 39.7 MB 含登录流量的 HAR——迁移到环境变量/密钥库的计划与时间点？Apifox token 是否需要轮换？HAR 是否在证据提取后销毁？
4. **shared_brain.md 重构授权**：现行"append-only 铁律"（kit.brain 注释与 SOP 第⑤步）与 RAG 剥离所需的去重/拆分/勘误修正（TC-01 双份、幽灵路径 v27_retest_7193、SUMMARY 口径冲突）相抵触——重结构化是否视为"破坏知识文件"？建议方案：冻结原文件为只读审计底稿 + 生成结构化知识库派生层，请确认可接受。
5. **评测集权威口径**：7193 间隔扫描中 1500/2000ms 的判定（summary.json=DEFECT vs shared_brain=灰区"切换成功但改额被拒"）以哪个为准？`max_repro_interval_ms` 取 2000 还是 700？另 TRUNK 经 R4 金丝雀确认未部署修复版——缺陷验证的权威环境是 TRUNK 还是等待修复部署后复测？此口径将直接决定 RAG 缺陷档案块与评测集断言的写法。

---

## 附录 A：取证脚本与只读声明

- 本次侦察使用的全部临时脚本置于 `_recon_phase1/`（本会话新建部分已在报告产出后清理；该目录中 11:21-11:30 时间戳的 9 个文件为**前次会话遗留**的同类侦察脚本，按"严禁删除现有文件"原则未动，建议 Phase 2 一并处置）。
- 全程未对任何业务代码/配置/知识文件/DB 执行写操作；所有统计（openapi 解析、DML 扫描、IP/凭证扫描、重复段定位、HAR 结构检查）均为只读解析。
- 关键数据可复现路径：`openapi` 统计=JSON 解析 `paths/components`；写脚本判定=正则 `UPDATE…SET|INSERT INTO|DELETE FROM|send_request("POST"|authed_post`；重复段=逐行比对 shared_brain.md 185-261/359-404；幽灵路径=`os.path.exists('v27_retest_7193')=False`。
