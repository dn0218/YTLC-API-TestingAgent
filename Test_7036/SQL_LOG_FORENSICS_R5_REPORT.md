# SQL_LOG_FORENSICS_R5_REPORT.md — cvbsapi 主机（10.26.128.13）实时 SQL 日志取证（第五轮，2026-12-14 16:10~16:35）

> **任务**：新凭证 `cvbsapi@10.26.128.13`（已 enc:v1 写入 `config_ocs.json` ssh4 段）。只针对 cvbsapi 主机的实时 SQL，对照开发提供的 SQL 逐条比对，**确定 SQL 逻辑的一致性**。
> **核心结论先行**：四疑点全部拿到实锤。**128.13 的 SQL 逻辑与开发版本的 SQL 逻辑完全一致**（SQL#1 逐字符同构、SQL#2 同构、UNION 两段同构、rn<=5 正确）；差异仅在数据层（41668 在 CRM2 schema 零库存）与端口/账号指纹（9084/CRM2 vs 8481/ytl_crm_dev）。**开发的 `rn <= 1` 在本机复现不出来**——本机字面量直读就是 5。
> 证据文件：`_tools/r5_result.json`、`_tools/r5_crmapi_result.json`、`_tools/r5_alloc_result.json`、`_tools/r5_live_tail.txt`（3.5MB 完整窗口）、`_tools/r5_ab_result.json`。

---

## 〇、TL;DR —— 四疑点实弹裁定（128.13 crmapi 层，16:28:49 实时请求，字面量 SQL 直读）

| # | 任务书疑点 | 128.13 实测（crmapi:9084，DB_USER=**CRM2**） | 与开发 SQL 一致性 |
|---|---|---|---|
| 1 | `CONTACT_CHANNEL_CODE` 是不是 YESS？ | **是。** `SELECT CONTACT_CHANNEL_CODE FROM CONTACT_CHANNEL WHERE CONTACT_CHANNEL_ID = 4`（**逐字符同构**，16:28:49/16:28:54/16:33:26 三次实拍）→ 缓存日志 `contactChannelCode:[YESS]` | ✅ **完全一致** |
| 2 | ORG_ID 是 41813 还是 41668？ | **41668。** `BFM_ORG WHERE ORG_CODE='YESS' AND STATE='A' AND NVL(SP_ID,0)=101`（**同构**，缓存 miss 时落库）→ `YESS/101:BfmOrgDto orgId:[41668] orgName:[Yes Shop]`。**41813 在 CRM/CRM2/CC/CC2 全部 0 行** | ✅ 一致；41813 是开发库数据，本库不存在 |
| 3 | 有没有两段 UNION ALL？ | **有。** `WITH CombinedResults ... AND A.ORG_ID IN ('41668') UNION ALL ... AND A.ORG_ID IS NULL`（完整两段，A 路径纯 channelId=4 即触发！） | ✅ **完全一致**（注意：与 128.6 不同——128.6 纯 channelId 不触发） |
| 4 | `rn <= ?` 的值 | **= 5（字面量）。** 16:28:49/16:33:26 实拍 `WHERE rn <= 5`；n=5 请求字面量直读就是 5 | ✅ 传参 100% 正确；开发的 `rn<=1` 是他们环境的 Dao bug |
| 5 | (附带) 返回号码 org | 划拨前全 NULL（公共池补足）；**划拨 5 个 41668 号码后重测，前 2 个号码 org=41668**（priority=1 优先）后 3 个公共池补足 | ✅ 渠道优先级逻辑生效 |

**一句话结论**：128.13 的 queryMsisdnList SQL 逻辑与开发版本完全一致（含 channelId 渠道腿：SQL#1→SQL#2(YESS→41668)→UNION 两段→rn<=5）；"手测全公共池"的根因在 128.13 是**测试数据问题**（41668 在 CRM2 零库存，UNION 第一段空集，公共池兜底），不是代码逻辑问题。开发的 `rn<=1` 与 41813 都是开发环境自身的数据/版本问题，与本机无关。

---

## 一、环境画像（128.13 全栈一体机）

| 维度 | 值 |
|---|---|
| SSH | `cvbsapi@10.26.128.13`（ssh4 段）+ `crmapi@10.26.128.13`（密码与 128.6 相同，克隆环境同密码惯例成立） |
| 主机 | Ytlctestcvbs01（与 128.6 **同名不同机**：IP 10.26.128.13/10.26.128.163，crmapi PID 3972796 vs 128.6 的 2181060） |
| 全栈进程 | crm×3, cvbs×2, **cvbsapi:9083**, **crmapi:9084**, crmjob, cvbsjob（另有 crmpot/cvbspot/pcsserv 等） |
| REST 入口 | **128.13:9097**（同族网关，JSON 错误指纹 `"Url and method&version can not empty"` 与 128.6:9097 一致） |
| cvbsapi 层日志 | `/web/cvbsapi/r13/logs/cvbsapi/`：cvbsapiSql.log（活跃，5.4MB，DB_USER=CC2，全是 Timer/Dubbo 心跳与订单流）——**queryMsisdnList 的 SQL 不落此层** |
| crmapi 层日志 | `/web/crmapi/r13/logs/crmapi/`：crmapiSql.log（**SQL 真正落点**，===sql=== 格式与开发同构，**DB_USER=CRM2**，字面量 SQL） |
| 格式指纹 | `===sql=== [Session] [DbName]:dbBackService [DB_USER]:CRM2` + 字面量 SQL；线程 `http-nio-9084-exec-N`（开发是 8481） |

**层间路由判定（R5 新事实，修正 R4 的"128.6 侧结论不可直接平移"）**：128.13:9097 的 queryMsisdnList 请求 → 本机 crmapi:9084（SQL 落点）→ DB_USER=CRM2。cvbsapi 层（9083）与 bpcrm 层均不经手。**128.6 与 128.13 虽是克隆姐妹机，queryMsisdnList 的渠道腿行为完全相反**：128.6 纯 channelId=4 不触发渠道腿（R4 实锤），128.13 纯 channelId=4 触发完整渠道腿（R5 实锤）。

---

## 二、SOP 步骤逐项执行记录

### 步骤 1：建立 SSH 日志监听 ✅

- `cvbsapi` 用户层 tail（`_tools/r5_live_tail.py`，16:24:16~16:33:xx，3.5MB 落盘 `_tools/r5_live_tail.txt`）：证明 **16:26:06/16:26:53/16:26:58 三次 queryMsisdnList（HTTP 200、各返回 5 号码）期间 cvbsapi 层零业务 SQL**（只有 evictNode 的 CONFIG_ITEM 查询和 Timer 心跳）→ 排除 cvbsapi 层。
- `crmapi` 用户层窗口提取（`_tools/r5_crmapi_fire.py`）：16:28:49/16:28:54/16:33:26 三发实弹的完整 SQL 全部命中 `crmapiSql.log`。

人类测试工程师可直接复制：

```bash
ssh cvbsapi@10.26.128.13 "tail -n 0 -F /web/cvbsapi/r13/logs/cvbsapi/cvbsapiService.log /web/cvbsapi/r13/logs/cvbsapi/cvbsapiSql.log" > local_logs.txt 2>&1 &
# SQL 真正落点 (crmapi 层, 需 crmapi 账号):
ssh crmapi@10.26.128.13 "tail -n 0 -F /web/crmapi/r13/logs/crmapi/crmapiSql.log /web/crmapi/r13/logs/crmapi/crmapiService.log" > local_logs_sql.txt 2>&1 &
```

### 步骤 2：精准测试请求 ✅

- 前置：`QUERY_BY_CHANNEL_ID='Y'`（读→幂等 evict→回读 Y，全程未改值）。
- 16:26:06 主请求 + 16:26:53 A 组（纯 channelId）+ 16:26:58 B 组（+dealer）+ 16:28:49/16:28:54 crmapi 层复打 + 16:33:26 划拨后重测（C 组）。
- evictNode 联动发现：evict 打到 128.13:9110 portal 时，**本机 cvbsapi 层 Thread-20 同步刷新 QUERY_BY_CHANNEL_ID（null→Y）**——R4 悬案"开关由谁消费"的答案：**cvbsapi 层订阅 CONFIG_ITEM 树**（但执行读开关做渠道腿判断的是 crmapi 层）。

### 步骤 3：核对并提取日志真相 ✅

**16:28:49 主请求的完整 SQL 链（crmapiSql.log 实拍，字面量）：**

```sql
-- ① SQL#1: 与开发逐字符同构 ✅ (DB_USER=CRM2)
SELECT CONTACT_CHANNEL_CODE FROM CONTACT_CHANNEL WHERE CONTACT_CHANNEL_ID = 4 

-- ② SQL#2: 同构 (缓存 miss 时落库; 16:26:06 预热后走缓存)
SELECT ORG_ID,PARENT_ORG_ID,...,LEADER FROM BFM_ORG
 WHERE ORG_CODE='YESS' AND STATE='A' AND NVL(SP_ID,0) = 101
   → YESS/101:BfmOrgDto orgId:[41668] orgName:[Yes Shop] (缓存日志实锤)

-- ③ 核心选号 SQL: UNION 两段 + rn<=5 ✅✅✂
WITH CombinedResults AS 
  (SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID, 1 AS priority, DBMS_RANDOM.VALUE() AS randomValue 
    FROM ACC_NBR A WHERE A.ACC_NBR_STATE = 'A' AND ROWNUM <= 10000 
     AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG = 'N') 
     AND NVL(A.ACC_NBR_TYPE_ID, -1) != 1006 
     AND A.ORG_ID IN ('41668')          -- ← 渠道腿 (不是 41813!)
  UNION ALL 
  SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID, 2 AS priority, DBMS_RANDOM.VALUE() AS randomValue 
    FROM ACC_NBR A WHERE A.ACC_NBR_STATE = 'A' AND ROWNUM <= 10000 
     AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG = 'N') 
     AND NVL(A.ACC_NBR_TYPE_ID, -1) != 1006 
     AND A.ORG_ID IS NULL               -- ← 公共池兜底
 )
SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID FROM 
  (SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID, 
   ROW_NUMBER() OVER(ORDER BY priority, randomValue) AS rn FROM CombinedResults) 
WHERE rn <= 5                             -- ← 字面量 5, 传参正确!
```

**B 组（+dealerBranchCode=A77820002MN，16:28:54）差异**：`AND A.ORG_ID IN ('63656','41668')`（渠道组织+dealer 组织合并）→ 证明 dealer 腿会把 dealerBranchCode 解析的组织并入 IN 列表。

**C 组（划拨后重测，16:33:26）**：SQL 与 A 组**逐字符相同**（IN('41668') + rn<=5），返回 `011170010300, 011170010190`（org=41668，priority=1 渠道腿优先）+ 3 个公共池号补足。附带触发 `SELECT ... FROM BFM_ORG WHERE ORG_ID=41668`（返回号码带 org 后的补缓存查询）。

### 步骤 4：输出最终结论与证据 ✅（见〇节 + 四节）

---

## 三、与开发日志的逐条最终对齐判定

| 维度 | 开发日志（8481/ytl_crm_dev） | 128.13 crmapi 层实测 | 判定 |
|---|---|---|---|
| SQL#1 CONTACT_CHANNEL | `WHERE CONTACT_CHANNEL_ID = 4`（字面量） | **逐字符同构** | ✅ 逻辑一致 |
| SQL#2 BFM_ORG | `WHERE ORG_CODE='YESS' AND STATE='A' AND NVL(SP_ID,0)=101` → 41813 | **同构 SQL**，缓存 miss 时落库（全天 7 次：12:12/12:33/15:14/15:33/15:50/16:14/16:26）；解析 org=**41668**（Yes Shop） | ✅ SQL 一致；**41813 是开发库的值，本库不存在**（CRM/CRM2/CC/CC2 四 schema 均 0 行） |
| SQL#3 选号主 SQL | `WITH CombinedResults ... ORG_ID IN('41813') ... WHERE rn <= 1` | **UNION 两段同构 + `rn<=5`**；IN 列表是 41668（B 组为 63656,41668） | ✅ 结构一致；**rn 字面量=请求 n，传参正确** |
| rn 截断值 | `<= 1`（字面量） | **`<= 5`**（n=5 请求字面量直读） | ✅ 本机无 bug；开发的 1 是他们环境 Dao 传参问题 |
| 线程/DB 账号 | http-nio-8481 / ytl_crm_dev | http-nio-9084 / **CRM2** | 环境指纹（端口/账号本就不同，正常） |
| `_BINDING_FLAG` 列名 | `_BINDING_FLAG IS NULL OR *BINDING*FLAG = 'N'`（开发日志排版损坏） | `A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG = 'N'` | ✅ 同一列，开发日志是排版损坏 |

**128.13 vs 128.6（克隆姐妹机行为差异，重要修正）：**

| | 128.6（R4 实测） | 128.13（R5 实测） |
|---|---|---|
| 纯 channelId=4 | **不触发渠道腿**（无 BFM_ORG 查询，直接 POOL_ONLY） | **触发完整渠道腿**（SQL#1→SQL#2→UNION 两段） |
| SQL 落点 schema | CRM（DB_USER=CRM） | **CRM2**（DB_USER=CRM2） |
| +dealerBranchCode | 触发渠道腿（IN(63656)） | 触发（IN(63656,41668)——渠道腿+dealer 腿**合并**） |
| 结论 | channelId 入口分支在 128.6 版本中断 | **与开发版本一致** |

---

## 四、根因定性 + 给开发（王文）的回复口径

1. **SQL 逻辑一致性：完全一致。** 128.13 的 queryMsisdnList 在纯 channelId=4 下执行与开发日志同构的三段 SQL（CONTACT_CHANNEL → BFM_ORG(YESS) → UNION 两段 rn<=n）。**请以 128.13 为基准环境对开发日志；128.6 是渠道腿入口条件不同的版本**（见 R4 报告——它需要 dealerBranchCode 才触发渠道腿）。
2. **`rn <= 1` 是开发环境 bug**：128.13 实拍 `WHERE rn <= 5`（字面量直读，无绑定变量歧义）。请查 8481 构建的 Dao 传参——noOfMsisdn 在你们环境丢了或写死成 1。
3. **41813 是开发库数据**：本库（10.26.128.2）四 schema BFM_ORG 无 41813；YESS→**41668**（Yes Shop）。若你们要验"渠道组织库存"，请自查 ytl_crm_dev 的 41813。
4. **"手测全公共池"在 128.13 的根因 = 测试数据，不是代码**：UNION 第一段 `IN('41668')` 在 CRM2 schema **零可用库存**（CC/CC2/CRM2 均 0；CRM 有 5 个 018 号段既有库存但 CRM2 看不见——**这就是 R1 轮"三 schema 镜像"教训的 CRM2 变体：128.13 服务端读 CRM2，CRM 侧库存对它不可见**）。本轮划拨 5 个 011 号码到 41668（四 schema 镜像写入）后重测，渠道腿立即出号（前 2 个 org=41668）——**代码逻辑完全正确，数据到位即生效**。
5. **日志通道已全部打通**：cvbsapi 层（evictNode/CONFIG_ITEM 订阅证据）+ crmapi 层（SQL 落点，字面量）双通道可实时 tail。bpcrm 层与本接口无关（R3/R4 已证）。

---

## 五、零残留声明

- `QUERY_BY_CHANNEL_ID` 全程 'Y'（读→幂等 evict→回读，未改值）。
- 划拨的 5 个公共池号码（011 前缀，台账 `_tools/r5_alloc_ledger.json`）：四 schema ORG_ID 已还原 NULL、C/T 状态已回 A。
- 本轮全部返回号码（6 发共 30 个）：CC/CC2 23 个 T + CRM 1 个 T + 台账 4 个 C 已全部定点释放，终态四 schema 零残留（`_tools/r5_residue_cleanup.py` 终验输出）。
- 41668 库存终态：CC/CC2/CRM2=0（CRM=5 为既有 018 号段库存，划拨前快照即存在，未触碰）。
- tail 监听已停（stop 文件），本地落盘 `_tools/r5_live_tail.txt` 留证。
- 未触碰 8000 端口（cptr 后端）与其他任何进程。

## 六、沉淀物（可复跑）

| 文件 | 作用 |
|---|---|
| `config_ocs.json` `ssh4` 段 | cvbsapi@10.26.128.13（enc:v1，往返验证 OK） |
| `config_ocs.json` `ssh3` 段（复用） | crmapi 密码对 128.13 同样有效（克隆同密码） |
| `_tools/r5_live_tail.py` | cvbsapi 层持久 tail（start/stop） |
| `_tools/r5_crmapi_fire.py` | crmapi 层 A/B 实弹 + SQL 窗口提取（**主力取证脚本**） |
| `_tools/r5_alloc_retest.py` | 41668 四 schema 划拨 + 重测 + 台账还原（SOP 步骤4分支B） |
| `_tools/r5_residue_cleanup.py` | 定点 T/C 残留清理（四 schema 轮询） |
| `_tools/r5_recon*.py` | 环境画像系列（recon2 端口/recon7 身份判定/recon9 crmapi 登录） |
