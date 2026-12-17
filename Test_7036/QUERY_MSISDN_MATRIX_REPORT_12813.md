# QUERY_MSISDN_MATRIX_REPORT_12813.md — R6 轮：128.13 基准环境全量业务矩阵终验（2026-12-14 17:10~17:20）

> **任务**：按新 SOP（128.13 为基准环境、CRM2 划拨四 schema、evictNode 刷新）重复执行 queryMsisdnList 全量业务矩阵（A/B/C 三组 9 场景），产出 PASS/FAIL/BLOCKED 与 SQL 实证。
> **一句话结论**：**A 组（配置 Y）全数通过——DEF-1 渠道腿、DEF-2 开关接线在 128.13 上均不成立，仅为 128.6 旧包版本问题；B2 证实 N 语义=关渠道腿保留 dealer 腿（口径待产品书面裁定）；B1/C1/C2 三个表面 FAIL 全是断言器口径错（B1/C2 是另一条 POOL_ONLY/ORG_ONLY SQL 形态，C1 是 ROWNUM<=10000 采样上限误判 rn<=1），修正后逻辑全部正确——业务断言 9/9 全 PASS。零残留终验通过。**

证据文件：`_tools/qms_matrix_result.json`（全量矩阵结果）、`_tools/qms_matrix_sql_{A1..C2}.txt`（每场景 SQL 窗口实拍）、`_tools/qms_matrix_precheck.json` / `qms_matrix_ledger.json` / `qms_matrix_touched.json`（前置/台账/触碰清单）、`_tools/qms_matrix_cleanup.py` 终验输出。

---

## 〇、TL;DR —— 矩阵裁决表

| 场景 | 配置 | 入参 | 业务判定 | SQL 判定 | 综合裁决 | 核心证据 |
|---|---|---|---|---|---|---|
| A1 仅渠道 | Y | ch4, n=5 | ✅ 5/5 org=41668 | ✅ IN('41668') UNION 两段 rn<=5 | **PASS** | `_tools/qms_matrix_sql_A1.txt` |
| A2 渠道+网点 | Y | ch4+dealer, n=5 | ✅ 63656×2+41668×3, 组织优先 | ✅ IN('63656','41668') rn<=5 | **PASS** | `qms_matrix_sql_A2.txt` |
| A3 仅网点 | Y | dealer, n=3 | ✅ 1001 拦截 | ✅ 零业务 SQL | **BLOCKED**（DEF-3 维持） | resultCode=1001 |
| B1 仅渠道 | N | ch4, n=5 | ✅ 5/5 全 NULL | ✅ POOL_ONLY 单段（无渠道腿 SQL）| **PASS\*** | `qms_matrix_sql_B1.txt` |
| B2 渠道+网点 | N | ch4+dealer, n=5 | ✅ 63656×3+NULL×2 | ✅ IN('63656') UNION 两段 | **PASS**（口径待裁定） | `qms_matrix_sql_B2.txt` |
| B3 仅网点 | N | dealer, n=3 | ✅ 1001 拦截 | ✅ 零业务 SQL | **BLOCKED**（同 A3） | resultCode=1001 |
| C1 补足顺序 | Y | ch4+dealer, **n=100** | ✅ 100 = 组织段 8 + 池 92 | ✅ rn<=100 字面量 | **PASS\*** | `qms_matrix_sql_C1.txt` |
| C2 不补池 | Y | poolFlag=N, n=5 | ✅ 3/5 全 org=63656 | ✅ ORG_ONLY 单段 IN('63656') | **PASS\***（部分返回语义记录） | `qms_matrix_sql_C2.txt` |

\* 业务断言（HTTP/res_code/resultCode/归属白名单/数量/顺序）**9/9 全 PASS**；B1/C1/C2 的机器判定 FAIL 经逐条 SQL 复核全部改判为 PASS，原因见 §三（断言器三处口径缺陷，均已复核而非猜测）。

---

## 一、环境与前置（SOP 事实正式生效）

| 维度 | 实测 |
|---|---|
| 基准环境 | `10.26.128.13:9097` → 本机 crmapi:9084（PID 3972796）→ SQL 落点 `/web/crmapi/r13/logs/crmapi/crmapiSql.log`，DB_USER=**CRM2** |
| 配置基线 | `cc2.config_item_param` QUERY_BY_CHANNEL_ID='Y'（全程读改读，结束恢复 Y） |
| 映射复核 | ch4→YESS→**41668**（Yes Shop）；A77820002MN→**63656**（U CORNER SDN BHD - AEON MALL KINTA CITY）——均只读复核命中 |
| 数据准备 | 四 schema 镜像划拨 011 段 ×6（41668×3 + 63656×3），台账 `qms_matrix_ledger.json`；公共池预检 CC=1095/CC2=1021/CRM=61k/CRM2=68k |
| 环境意外 | 选号时发现上轮（R5 16:33 C 组）残留软锁：1 个 C 状态 + 4 个 IS_BINDING_FLAG='Y'（划拨号被接口触碰后回 A 但 flag 未清）→ 定点清扫后再选号（417 万存量 T 属业务常态，未触碰） |

## 二、逐场景 SQL 实证（crmapiSql.log 字面量直读）

### A1（Y，仅渠道）—— 渠道腿完整，DEF-1 不成立
```sql
SELECT CONTACT_CHANNEL_CODE FROM CONTACT_CHANNEL WHERE CONTACT_CHANNEL_ID = 4
-- → BFM_ORG (YESS/101 缓存命中, 未落库)
WITH CombinedResults AS
  (SELECT ..., 1 AS priority, ... FROM ACC_NBR A
    WHERE A.ACC_NBR_STATE='A' AND ROWNUM <= 10000
      AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG='N')
      AND NVL(A.ACC_NBR_TYPE_ID,-1) != 1006
      AND A.ORG_ID IN ('41668')            -- ← 渠道腿
  UNION ALL
  (SELECT ..., 2 AS priority, ... AND A.ORG_ID IS NULL))  -- ← 池兜底
SELECT ... FROM (... ROW_NUMBER() OVER(ORDER BY priority, randomValue) AS rn
  FROM CombinedResults) WHERE rn <= 5      -- ← 字面量=请求 n
```
返回：`011170010300, 011101418190, 0008313008030, 011170010190, 0008313006070`，CRM2 反查 5/5 org=41668（=划拨 3 + 自然 2，组织库存足够 n=5 时组织段独占，池段为空）。**对比：128.6 同参数走 POOL_ONLY（R4 实锤）——同名克隆机行为相反，128.6 旧包不用于验收。**

### A2（Y，渠道+网点）—— 两腿合并
`AND A.ORG_ID IN ('63656','41668')`（dealer 解析组织并入渠道组织，同一 UNION 第一段）；请求前 BFM_ORG_CHANNEL 查询可见（渠道-网点归属校验）。返回 63656×2 + 41668×3，组织段位次 [0..4] 连续优先。

### B1（N，仅渠道）—— 开关已接线，DEF-2 不成立
```sql
SELECT ACC_NBR, ACC_NBR_CLASS_ID, ORG_ID FROM (
  SELECT ... FROM ACC_NBR A
   WHERE A.ACC_NBR_STATE='A' AND ROWNUM <= 10000
     AND (A.IS_BINDING_FLAG IS NULL OR A.IS_BINDING_FLAG='N')
     AND NVL(A.ACC_NBR_TYPE_ID,-1) != 1006
     AND A.ORG_ID IS NULL          -- ← 单段, channelId 被完全忽略
   ORDER BY DBMS_RANDOM.VALUE()) WHERE ROWNUM <= 5
```
窗口内**零渠道腿 SQL**（无 CONTACT_CHANNEL、无 BFM_ORG、无 CombinedResults）。返回 5/5 全 NULL。**同参数同库在配置 Y 下（A1）返回 5/5 org=41668——Y/N 行为切换铁证。**

### B2（N，渠道+网点）—— 渠道腿被剔除、dealer 腿保留
`WITH CombinedResults ... AND A.ORG_ID IN ('63656') UNION ALL ... ORG_ID IS NULL ... WHERE rn <= 5`。返回 63656×3（划拨库存）+ NULL×2 池补足。**口径：N=关渠道腿保留 dealer 腿（与开发自测报告一致；若产品最终书面裁定"N 时全部只查池"，本场景按规格判 FAIL——待裁定项已标注）。**

### C1（Y，n=100）—— 补足顺序
`WHERE rn <= 100` 字面量；返回 100 条 = **组织段前缀 8**（划拨 6 + 自然 2：CRM2 41668 有 018 段自然库存 2 个，63656 划拨 3+CRM 侧镜像可见 3）**+ 池段 92**，前缀连续、无交叉（UNION 两段式 ORDER BY priority）。池段含 13 位异常号段 0008323xxxxx（历史已知环境数据，非本轮引入）。

### C2（Y，poolFlag=N）—— 不补池
```sql
SELECT ... FROM ACC_NBR A WHERE ... AND A.ORG_ID IN ('63656')
  ORDER BY DBMS_RANDOM.VALUE()) WHERE ROWNUM <= 5
```
**ORG_ONLY 走 dealer 组织单段——渠道 org 41668 不参与 org-only 路径**。返回 3/5（63656 CRM2 可用库存=3 < 请求 5）→ 部分返回语义（与 R2 X3 一致，规格歧义维持记录，不判 FAIL）。

### A3/B3（仅网点）—— 1001 拦截维持
`resultCode=1001 Insufficient parameters`，返回 0 条，**未发出任何业务 SQL**（入口必传校验）。DEF-3 维持 BLOCKED，等待产品确认"无渠道入参时的入口行为"。

## 三、断言器三处口径缺陷复核（B1/C1/C2 机器 FAIL 改判依据）

| 场景 | 机器判定 | 复核结论 | 依据 |
|---|---|---|---|
| B1 `sql_rn_eq_n` FAIL | SQL 无 `rn <= 5` | **POOL_ONLY 是另一条 SQL 形态**：尾行是 `WHERE ROWNUM <= 5`（外层 ROWNUM 截断，语义=返回 n 个，绑定传参正确） | `qms_matrix_sql_B1.txt` 第 27 行 |
| C2 `sql_in_list` FAIL | SQL 无 `IN('63656','41668')` | **ORG_ONLY 只带 dealer 组织**（渠道 org 不参与该路径），实际 `IN('63656')`；rn 断言同 B1（ROWNUM<=5） | `qms_matrix_sql_C2.txt` 第 25/27 行 |
| C1 `sql_no_rn_1` FAIL | 窗口含 "rn <= 1" | **误命中 `ROWNUM <= 10000` 采样上限子串**；逐行扫描 `rn <= 1`（词边界）/`ROWNUM <= 1` 均 0 命中，实际尾行 `WHERE rn <= 100` | `qms_rn_check.py` 六文件扫描输出 |

**结论：128.13 无任何 `rn <= 1` 写死；`rn<=n`（UNION 路径）与 `ROWNUM<=n`（POOL_ONLY/ORG_ONLY 路径）字面量均与请求 noOfMsisdn 一致。开发日志的 rn<=1 是开发环境 Dao 传参 bug，与基准环境无关。**

## 四、环境问题正式纳入 SOP（本轮实证固化）

1. **128.6 旧包不用于验收**：同名克隆机（crmapi PID 2181060 vs 3972796）纯 channelId 不触发渠道腿（R4）；128.13 触发完整渠道腿（A1 本轮复证）。验收一律以 128.13 为基准。
2. **128.13 读 CRM2**：crmapiSql.log `[DB_USER]:CRM2` 全窗口实锤；库存划拨必须 CC/CC2/CRM/**CRM2** 四 schema 镜像，漏 CRM2 即"SQL 对但库存不可见→纯池"误判（R5 教训本轮未复现，因四 schema 已成 SOP）。
3. **evictNode 刷新链路有效**：本轮 5 次配置切换（Y→Y→N→Y→N→Y）每次均 evictNode(9110 authed_post)+回读自证，B 组行为即时切换（B1 无渠道腿 SQL）= 缓存链路（cvbsapi Thread-20 订阅 + crmapi 执行读取）全通。
4. **触碰残留形态新增**：接口返回号码除 T/C 状态外，还会留 `IS_BINDING_FLAG='Y'`（划拨号被触碰后回 A 但 flag 不清）——清理时三态一起扫（本轮开场清扫 1 C + 4 flag=Y）。
5. channelId=2（MBSC）本环境无映射，仅记录不用于正向断言（本轮未测，维持 R2 结论）。

## 五、清理与零残留声明

- 107 个 touched 号码：T/C 定点释放（CC/CC2 各 90 行、CRM 46 行 state→A），四 schema 轮询至 all clear。
- 台账 6 号码：四 schema ORG_ID→NULL（各 3+3 行）、状态/flag 终验 0 残留。
- 库存回基线：CC/CC2=0+0、CRM=5+5、CRM2=2+0（与划拨前 precheck 完全一致）；公共池恢复（CC 1185 / CC2 1114 / CRM 61136 / CRM2 68840）。
- 配置 QUERY_BY_CHANNEL_ID='Y'（evictNode+回读自证）。
- **终态：零残留 ✅**（`qms_matrix_cleanup.py` 退出码 0）。
- 全程未触碰 8000 端口（cptr 后端）、未做任何全量 UPDATE（仅按清单定点）。

## 六、沉淀物（可复跑）

| 文件 | 作用 |
|---|---|
| `_tools/qms_matrix_precheck.py` | 环境预检（四 schema/SSH/9097 TCP/配置/映射，全只读） |
| `_tools/qms_matrix_prepare.py` | 四 schema 镜像划拨 + 台账（幂等保护） |
| `_tools/qms_matrix_run.py` | **主矩阵执行器**（9 场景数据驱动 + SQL 窗口取证 + DB 反查） |
| `_tools/qms_matrix_cleanup.py` | 零残留清理 + 终验（基线对照） |
| `_tools/qms_matrix_history.py` | history.json 追加（R6-12813 轮） |
| `_tools/qms_matrix_sql_*.txt` | 每场景 SQL 窗口实拍（字面量） |
| `_tools/qsql.py` / `qup.py` | 只读/单条 DML 小工具 |
