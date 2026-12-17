# SQL_LOG_FORENSICS_R3_REPORT.md — 128.6 实时日志 + V$SQL 实弹取证（第三轮，2026-12-14 14:50~14:56）

> 任务：只针对 CRM 主机（10.26.128.6）实时抓取服务器端 SQL，与开发提供的 SQL 逐条对照，确定 SQL 逻辑一致性。
> 通道：SSH paramiko（crm@10.26.128.6）实时 `tail -F` bpcrm 三日志 + DB 端 V$SQL/V$SQL_BIND_CAPTURE 实时快照 + 同步实时请求（128.6:9097 queryMsisdnList）。
> 前置：QUERY_BY_CHANNEL_ID='Y'（14:52:18 evictNode 幂等刷新，回读 Y）。
> 证据文件：`_tools/r3_baseline.json`、`_tools/r3_result.json`、`_tools/r3_extract.out`、`_tools/r3_supplement.out`、`_tools/r3_sqlrot.out`、`_tools/bpcrm_live_tail.txt`。

---

## 〇、TL;DR —— 四个疑点的实弹裁定（128.6 本机，今天 14:53:17~18）

| # | 任务书疑点 | 128.6 实测结果 | 与开发 SQL 的一致性 |
|---|---|---|---|
| 1 | CONTACT_CHANNEL_CODE 是不是 YESS？ | **是。`5b4xskwyufa8d` 本轮实时执行 +1（14:53:18），绑定捕获 `:1='4'`；静态查询 channelId=4 → 'YESS'**（YESSHOP, type 3, spId 101） | ✅ 一致（开发日志 SQL#1 语义完全相同，本库为绑定变量版） |
| 2 | ORG_ID 是 41813 还是 41668？ | **本轮请求窗口 BFM_ORG 查询（`d9yjrgqw1hugn`）执行数零增量 —— 128.6 的渠道选号链路根本没有执行 BFM_ORG 映射查询！** 该 SQL 的绑定捕获仍是上午 12:33:57 的 `:1='YESS', :2='101'`（TRUNK 腿触发）。静态重放 → **41668**；41813 三 schema 0 行 | ⚠️ **分歧点不在"映射值"，在于本机链路压根不查映射** |
| 3 | 是否有两段 UNION ALL？ | **否 —— 本轮只触发 `16gtg8h6s5wm1`（POOL_ONLY，无 ORG 段、无 UNION）**，`cvrrfm5tcx4b8`（UNION 版，`IN ('41668')`+`ORG_ID IS NULL`）零增量、LAST_ACTIVE 仍停在 12:36:12 | ❌ 不一致：本机没有拼 UNION |
| 4 | `rn <= ?` 的值 | **POOL_ONLY 尾部是 `ROWNUM <= :1`，本轮实时绑定捕获 `:1='5'`（14:53:18，V$SQL_BIND_CAPTURE 铁证）——传参正确，无写死**。请求 noOfMsisdn=5 → 返回 5 条公共池号码（org 全 NULL） | ✅ 参数链正确（但形态是 ROWNUM 循环取号，非 rn 包裹） |

**一句话结论：128.6 的渠道选号代码路径（channelId→YESS→BFM_ORG→UNION 两段）今天没有被执行；同参数下走的是纯公共池 SQL。noOfMsisdn=5 的传参本身完全正确（绑定变量 `:1='5'`）。开发日志里的 `IN('41813')`+`rn<=1` 形态在本库、本机从未出现过（字面量形态 V$SQL 7370 游标 0 命中，历史轮转 Sql.log 也无 CombinedResults）。**

---

## 一、实弹时间线（全部今天实时抓取）

```
14:50:17  tail -F bpcrm.log bpcrmService.log bpcrmSql.log 启动（paramiko 长连，落盘 _tools/bpcrm_live_tail.txt）
14:52:18  预检: QUERY_BY_CHANNEL_ID='Y'（读），evictNode 幂等刷新（200），回读 'Y'
          静态: CONTACT_CHANNEL 4→YESS; BFM_ORG YESS/101→41668 'Yes Shop'; 41813 无行
          库存: CRM.ACC_NBR org=41668 A+未绑定=5; org=41813=0; 公共池充足
          V$SQL 基线: 16gtg8h6s5wm1=103, cvrrfm5tcx4b8=18, 1m0f0qtpsz7xm=69,
                      5b4xskwyufa8d=307, d9yjrgqw1hugn=28
14:53:17  实时触发: GET http://10.26.128.6:9097/api/transferRest/queryMsisdnList
          params: {requestId:R31797231197534001, noOfMsisdn:"5", commonPoolFlag:"Y", channelId:"4"}
14:53:18  HTTP 200 resultCode=0, 返回 5 条:
          011306461190 / 011302612860 / 011570420460 / 011305863460 / 011572664590
          —— 三 schema 反查: ORG_ID 全部 NULL（纯公共池号码）
14:53:19  V$SQL 增量结算: 16gtg8h6s5wm1 +1; 其余 4 个关键 SQL_ID 全部 0 增量
14:56:xx  定点 T 释放: 5 个号码三 schema 均为 A/N（无需释放，0 行变更）
```

## 二、请求窗口的服务端全量 SQL trace（V$SQL LAST_ACTIVE 14:53:17~18，CRM schema 的业务 SQL）

API 网关（APIG schema）鉴权/路由链约 20 条（略）之后，业务侧完整链条只有 **5 条**：

| 序 | SQL_ID | 语句 | 绑定变量（本轮捕获） | 说明 |
|---|---|---|---|---|
| 1 | `5b4xskwyufa8d` | `SELECT CONTACT_CHANNEL_ID,CHANNEL_TYPE,CONTACT_CHANNEL_NAME,CONTACT_CHANNEL_CODE,COMMENTS,SP_ID FROM CONTACT_CHANNEL WHERE CONTACT_CHANNEL_ID=:1` | **`:1='4'` @14:53:18** | = 开发 SQL#1（绑定变量版）→ YESS |
| 2 | `4vpfx5p2nz47n` | `SELECT ... FROM ACC_NBR_CLASS WHERE ACC_NBR_CLASS_ID=:1` | **`:1='6'` @14:53:18** | ACC_NBR_CLASS 6 = NORMAL（class 校验） |
| 3 | `16gtg8h6s5wm1` | `SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID FROM ( SELECT ... FROM ACC_NBR A WHERE A.ACC_NBR_STATE='A' AND ROWNUM<=10000 AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG='N') ORDER BY DBMS_RANDOM.VALUE() ) WHERE ROWNUM <= :1` | **`:1='5'` @14:53:18** | **选号 SQL：纯公共池形态，无 ORG_ID 条件、无 UNION** |
| 4 | `20mw9uxha6kpg` | `SELECT ORG_ID, ACC_NBR_STATE FROM CRM.ACC_NBR WHERE ACC_NBR=:1` | `:1='011306461190'`（我方反查语句） | 测试方取证 SQL，非服务端 |
| 5 | — | **无 BFM_ORG 查询、无 CombinedResults、无任何 ORG_ID IN (...) 选号形态** | — | **渠道映射链在本机未执行** |

## 三、两条选号 SQL 的全文实拍（V$SQL SQL_FULLTEXT，DBMS_LOB 提取）

### 3.1 128.6 本轮实际执行的（POOL_ONLY，exec 103→104，last 14:53:18）

```sql
SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID FROM (
  SELECT ACC_NBR,
         ACC_NBR_CLASS_ID,
         ORG_ID
    FROM ACC_NBR A
   WHERE A.ACC_NBR_STATE = 'A' AND ROWNUM <= 10000
     AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG = 'N')
   --（无 ORG_ID 条件）
   ORDER BY DBMS_RANDOM.VALUE() ) WHERE ROWNUM <= :1
```
**绑定捕获：`:1 = '5'`（14:53:18）** —— 与请求 noOfMsisdn=5 一一对应。服务端按循环逐条取号（每轮 1 条），最终正确返回 5 条。

### 3.2 TRUNK(128.14) 渠道腿版本（对照物，`cvrrfm5tcx4b8`，本日 12:36:12 最后活跃，本轮零增量）

```sql
WITH CombinedResults AS
  (SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID,
          1 AS priority, DBMS_RANDOM.VALUE() AS randomValue
     FROM ACC_NBR A
    WHERE A.ACC_NBR_STATE='A' AND ROWNUM <= 10000
      AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG='N')
      AND NVL(A.ACC_NBR_TYPE_ID,-1) != :1
      AND A.ORG_ID IN ('41668')            -- ← 渠道组织腿（TRUNK 才拼）
  UNION ALL
   SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID,
          2 AS priority, DBMS_RANDOM.VALUE() AS randomValue
     FROM ACC_NBR A
    WHERE A.ACC_NBR_STATE='A' AND ROWNUM <= 10000
      AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG='N')
      AND NVL(A.ACC_NBR_TYPE_ID,-1) != :2
      AND A.ORG_ID IS NULL                  -- ← 公共池补足腿
 )
 SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID
  FROM (SELECT ..., ROW_NUMBER() OVER(ORDER BY priority, randomValue) AS rn
          FROM CombinedResults)
 WHERE rn <= :3                             -- ← 绑定变量, 12:33:57 捕获 :3='5'
```

## 四、与开发日志的逐条对齐判定（SQL 逻辑一致性）

| 维度 | 开发日志（8481） | 128.6 实测（今天实弹） | 判定 |
|---|---|---|---|
| SQL#1 CONTACT_CHANNEL 查询 | `WHERE CONTACT_CHANNEL_ID = 4`（字面量）→ YESS | `5b4xskwyufa8d` `:1='4'` → YESS | **逻辑一致**（仅字面量 vs 绑定变量的写法差异） |
| SQL#2 BFM_ORG 映射查询 | `ORG_CODE='YESS'...NVL(SP_ID,0)=101` → 41813 | **本轮零执行**（渠道链未触发）；同构 SQL 绑定 `:1='YESS',:2='101'` → 本库 41668 | **本机未走到该步**；映射值分歧（41813 属开发库数据） |
| SQL#3 选号形态 | `WITH CombinedResults ... ORG_ID IN ('41813') ... WHERE rn <= 1;` | **无 WITH/UNION，纯池 `ROWNUM <= :1='5'`** | **形态不一致：本机没有渠道腿代码路径** |
| rn/ROWNUM 截断值 | `<= 1`（字面量，嫌疑 bug） | **`:1='5'`（绑定变量，正确传参）** | **本机传参正确；`<=1` 写死形态在本机/本库不存在** |
| 线程/DB 账号 | `http-nio-8481-exec-4` / `ytl_crm_dev` | `DubboServerHandler-10.26.128.6:20824` / `CRM`（bpcrmSql.log 历史实证） | 不同环境指纹 |

**SQL 逻辑一致性结论：`CONTACT_CHANNEL` 查询逻辑一致；选号主 SQL 不一致 —— 开发环境的版本带渠道组织腿（UNION 两段），而 128.6 测试机当前部署版本在 channelId=4 + config=Y 的条件下仍走纯公共池 SQL（连 BFM_ORG 映射查询都不执行）。这不是"随机导致全是公共池号码"，而是该机渠道分支没有生效。** 对照证据：TRUNK(128.14) 同参数会触发 UNION 版（`IN ('41668')`, `:3='5'`），说明渠道腿代码存在于测试环境集群中的 TRUNK 构建，128.6 的构建与其不一致。

## 五、为什么 bpcrmSql.log 没有记录本轮 SQL（SOP 步骤 1-3 的偏差说明）

1. `bpcrmService.log`/`bpcrmSql.log` 今天 **10:51:32 后停写**（stat 实证：mtime=10:51:32，bpcrm.log 仍在写但只有心跳/MQ/Redis 维护行）。实时 tail 窗口（14:53:17~18，+227KB）内 **0 次** queryMsisdn/ACC_NBR/CombinedResults/9097/transferRest 字样。
2. 9097 transferRest 由 **cvbsapi（Tomcat）** 承载（ps 实证：`cvbsapi ... -DZSMART_HOME=/web/cvbsapi/r13`），其日志目录 `/web/cvbsapi/` 对 crm 用户 **Permission denied**；queryMsisdnList 的 SQL 由 cvbsapi 直连 DB 完成，不落 bpcrm 日志（上一轮 12:14-12:33 已实证 bpcrm.log 全文 0 次业务调用）。
3. 因此本轮的"服务器端 SQL 日志"用 **V$SQL + V$SQL_BIND_CAPTURE**（DB 端实时执行记录，比应用日志更硬：执行计数增量证明"真的跑了"，绑定值直接回答 `?` 是几）。四问全部拿到实弹答案。
4. bpcrmSql.log 的**格式与开发日志同构**（`===sql=== / [DbName]:dbBackService / [DB_USER]`），但本机历史内容 `DB_USER=CRM`、线程 `DubboServerHandler-...:20824`——再次印证开发日志（8481/ytl_crm_dev）出自另一环境。历史轮转（12-03~12-14）中 **CombinedResults 0 次出现**，`ORG_ID IN` 只在号码管理查询（`IN (1)`、分页 `ROWNO<=20`）中出现——即：**bpcrm 核心层今天根本没被渠道选号调用过**。

## 六、给开发（王文）的回复口径

1. **128.6 实弹证据（今天 14:53:17）**：channelId=4/noOfMsisdn=5/commonPoolFlag=Y、QUERY_BY_CHANNEL_ID=Y（已 evict 刷新）→ 服务端执行 `CONTACT_CHANNEL(:1=4)` → `ACC_NBR_CLASS(:1=6)` → **纯公共池选号 `ROWNUM<=:1`，绑定 `:1='5'`**，返回 5 条 ORG_ID=NULL 号码。**渠道映射查询（BFM_ORG）与 UNION 拼接代码路径未执行**。
2. **noOfMsisdn 传参无 bug**：本机绑定变量实测=5；TRUNK 腿 `rn<=:3` 实测也是 5。你们日志里的 `rn <= 1` 字面量形态在测试库/128.6 从未执行过（V$SQL 全库 0 命中 + 历史日志 0 命中）——若你们环境真是 1，请查 8481 那个构建的 Dao 传参。
3. **41813**：本库 BFM_ORG/ACC_NBR 均无 41813；YESS 在本库映射=41668（有 5 个 A 状态库存）。若要验"组织无库存→池补足"，请在 ytl_crm_dev 库自查 41813 库存。
4. **请核对 128.6 的部署版本**：官方 TRUNK（128.14）同参数会拼 UNION（`IN('41668')`+`rn<=:3=5`），128.6 不会——两台部署的代码版本不一致，渠道腿代码只在 TRUNK 构建上生效。王文手测 128.6 看到"全是公共池"不是随机，是版本差异。
5. 日志配合诉求：bpcrmSql/Service.log 已停写、cvbsapi 日志 crm 用户不可读——要拿到应用层 SQL 日志，需恢复 Sql 日志写入或开 cvbsapi 读权限；在此之前 DB 端 V$SQL 取证法可随时复跑（脚本已沉淀）。

## 七、零残留声明

- QUERY_BY_CHANNEL_ID 全程 'Y'（读→幂等 evict→回读，值未变）。
- 本轮返回的 5 个号码三 schema 状态 A/N（无 T 残留，0 行释放）；未做任何库存写入。
- tail 监听已停止（stop 文件机制），本地落盘保留取证副本。

## 八、沉淀物（可复跑）

| 文件 | 作用 |
|---|---|
| `_tools/ssh_recon_r3.py` / `ssh_find9097logs_r3.py` / `ssh_cvbsapi_r3.py` / `ssh_logwindow_r3.py` | 环境侦察四件套（日志写入状态/9097 归属/权限地图/窗口定位） |
| `_tools/r3_precheck.py` | 配置项+映射+库存+V$SQL 基线快照 |
| `_tools/r3_fire.py` | 实时触发 + 增量结算 + 绑定捕获（四问主证据） |
| `_tools/r3_extract.py` | 窗口全量 SQL trace + tail 切片 + 号码定点恢复 |
| `_tools/r3_supplement.py` / `r3_sqlrot_extract.py` | 历史轮转佐证 + ACC_NBR_CLASS 语义 |
| `_tools/ssh_live_tail.py`（既有） | 持久 tail 监听（本轮复用） |

### 人类测试工程师可复制的实时监听命令（SOP 步骤 1 原样可用）

```bash
# 在本机（可直连 128.6）执行；后台持续监听两个日志
ssh crm@10.26.128.6 "tail -n 0 -F /web/crm/r13/logs/bpcrm/bpcrmService.log /web/crm/r13/logs/bpcrm/bpcrmSql.log" > local_logs.txt 2>&1 &

# 触发测试请求（另一终端，token 用环境变量）
curl -G "http://10.26.128.6:9097/api/transferRest/queryMsisdnList" \
  --data-urlencode "requestId=QM$(date +%s%3N)" \
  --data-urlencode "noOfMsisdn=5" \
  --data-urlencode "commonPoolFlag=Y" \
  --data-urlencode "channelId=4" \
  -H "Authorization: $YTLC_TOKEN"

# 请求返回后提取最新 SQL（DB 端，比文件日志更硬；用 sqlplus CC 账号）
sqlplus cc@10.26.128.2:11521/cc <<'EOF'
SELECT SQL_ID, EXECUTIONS, TO_CHAR(LAST_ACTIVE_TIME,'HH24:MI:SS') T,
       SUBSTR(SQL_TEXT,1,120) TXT
FROM V$SQL
WHERE LAST_ACTIVE_TIME >= SYSDATE - 5/1440
  AND PARSING_SCHEMA_NAME IN ('CRM','CRM2')
ORDER BY LAST_ACTIVE_TIME;
SELECT B.SQL_ID, B.POSITION, B.VALUE_STRING,
       TO_CHAR(B.LAST_CAPTURED,'HH24:MI:SS') CAP
FROM V$SQL_BIND_CAPTURE B
WHERE B.LAST_CAPTURED >= SYSDATE - 5/1440
ORDER BY B.SQL_ID, B.POSITION;
EOF
```
> 注意（本轮实证的坑）：bpcrmSql.log 停写 + cvbsapi 日志无权限时，文件 tail 会是空的——**必须**配 DB 端 V$SQL 查询才能拿到实时 SQL。
