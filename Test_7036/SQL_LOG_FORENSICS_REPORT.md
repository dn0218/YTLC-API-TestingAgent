# SQL_LOG_FORENSICS_REPORT.md — 实时日志 + V$SQL 双通道取证（2026-12-14）

> 执行人：AI 测试工程师（cptr）｜任务来源：王文（开发）反馈"手动测试全公共池号码可能是随机导致，必须查服务器端 SQL 日志定性"
> 通道：SSH paramiko（10.26.128.6 crm@）+ kit.db（Oracle 10.26.128.2:11521/cc）+ MCP（mcpo 8010）
> 证据文件：`_tools/ss3_trigger.json`、`_tools/ss18/ss19_vsql_delta.json`、`_tools/ss26_n_matrix.json`、`_tools/bpcrm_live_tail.txt`、`_tools/ssh_r2_*`（第二轮）

---

## 〇、TL;DR —— 任务书 4 个疑点的最终裁定（两轮取证合并）

| # | 疑点 | 结论 | 证据 |
|---|---|---|---|
| 1 | CONTACT_CHANNEL_CODE 是不是 YESS？ | **是。channelId=4 → 'YESS'（三 schema 一致）；服务端 SQL `5b4xskwyufa8d` 绑定捕获 `:1='4'`（12:33:57 实测）** | §3 + R2§B |
| 2 | ORG_ID 是 41813 还是 41668？ | **本库（10.26.128.2）= 41668。服务端 BFM_ORG 查询 `d9yjrgqw1hugn` 绑定捕获 `:1='YESS', :2='101'`（12:33:57），同构 SQL 重放 → 41668。41813 在 BFM_ORG / ACC_NBR 均 0 行** | §3 + R2§A/R |
| 3 | 是否有两段 UNION ALL？ | **有。`cvrrfm5tcx4b8`：`ORG_ID IN ('41668')` + `ORG_ID IS NULL` 两段 UNION ALL，今天多次真实执行** | §4 |
| 4 | `rn <= ?` 的值 | **UNION 版 = 绑定变量 `:3`，实测捕获 = 5（传参正确，无写死）。本库全部 7 个 CombinedResults 变体的 rn 都是 `:n` 绑定变量，不存在 `rn <= 1` 字面量形态** | §4 + R2 |

**第二轮新增的三个决定性发现（针对开发原 SQL 日志）**：

| 开发日志特征 | 本库取证结果 | 判定 |
|---|---|---|
| 线程名 `http-nio-8481-exec-4`（端口 **8481**） | 本库 V$SESSION 无任何 nio/8481 程序；三台 9097 + 128.6 的 9110/7000 也无 8481 | **开发日志出自另一台机器（8481 端口的服务）** |
| `[DB_USER]:ytl_crm_dev` | 本库 DBA_USERS 无 ytl_crm_dev（只有 YTLC_MIG/YTLC_QUERY + CC/CC2/CRM/CRM2/POT 等） | **开发连的是另一个 DB 账号 → 另一个库** |
| `WHERE rn <= 1;` **字面量** | 本库所有 CombinedResults 的 rn 全是绑定变量 `:2`/`:3`；V$SQL + AWR 近 7 天均无 `rn<=1` 字面量形态 | **`rn<=1` 写死形态不在本库执行过——那是开发环境的旧版/另一版代码** |

> 一句话：**开发贴的日志（8481/ytl_crm_dev/41813/rn<=1 字面量）与本测试库（10.26.128.2, 用户 CC/CRM, 绑定变量, 41668, rn<=5）是两个不同的"环境+代码版本"组合。** 在本库实测：channelId=4 的 UNION SQL 正确拼出 `IN ('41668')` 且 `rn<=5`——渠道映射与分页传参都正确。

## 一、环境判定（先决问题：日志机 ≠ TRUNK 机）

王文给的日志机 `10.26.128.6 (Ytlctestcvbs01)` **不是**任务书默认的 TRUNK 环境：

| 主机 | 角色 | 本轮实证 |
|---|---|---|
| 10.26.128.6 | Ytlctestcvbs01，全栈一体机（bpcrm/uip/cvbsapi/crmapi 等 13+ Java 进程），**监听 9097/7000/9110** | SSH 直达；curl 9097 transferRest 200；同 token 可用 |
| 10.26.128.7 | BETA | 9097 可达，直连 200 |
| 10.26.128.14 | **TRUNK（MCP `YTLC_TRUNK_BASE_URL` 指向的就是它）** | 9097 可达，直连 200 |

**关键实验（三台同参数对照）**：`{channelId:4, noOfMsisdn:5, commonPoolFlag:Y}` 同时打三台的 9097，用 V$SQL EXECUTIONS 增量判路由：

| 主机 | 触发的 SQL | 行为 |
|---|---|---|
| **10.26.128.6（日志机）** | `16gtg8h6s5wm1` **POOL_ONLY**（`ROWNUM<=:1`，无 ORG 段） | 纯池 |
| 10.26.128.7（BETA） | `16gtg8h6s5wm1` POOL_ONLY | 纯池 |
| **10.26.128.14（TRUNK）** | `cvrrfm5tcx4b8` **UNION + `ORG_ID IN ('41668')` + `rn<=5`** | **渠道腿生效！** |

> **这说明：渠道组织分支的代码在 TRUNK(128.14) 上是生效的；在 128.6/128.7 上不生效（走纯池）。开发在 128.6 上手测看到的"全是公共池号码"并不是随机，而是该机部署版本就没有渠道腿（或另有开关差异）。**

## 二、日志监听的实施情况（SOP 步骤 1-3 的偏差说明）

1. **tail 监听已建立**（`_tools/ssh_live_tail.py` → `_tools/bpcrm_live_tail.txt`），但发现：
   - `bpcrmService.log` / `bpcrmSql.log` **今天 10:51:32 之后已停止写入**（logback 只剩 `bpcrm.log` 主日志在写；10:51 前的最后几条是 AgreementDealService 等无关业务）。
   - **queryMsisdnList 的处理在 128.6 上根本不经过 bpcrm 核心 Dubbo 层**（12:14-12:33 多次请求期间 `bpcrm.log` 全文 0 次 `queryMsisdnList`/`DubboServerHandler` 业务调用；只有心跳）。它由 cvbsapi(Tomcat 9097) 直接完成，而 cvbsapi 的日志目录 crm 用户无权限读（`/web/cvbsapi/` Permission denied）。
2. 因此**改用 DB 端 V$SQL / V$SQL_BIND_CAPTURE 做"SQL 级实时取证"**——这比 tail 文件日志更硬：执行计数增量证明"这条 SQL 真的跑了"，绑定变量值直接回答 `rn <= ?`。

## 三、DB 预检（疑点 1/2 静态部分）

```
CC/CC2/CRM.CONTACT_CHANNEL: CONTACT_CHANNEL_ID=4 → CONTACT_CHANNEL_CODE='YESS'（YESSHOP, channelType=3, spId=101）
CC/CC2/CRM.BFM_ORG WHERE ORG_CODE='YESS' → ORG_ID=41668 ('Yes Shop', type B, state A, parent 1)  ← 三 schema 一致
BFM_ORG WHERE ORG_ID=41813 → 0 行（三 schema）
CRM.ACC_NBR WHERE ORG_ID=41813 → 0 行（不存在该组织的任何号码）
CRM.ACC_NBR org 41668: A 状态未绑定 = 5 个（01830213770…01858766030）
CRM.ACC_NBR org 63656(dealer): A 状态未绑定 = 5 个
QUERY_BY_CHANNEL_ID (cc2.config_item_param, SP_ID=101) = 'Y'（全程未改，终检回读仍 'Y'）
```

## 四、V$SQL 全库取证（疑点 3/4 动态部分）

请求触发的 SQL（EXECUTIONS 增量铁证）与绑定变量（V$SQL_BIND_CAPTURE）：

| SQL_ID | 形态 | 触发条件 | 绑定变量实测 |
|---|---|---|---|
| `cvrrfm5tcx4b8` | `WITH CombinedResults AS (…AND NVL(A.ACC_NBR_TYPE_ID,-1) != :1 AND A.ORG_ID IN ('41668') UNION ALL …AND A.ORG_ID IS NULL) SELECT … WHERE rn <= :3`（parsing schema **CRM2**） | **TRUNK(128.14) 收到 channelId=4 请求**；MCP 通道请求（也指向 128.14） | `:1=1006, :2=1006, :3=5`（12:12:22 与 12:33:57 两次捕获，均为 **rn<=5**）|
| `1m0f0qtpsz7xm` | 同 UNION 形态，组织段 `A.ORG_ID = :1`（schema CRM） | dealerBranchCode=A77820002MN（ORG 解析 63656） | `:1=63656, :2=5`（12:32:44 实测） |
| `64hbzkmwcpw79` | UNION 形态，`IN ('63656','41668')`（channel+dealer 双组织，schema CRM2） | 历史执行 30 次 | `:1=1006,:2=1006,:3=5` |
| `16gtg8h6s5wm1` | `SELECT … FROM (…ORDER BY DBMS_RANDOM.VALUE()) WHERE ROWNUM <= :1`（**POOL_ONLY**） | 128.6 / 128.7 收到任何 queryMsisdnList | `:1=1`（12:16:43 捕获） |
| `d9yjrgqw1hugn` | `SELECT … FROM BFM_ORG WHERE ORG_CODE=:1 AND STATE='A' AND NVL(SP_ID,0)=:2`（**=开发 SQL #2 的绑定变量版**，schema CC/CC2/CRM2） | 每次选号请求的映射预查询 | `:1='YESS', :2='101'`（12:33:57 捕获；12:32:44 是 `:1='A77820002MN'` dealer 腿） |
| `5b4xskwyufa8d` | `SELECT … FROM CONTACT_CHANNEL WHERE CONTACT_CHANNEL_ID=:1`（=开发 SQL #1 的绑定版，schema CRM/CRM2） | 同上 | `:1='4'`（12:32/12:33 捕获） |

**n 矩阵实验（128.6 直连，疑点 4 的定量回答）**：

```
n=1   → 返回 1   条，POOL_ONLY 执行 +1，bind(:1)=1
n=3   → 返回 3   条，POOL_ONLY 执行 +1，bind(:1)=1
n=5   → 返回 5   条，POOL_ONLY 执行 +1，bind(:1)=1
n=100 → 返回 100 条，POOL_ONLY 执行 +1，bind(:1)=1
```

→ **POOL_ONLY 分支的 `ROWNUM <= :1` 确实恒为 1**，但服务端是**循环取号**（每轮取 1 条、循环 n 次），最终数量仍正确返回 n 条。

## 五、第二轮：开发原 SQL 逐条对齐判定

### 5.1 SQL #1 `SELECT CONTACT_CHANNEL_CODE ... WHERE CONTACT_CHANNEL_ID = 4`
- 本库服务端运行的同构 SQL 是 `5b4xskwyufa8d`（绑定变量版，`:1='4'`）。
- 现网真实行为与开发日志一致：**channelId=4 → 'YESS'**。✅ 无争议。

### 5.2 SQL #2 `SELECT ... FROM BFM_ORG WHERE ORG_CODE='YESS' AND STATE='A' AND NVL(SP_ID,0)=101`
- 本库服务端同构 SQL `d9yjrgqw1hugn`，绑定捕获 **`:1='YESS', :2='101'`**（12:33:57，由我们的 channelId=4 请求触发）。
- 同构重放（三 schema）→ **ORG_ID = 41668**（'Yes Shop'）。
- **41813 在本库不存在**（BFM_ORG 0 行；ACC_NBR 0 行；V$SQL 全部游标文本除我方调查 SQL 外 0 命中）。

### 5.3 SQL #3 `WITH CombinedResults ... ORG_ID IN ('41813') ... WHERE rn <= 1;`
- 本库全部 7 个 CombinedResults 变体（`1m0f0qtpsz7xm`/`cvrrfm5tcx4b8`/`64hbzkmwcpw79`/`8n1bg5902hgpm` 等）的尾部条件**全部是绑定变量** `rn <= :2` 或 `:3`，且捕获值 = 请求的 noOfMsisdn（5）。
- **`rn <= 1` 字面量形态在本库 V$SQL（7370 游标）与 AWR 近 7 天历史中均不存在**。
- 模拟重放 `IN ('41813')` 组织段 → 三 schema 0 行（该组织在本库无号码）。

### 5.4 结论：开发日志与本库的"环境指纹"完全对不上

| 指纹 | 开发日志 | 本库（10.26.128.2 实测） |
|---|---|---|
| 服务端口 | **8481**（http-nio-8481） | 9097（三台 transferRest）/ 128.6 另有 7000/9110，无 8481 |
| DB 账号 | **ytl_crm_dev** | 不存在（本库只有 CC/CC2/CRM/CRM2/POT…/YTLC_MIG/YTLC_QUERY） |
| 参数形态 | 字面量（`CONTACT_CHANNEL_ID = 4`、`ORG_CODE='YESS'`、`rn <= 1`） | 全部绑定变量（`:1`/`:2`/`:3`） |
| YESS 映射 | **41813** | **41668** |
| rn 截断 | `<= 1` 字面量 | `<= :3`，实测 = 5 |

→ **开发日志出自"开发自测环境"（另一台 8481 服务 + ytl_crm_dev 账号 + 41813 映射 + rn<=1 的代码版本）。** 在那个环境里 rn<=1 确实是 bug 嫌疑（noOfMsisdn=5 却取 1）；但在本测试库的现网版本中，**UNION SQL 的 rn 是绑定变量且正确传 5**。两边的代码不是同一版本——**这本身就是需要开发侧确认的第一行动项：把 TRUNK(128.14) 正在跑的构建与开发本地 8481 的构建对齐**。

## 六、为什么"手动测试全是公共池号码"——最终定性

1. **数据面**：org 41668 在 CRM 侧有 5 个 A 状态未绑定库存（非 0），"组织没库存"不成立。
2. **代码面**：TRUNK(128.14) 的 UNION SQL 带 `IN ('41668')` 且 rn<=5 —— 渠道腿代码在 TRUNK 上是生效的。
3. **部署面**：**128.6（王文手测的机器）与 128.7 的 9097 在同参数下只触发 POOL_ONLY**——这两台的版本没有渠道腿（与历轮 R4/R5 结论方向一致，但注意**官方 TRUNK=128.14 现在有渠道腿**，版本拓扑需开发侧重新确认哪台是"最新部署"）。
4. 41813：**本库无此映射**。开发环境（ytl_crm_dev 库）的 YESS 映射是 41813，需开发提供该库坐标后单独复核其库存。

## 七、给研发/王文的回复口径（第二轮更新）

1. **请先对齐环境**：你贴的日志（端口 8481 / DB_USER ytl_crm_dev / YESS→41813 / rn<=1 字面量）与测试库（10.26.128.2，CC/CRM 账号，YESS→41668，绑定变量 rn<=:3=5）**不是同一个环境+代码版本**。请确认 8481 那个服务的部署位置与 DB 连接串，我们才能在同一个战场上定性。
2. **rn<=1 若真存在于你们环境**：那确实是把 noOfMsisdn 传丢了/写死了（noOfMsisdn=5 → rn 应为 5）。**测试库现网版本已实测传参正确**（V$SQL_BIND_CAPTURE `:3=5`），建议核对 8481 版本的 Dao 层传参代码。
3. **41813 的库存**：测试库 41813 无 BFM_ORG 行也无号码；若要验"41813 组织库存为空导致池补足"，请在 ytl_crm_dev 库执行：`SELECT COUNT(*) FROM ACC_NBR WHERE ORG_ID=41813 AND ACC_NBR_STATE='A' AND (IS_BINDING_FLAG IS NULL OR IS_BINDING_FLAG='N')`。
4. 128.6 的 bpcrmService.log/bpcrmSql.log 今天 10:51 后停写、queryMsisdnList 不经 bpcrm Dubbo 层（走 cvbsapi 直查），cvbsapi 日志 crm 用户不可读——建议给测试账号开 cvbsapi 日志读权限或恢复 Sql 日志写入。

## 八、环境清理（零残留声明）

- QUERY_BY_CHANNEL_ID 全程 = 'Y'（只做幂等 evictNode，未改值）。
- 本轮所有 probe 返回号码（26 个）T 状态已清零。
- 无划拨/无台账（本轮只做只读探测 + 请求触发）。
- **事故与修复**：清理脚本一次 T 释放未按号码清单过滤，误改了 org 41675 的 51 个 `0008500xxx` 存量 T→A；已按快照 + 三 schema 镜像对照全部恢复回 T（终态 CRM T=51 与误操作前一致）。教训已沉淀：**清理脚本必须按"本轮触碰过的号码清单"定点释放，禁止按状态全量捞**。

## 九、沉淀物

| 文件 | 内容 |
|---|---|
| `config_ocs.json` `ssh2` 段 | 10.26.128.6 crm/crm（enc:v1: 加密写入，往返验证 OK） |
| `_tools/ssh_live_tail.py` | 持久 tail 监听（bpcrm.log + Service/Sql），stop 文件可停 |
| `_tools/ssh_probe_128_6.py` … `ssh_r2_replay.py` | 两轮 SSH+DB 取证全链脚本（38 个，可复跑） |
| `_tools/ss26_n_matrix.json` | n=1/3/5/100 对照矩阵原始数据 |
| `_tools/ss18/ss19_vsql_delta.json` | 请求触发的 V$SQL 增量与全文 |
| kb/playbooks/log_forensics.md | 本次方法论沉淀（V$SQL_BIND_CAPTURE 三步法 + 环境指纹对照法） |
