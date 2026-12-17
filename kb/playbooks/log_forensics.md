---
id: playbook.log-forensics
domain: playbook
access_mode: read
source_files:
  - SQL_LOG_FORENSICS_REPORT.md
  - _tools/ssh_live_tail.py
  - _tools/ssh_vsql_full.py
  - _tools/ssh_bind_capture.py
keywords: [日志取证, V$SQL, 绑定变量, BIND_CAPTURE, rn, transferRest, 9097, 环境路由, SQL_ID]
freshness: stable
updated: 2026-12-14
---

# 处方：SQL 级日志取证三步法（V$SQL_BIND_CAPTURE）

## 何时用

开发说"要看服务器日志才能定性 SQL 参数"，但：
- 日志文件停写/无权限/queryMsisdnList 不经核心层（128.6 的 cvbsapi 直查）；
- 或需要回答 "`rn <= ?` 的 ? 到底是几" 这种**绑定变量级**问题。

文件日志只能看到 SQL 文本（`WHERE rn <= :1`），**绑定变量的真值只在 DB 端**。

## 三步法

1. **锁 SQL_ID**：请求前后各拍一次 `V$SQL`（SQL_ID, EXECUTIONS），diff 出 EXECUTIONS 增加的行
   （预选集可能漏，直接全量 diff——见 `_tools/ssh_vsql_full.py`）。
2. **抓绑定**：`V$SQL_BIND_CAPTURE WHERE SQL_ID=... ORDER BY POSITION`（statistics_level=TYPICAL 即可用；
   注意它只保留**最后一次捕获**，且捕获有间隔——用对照实验矩阵 n=1/3/5/100 逐个打，看值是否随 n 变化）。
3. **环境对照**：同一参数打全部候选环境（128.6/128.7/128.14 的 9097），每个都看 SQL_ID 路由差
   —— SQL 路由差 = 部署版本差，这是"手测全是公共池"类问题的最快定性路径。

## 本环境铁律（2026-12-14 实证，两轮）

| 事实 | 证据 |
|---|---|
| **128.6 (Ytlctestcvbs01) ≠ TRUNK**。它也是一台 9097 全栈一体机；同参数下走 POOL_ONLY（无渠道腿） | ss30 三台对照 |
| TRUNK=128.14 的 UNION SQL 带 `ORG_ID IN ('41668')` 且 `:3=5`（传参正确） | cvrrfm5tcx4b8 绑定捕获 |
| POOL_ONLY (16gtg8h6s5wm1) 的 `ROWNUM<=:1` 恒=1，但**循环执行 n 次**，返回数量正确 | ss26 n 矩阵 |
| `41813` 在 10.26.128.2 三 schema 不存在（BFM_ORG/ACC_NBR 均 0 行）；YESS→41668 | ss_db_precheck + r2_replay |
| bpcrmSql.log/bpcrmService.log 2026-12-14 10:51 后停写；queryMsisdnList 在 128.6 不经 bpcrm Dubbo 层 | ss5/ss15 |
| bpcrm.log 12:00 后只有心跳（DubboServerHandler 业务 0 条） | ss15 |
| **服务端参数形态 = 绑定变量**：CONTACT_CHANNEL `5b4xskwyufa8d :1='4'`、BFM_ORG `d9yjrgqw1hugn :1='YESS' :2='101'`；CombinedResults 尾条件全部 `rn <= :n`（无字面量形态） | r2_binds |
| **环境指纹对照法**：开发日志（端口 8481 / DB_USER ytl_crm_dev / 41813 / rn<=1 字面量）与本库（9097 / CC/CRM / 41668 / 绑定变量）完全对不上 → 开发贴的是另一环境+另一代码版本；ytl_crm_dev 在本库 DBA_USERS 不存在 | r2_users |

## SSH 取证脚手架

- 凭证：`config_ocs.json` `ssh2` 段（crm@，bpcrm 层）+ `ssh3` 段（crmapi@，crmapi 层——**128.6 与 128.13 密码相同**）+ `ssh4` 段（cvbsapi@128.13，cvbsapi 层）。
- 持续监听：`_tools/ssh_live_tail.py`（bpcrm 层） / `_tools/crmapi_live_tail.py`（**crmapi 层——queryMsisdnList 的真正 SQL 落点**）。
- 坑：`bpcrmService.log`/`bpcrmSql.log` 的写入由 logback 级别控制，可能被运维关掉；
  cvbsapi 目录 crm 用户不可读（Permission denied）。
- **R4 修正（2026-12-14 下午）**：queryMsisdnList 的 SQL 落点是 **crmapi 层**
  `/web/crmapi/r13/logs/crmapi/crmapiSql.log`（crmapi@ 凭证，格式与开发日志
  同构且打印**字面量 SQL**，绑定变量已代入）——R3 盯 bpcrm 层是盯错了层。
  crmapiService.log 10:27 后停写，Sql.log 活跃。crmapi Connector=9084。

## R4 关键结论（2026-12-14 15:33 A/B 实验，crmapi 层实弹）

| 事实 | 证据 |
|---|---|
| crmapiSql.log 与开发日志**同构**（===sql===/DbName/dbBackService/DB_USER/字面量 SQL） | r4_recon |
| **纯 channelId=4 不触发渠道腿**：不查 BFM_ORG('YESS')、不拼 UNION，直接 POOL_ONLY `ROWNUM<=5` | r4_fire + r4_ab A |
| **+dealerBranchCode 触发渠道腿**：BFM_ORG(ORG_CODE=) → BFM_ORG_CHANNEL(ORG_ID,CHANNEL_ID) → UNION 两段 `rn<=5`，返回 5/5 org 命中 | r4_ab B |
| **rn 传参正确铁证（字面量直读）**：n=1→`ROWNUM<=1`, n=3→`rn<=3`, n=5→`ROWNUM<=5`, n=100→`ROWNUM<=100` | crmapiSql.log n 矩阵 |
| A 路径 channelId "失踪"：crmapi.log 全天 channelId 仅 1 命中（dealer 腿缓存行）；ORG_BY_CODE 缓存键只在 B 路径出现 | r4_ab_business_chain |
| QUERY_BY_CHANNEL_ID 在 crmapi 层 0 读取痕迹（ConfigItemCache 只读 MAX_QUERY_QUANTITY=200） | r4_configitemcache |

## R5 关键结论（2026-12-14 16:28~16:33，128.13 crmapi 层实弹，SQL 逻辑一致性终裁）

| 事实 | 证据 |
|---|---|
| **128.13 = SQL 逻辑与开发版本完全一致的基准机**：纯 channelId=4 触发完整渠道腿（SQL#1→BFM_ORG(YESS)→UNION 两段 rn<=5 字面量） | r5_crmapi_fire 16:28:49 实拍 |
| 128.13 与 128.6 是**同名克隆姐妹机但行为相反**（128.6 纯 channelId 不触发渠道腿；两机 crmapi PID 不同=不同物理机）；crmapi 密码两机相同 | r5_recon7 + recon9 |
| **128.13 服务端 schema = CRM2**（DB_USER=CRM2，V$SQL PARSING_SCHEMA 含 CRM2）——库存划拨必须四 schema（CC/CC2/CRM/**CRM2**）；CRM 侧库存对 128.13 不可见 | r5_final_verify + r5_alloc_retest |
| YESS→41668（Yes Shop）在 128.13 缓存日志实锤；41813 四 schema 全部 0 行（开发库数据） | r5_final_verify |
| 41668 在 CRM2 零库存=128.13"手测全公共池"根因（**数据问题非代码**）；四 schema 划拨 5 号后渠道腿立即出号（前 2 个 org=41668 priority=1 优先） | r5_alloc_retest C 组 |
| 请求出号后会留 T（CC/CC2）与 C 状态残留——**C 状态也是软锁**，清理时要 T/C 一起扫（本轮 23 T + 4 C 定点清零） | r5_residue_cleanup |
| evictNode 打 9110 portal 时，**cvbsapi 层订阅 CONFIG_ITEM 树同步刷新 QUERY_BY_CHANNEL_ID**（R4 悬案"开关由谁消费"的答案）；渠道腿执行在 crmapi 层 | r5_live_tail 16:26:06 Thread-20 |

## R6 关键结论（2026-12-14 17:10~17:20，128.13 全量业务矩阵终验，9 场景）

| 事实 | 证据 |
|---|---|
| **A 组全 PASS：DEF-1（渠道腿缺失）在 128.13 不成立**——纯 channelId=4 触发完整渠道腿（CONTACT_CHANNEL→BFM_ORG→UNION 两段 IN('41668')），返回 5/5 org=41668；仅 128.6 旧包走 POOL_ONLY | qms_matrix_sql_A1.txt |
| **DEF-2（开关未接线）在 128.13 不成立**：N 时纯 channelId 被完全忽略（窗口零渠道腿 SQL，POOL_ONLY 单段，5/5 全 NULL）；N+dealer=IN('63656')（渠道 org 剔除、dealer 腿保留）；Y↔N 行为即时切换（evictNode 链路全通） | qms_matrix_sql_B1/B2.txt |
| **无 rn<=1 写死**：UNION 路径尾行 `WHERE rn <= n`、POOL_ONLY/ORG_ONLY 路径尾行 `WHERE ROWNUM <= n`，字面量均=请求 n（n=5/100 实测）。**注意：C1 窗口 "rn<=1" 误报= `ROWNUM <= 10000` 采样上限子串误命中**——断言要带词边界 | qms_rn_check.py |
| **三条 SQL 形态全景**：①UNION_ORG_POOL（Y+渠道/ dealer 腿）`WITH CombinedResults` 两段+`rn<=n`；②POOL_ONLY（N 纯渠道/无腿）单段 `ORG_ID IS NULL`+`ROWNUM<=n`；③ORG_ONLY（poolFlag=N）单段 `IN('63656')` **只带 dealer 组织（渠道 org 不参与）**+`ROWNUM<=n` | qms_matrix_sql_{B1,C2}.txt |
| C1 n=100 补足：组织段前缀 8（划拨 6+自然 2）+池段 92，前缀连续无交叉；C2 部分返回 3/5（库存<请求，规格歧义维持记录） | qms_matrix_result.json |
| A3/B3 维持 1001 BLOCKED（channelId 必传，入口校验，零业务 SQL），DEF-3 待产品 | qms_matrix_result.json |
| **触碰残留三态**：T、C、以及 `IS_BINDING_FLAG='Y'`（划拨号被返回后回 A 但 flag 不清）——清理三态一起扫（本轮开场清 1 C+4 flag） | qms_matrix_prepare/cleanup.py |
| 零残留终验 PASS：台账 ORG→NULL、touched T/C=0、库存回基线（CC/CC2=0、CRM=5+5、CRM2=2+0）、配置恢复 Y | qms_matrix_cleanup.py 输出 |

## 清理红线（本轮事故教训）

T 释放必须按**本轮触碰过的号码清单**定点 UPDATE（`WHERE ACC_NBR IN (...) AND STATE='T'`），
**禁止按 `ACC_NBR_STATE='T'` 全量捞**——会误伤其他组织的存量 T 号码（本轮误改 org41675 51 行，已恢复）。
**补充（R5/R6）：C 状态与 IS_BINDING_FLAG='Y' 同为软锁残留，定点清扫三态一起扫。**
