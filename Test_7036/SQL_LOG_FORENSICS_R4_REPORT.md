# SQL_LOG_FORENSICS_R4_REPORT.md — crmapi 层实时 SQL 日志取证（第四轮，2026-12-14 15:20~15:45）

> 任务：只针对 crmapi 主机（10.26.128.6）实时抓取服务器端 SQL，与开发提供的 SQL 逐条对照，确定 SQL 逻辑一致性。
> 新通道：`crmapi@10.26.128.6`（新凭证已写入 `config_ocs.json` ssh3 段）→ **`/web/crmapi/r13/logs/crmapi/crmapiSql.log` + `crmapiService.log`**。
> 本轮突破：crmapiSql.log **仍在活跃写入**（R3 轮的 bpcrm 层日志 10:51 已停写），且格式**与开发日志完全同构**（`===sql===` / `[DbName]:dbBackService` / `[DB_USER]`），**SQL 打印的是绑定变量代入后的字面量** —— 四疑点无需 DB 端绑定捕获即可直接对齐。
> 证据文件：`_tools/r4_result.json`、`_tools/r4_ab_result.json`、`_tools/crmapi_live_tail.txt`、`_tools/r4_*.py`。

---

## 〇、TL;DR —— 四疑点实弹裁定（128.6 crmapi 层，15:28:50 实时请求）

| # | 任务书疑点 | 128.6 crmapi 层实测 | 与开发 SQL 一致性 |
|---|---|---|---|
| 1 | `CONTACT_CHANNEL_CODE` 是不是 YESS？ | **是。** `SELECT ... FROM CONTACT_CHANNEL WHERE CONTACT_CHANNEL_ID=4`（**字面量，与开发 SQL#1 逐字符同构**）→ 缓存日志实证 `contactChannelId:[4] channelType:[3] contactChannelName:[YESSHOP] spId:[101]` | ✅ **完全一致** |
| 2 | ORG_ID 是 41813 还是 41668？ | **该查询根本没执行。** 纯 channelId=4 请求链中**无任何 `BFM_ORG WHERE ORG_CODE='YESS'` 查询**（今天 crmapiSql.log 全文仅 2 次 ORG_CODE 查询：都是 `A77820002MN`，由 dealer 参数触发）。YESS→41668 只在 TRUNK(128.14) 出现；41813 在本库不存在 | ❌ **代码路径分歧：本机 channelId 路径不查映射** |
| 3 | 有没有两段 UNION ALL？ | **没有（纯 channelId 时）。** 实拍 `SELECT ... FROM (SELECT ... FROM ACC_NBR WHERE ACC_NBR_STATE='A' AND ROWNUM<=10000 AND (IS_BINDING_FLAG IS NULL OR ='N') ORDER BY DBMS_RANDOM.VALUE()) WHERE ROWNUM <= 5` —— 无 WITH、无 UNION、无 ORG_ID 条件 | ❌ 不一致（本机纯 channelId 走 POOL_ONLY） |
| 4 | `rn <= ?` / `ROWNUM <= ?` 的值 | **= 5（字面量，直接可读）**。n 矩阵同窗实证：n=1→`ROWNUM<=1`、n=3→`rn<=3`、n=5→`ROWNUM<=5`、n=100→`ROWNUM<=100`。**传参逻辑 100% 正确，无写死** | ✅ 传参一致（但 SQL 形态不同） |

**一句话结论：开发日志的 `rn <= 1` 若真出现，是开发环境（8481/ytl_crm_dev）的 Dao 传参 bug；128.6 测试机的 crmapi 层传参完全正确（n=5 → 字面量 5）。128.6 上"手测全是公共池号码"不是随机、也不是库存问题——是 `channelId=4`（不带 dealerBranchCode）的请求在本机代码路径上根本不触发 BFM_ORG 渠道映射查询，直接走纯公共池 SQL。渠道腿 UNION 代码在本机存在且正确（加 dealerBranchCode 即触发，`rn<=5` 字面量、返回 5/5 全部 org 号码），但入口条件与开发预期不一致。**

---

## 一、环境画像（crmapi 层首次可达）

| 维度 | 值 |
|---|---|
| SSH | `crmapi@10.26.128.6`（新凭证 enc:v1 写入 ssh3 段，往返验证 OK） |
| 进程 | PID 2181060，`/web/crmapi/r13/webserver`（Tomcat，`-DZSMART_HOME` 同族），up since 11-12 |
| 端口 | Connector **9084**（另有 8080/8443/8009；本机另有 9097 cvbsapi、9110）—— 开发日志 `http-nio-8481` 是开发机的 Connector，**端口本就不同，属正常环境差异** |
| 日志目录 | `/web/crmapi/r13/logs/crmapi/`（crmapi:web 750，crmapi 用户可读） |
| 写入状态 | **crmapiSql.log 活跃写入中**（mtime=15:22/15:43，1.68MB，2744 块/天）；crmapiService.log 10:27 后停写（仅剩 AdapterCallService 尾巴）；crmapi.log（主日志，DEBUG 级）活跃 |
| 格式指纹 | `===sql=== [Session] [DbName]:dbBackService [DB_USER]:CRM` + **字面量 SQL** —— 与开发日志**同构**（差异仅线程名 `http-nio-9084-exec-N` vs `http-nio-8481-exec-4`、DB_USER `CRM` vs `ytl_crm_dev`） |
| 心跳噪音 | Thread-16 每 3 分钟 BFM_USER 解锁扫描（Sql.log 主体）；业务块带 `http-nio-9084-exec-N` 线程名，极易过滤 |

---

## 二、SOP 步骤逐项执行记录

### 步骤 1：建立 SSH 日志监听 ✅（且本次真正可用）

- 脚手架：`_tools/crmapi_live_tail.py`（paramiko 长连 `tail -n 0 -F` crmapiService.log + crmapiSql.log，stop 文件终止，落盘 `_tools/crmapi_live_tail.txt`）。
- **冒烟验收（15:43:14）**：监听状态下打 `noOfMsisdn=3 + dealerBranchCode` 请求，tail 实时捕获到 `CONTACT_CHANNEL_ID=4` → **UNION 两段（ORG_ID=63656 + ORG_ID IS NULL）→ `WHERE rn <= 3`** 全链 SQL。R3 轮"tail 空窗"的根因已消除——**R3 盯错了日志层**（bpcrm 层停写且不经手），**crmapi 层才是 queryMsisdnList 的 SQL 落点**。

人类测试工程师可直接复制：

```bash
ssh crmapi@10.26.128.6 "tail -n 0 -F /web/crmapi/r13/logs/crmapi/crmapiService.log /web/crmapi/r13/logs/crmapi/crmapiSql.log" > local_logs.txt 2>&1 &
```

### 步骤 2：精准测试请求 ✅

- 前置：`QUERY_BY_CHANNEL_ID='Y'`（读→幂等 evictNode→回读 Y，全程未改值）。
- 15:28:50 主请求：`{commonPoolFlag:"Y", channelId:"4", noOfMsisdn:"5"}` → HTTP 200，返回 5 条（org 全 NULL）。
- 15:33 A/B 对照：A=纯 channelId；B=channelId+dealerBranchCode=A77820002MN。
- 15:43 tail 冒烟：n=3 + dealer。

### 步骤 3：日志真相提取 ✅（crmapiSql.log 新增窗口直接可读）

**15:28:50 主请求的完整 SQL 链（实拍，字面量）：**

```sql
-- ① SQL#1 对照: 与开发逐字符同构 ✅
SELECT CONTACT_CHANNEL_ID,CHANNEL_TYPE,CONTACT_CHANNEL_NAME,
       CONTACT_CHANNEL_CODE, COMMENTS,SP_ID
FROM CONTACT_CHANNEL WHERE CONTACT_CHANNEL_ID=4

-- ② 选号主 SQL: POOL_ONLY (无 BFM_ORG! 无 UNION!)
SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID FROM (
  SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID
    FROM ACC_NBR A
   WHERE A.ACC_NBR_STATE='A' AND ROWNUM <= 10000
     AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG='N')
     AND A.ORG_ID = 63656            -- ← B 路径才有; A 路径此行区域为空
  UNION ALL                            -- ← B 路径才有
  SELECT ... AND A.ORG_ID IS NULL      -- ← B 路径才有
  )  -- A 路径实际形态: 直接 ORDER BY DBMS_RANDOM.VALUE() ) WHERE ROWNUM <= 5
WHERE rn <= 5                          -- ← B 路径尾; A 路径尾: WHERE ROWNUM <= 5

-- ③ 类别校验
SELECT ... FROM ACC_NBR_CLASS WHERE ACC_NBR_CLASS_ID=6
```

**A/B 对照矩阵（15:33，同参数仅差 dealerBranchCode）：**

| | A（channelId=4） | B（+dealerBranchCode=A77820002MN） |
|---|---|---|
| BFM_ORG 映射查询 | **不执行** | `WHERE ORG_CODE='A77820002MN' AND STATE='A' AND NVL(SP_ID,0)=101`（=开发 SQL#2 同构！） |
| BFM_ORG_CHANNEL | 不执行 | `WHERE ORG_ID=63656 AND CHANNEL_ID='4'` |
| 选号 SQL | POOL_ONLY `ROWNUM<=5` | **UNION 两段 + `rn<=5`（=开发 SQL#3 同构！）** |
| 返回号码 org | NULL×5（1个 66473） | **63656×5 全命中** |

### 步骤 4：结论与对比 ✅（见〇节 + 四节）

---

## 三、根因定性：channelId 在 A 路径"失踪"的证据链

crmapi.log（主日志 DEBUG 级）的请求窗口逐行比对：

**A 路径（15:33:38.376→.389，纯 channelId=4）：**
```
beginQueryMsisdnListController
  → ConfigItemCache Key:[CUSTOMER_CARE.ACC_NBR_CHOOSE.MAX_QUERY_QUANTITY] value:[200]
  → CacheHelper getTimeLimit [BUSINESS_COMMON/ACC_NBR_CLASS]
  → (Sql: CONTACT_CHANNEL_ID=4 ← channelId 只用于此)
  → (Sql: POOL_ONLY 选号)
  → (Sql: ACC_NBR_CLASS_ID=6)
  → CacheLog /BUSINESS_CACHE/.../ORG 66473:null   ← 仅为返回号码里那发带 org 的补缓存
end
```

**B 路径（15:33:40.145→.179，带 dealer）：**
```
DispatcherServlet → SessionMonitor
  → CacheHelper getTimeLimit [BUSINESS_COMMON/ORG_BY_CODE]
  → CacheLog ORG_BY_CODE A77820002MN/101 → orgId 63656 (U CORNER SDN BHD - AEON MALL KINTA CITY)
  → CacheLog ORG_CHANNEL_BY_CODE 63656/4 → OrgChannelDto{orgChannelId=10760, channelId=4}
  → beginQueryMsisdnListController → ... → UNION SQL (rn<=5)
```

**决定性事实：**
1. crmapi.log 全天 `channelId` 字样只出现 1 次（B 路径的 OrgChannelDto 缓存行）——**A 路径的 channelId 入参除了查 CONTACT_CHANNEL 表（拿 channelType/code）外，没有任何后续使用痕迹**。
2. A 路径**不产生** `ORG_BY_CODE` 缓存查询（该键只在 B 路径出现）——即代码没有拿 CONTACT_CHANNEL_CODE='YESS' 去查 BFM_ORG。
3. `QUERY_BY_CHANNEL_ID` 开关：crmapi 全天 0 次读取痕迹（ConfigItemCache 只读 MAX_QUERY_QUANTITY；Sql.log 无 CONFIG_ITEM_PARAM 该参数查询）。开关可能由上层（cvbsapi 9097）消费或缓存于 Redis（`/CONFIG_ITEM_101/...` evictNode 打到的是 128.13 portal 的 zookeeper 树）——**本层无证据显示它被用于 A 路径分支**。
4. 对照开发日志（其链是 `CONTACT_CHANNEL(4) → BFM_ORG('YESS') → UNION IN('41813')`）：**开发版本的 channelId 路径会继续查 BFM_ORG；128.6 部署的版本的 channelId 路径在此中断**。这不是随机、不是库存、不是 evict 缓存失效——是**分支逻辑/版本差异**。

> 对 TRUNK 拓扑的修正（R2/R3 轮结论更新）：TRUNK(128.14) 的 UNION 带 `IN('41668')`（纯 channelId 即可触发渠道腿）；128.6 的渠道腿 SQL 与 TRUNK 同构（UNION 两段）但**入口条件不同**——需要 dealerBranchCode 才触发，channelId 单独给不出。两台机器的 queryMsisdnList 渠道分支代码版本仍不一致。

---

## 四、与开发 SQL 的逐条最终对齐判定

| 维度 | 开发日志（8481/ytl_crm_dev） | 128.6 crmapi 层实测 | 判定 |
|---|---|---|---|
| SQL#1 CONTACT_CHANNEL | `WHERE CONTACT_CHANNEL_ID = 4`（字面量） | **同构逐字符命中**（15:28:50/15:33:38/15:43:14 三次实拍） | ✅ 逻辑一致 |
| SQL#2 BFM_ORG | `WHERE ORG_CODE='YESS' AND STATE='A' AND NVL(SP_ID,0)=101` → 41813 | 纯 channelId 时**不执行**；dealer 触发时同构 SQL 查 `A77820002MN`→63656。YESS 映射查询 0 次/天 | ⚠️ **逻辑存在但入口不同**；41813 本库 0 行 |
| SQL#3 选号主 SQL | `WITH CombinedResults ... ORG_ID IN('41813') ... WHERE rn <= 1;` | A 路径：POOL_ONLY `ROWNUM<=5`；B 路径：**UNION 同构 + `rn<=5`** | ❌/✅：**UNION 逻辑一致（B 证），但 A 路径不触发**；`rn<=1` 形态 0 命中 |
| rn 截断值 | `<= 1`（字面量） | **字面量 = 请求 n**（n 矩阵 1/3/5/100 全对） | ✅ **本机传参正确；开发的 1 是他们环境的 bug** |
| 线程/DB 账号 | http-nio-8481 / ytl_crm_dev | http-nio-9084 / CRM | 环境指纹（端口/账号本就不同，正常） |

---

## 五、给开发（王文）的回复口径

1. **你们的 `rn <= 1` 在我们这边复现不出来**：128.6 crmapi 层同参数实弹（channelId=4/noOfMsisdn=5），SQL 日志实拍 `WHERE rn/ROWNUM <= 5`（字面量直读，无绑定变量歧义）；n=1/3/100 矩阵全部正确跟随。**请查你们 8481 构建的 Dao 传参**——noOfMsisdn 在你们环境丢了/写死成 1。
2. **41813 是你们库的数据**：本库（10.26.128.2）BFM_ORG 无 41813、ACC_NBR 无 41813 号码；YESS 在本库=41668。若你们要验"组织无库存→池补足"，请在 ytl_crm_dev 自查 41813 库存。
3. **"手测全公共池"的真正根因（本轮定性）**：128.6 的 queryMsisdnList 在**纯 channelId=4** 请求下不执行 `BFM_ORG(ORG_CODE='YESS')` 映射查询、不拼 UNION——直接走公共池 SQL。这不是随机。**加 dealerBranchCode 后 UNION 渠道腿立即生效**（本轮 A/B 实验铁证）。请核对：channelId 单独作为渠道组织解析入参的代码分支，在 128.6 部署的版本里是否存在/被什么开关门控。
4. **日志通道已打通**：crmapiSql.log（与你们日志同格式、字面量 SQL）可实时 tail，后续任何联调可直接看服务器真实 SQL。bpcrm 层日志（R3 轮盯的）与本接口无关，可从排查路径中移除。

---

## 六、零残留声明

- `QUERY_BY_CHANNEL_ID` 全程 'Y'（读→幂等 evict→回读，未改值）。
- 本轮返回号码（15 个）软锁 T 状态：CC/CC2 各 10 条已**按号码清单定点**释放为 A（CRM 侧 0 条 T）；终态三 schema T=0。未做任何库存/ORG_ID 写入。
- tail 监听已停（stop 文件），本地落盘 `_tools/crmapi_live_tail.txt` 留证。
- 未触碰 8000 端口（cptr 后端）与其他任何进程。

## 七、沉淀物（可复跑）

| 文件 | 作用 |
|---|---|
| `config_ocs.json` `ssh3` 段 | crmapi@10.26.128.6（enc:v1，往返验证 OK） |
| `_tools/crmapi_live_tail.py` | crmapi 层持久 tail 监听（start/stop） |
| `_tools/r4_add_ssh3_credential.py` | 凭证写入脚本 |
| `_tools/r4_recon_crmapi.py` | crmapi 层环境画像（端口/日志/格式指纹） |
| `_tools/r4_fire.py` | 主实验：预检+evict+实弹+V$SQL增量+日志窗口 |
| `_tools/r4_ab_test.py` | A/B 对照（纯 channelId vs +dealer）——根因主证据 |
| `_tools/r4_ab_business_chain.py` / `r4_controller_input.py` | crmapi.log 请求窗口业务链逐行比对（channelId 失踪证据链） |
| `_tools/r4_configitemcache.py` / `r4_config_read_check.py` | 配置项读取痕迹核查（QUERY_BY_CHANNEL_ID 0 命中） |
| `_tools/r4_cleanup.py` | 定点 T 释放（铁律：只按本轮号码清单） |
